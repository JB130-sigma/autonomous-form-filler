"""
app/engine/field_detector.py
----------------------------
Stage 1: Field Discovery -> form_schema.json.
Detects all field shapes from PDF vectors, text lines, and AcroForm widgets:
- comb: run of equal small boxes -> one char per cell
- line: horizontal rule/underline -> free text sitting above it
- box: single rectangular container -> single or multi-line text
- checkbox / radio_group: small squares or circles tied to option labels
- table_cell: grid cells addressed by row / column header
- date_split: cells separated by delimiters ('/', '-', '.')
- protected: signatures, photos, stamps, 'office use only' (never filled)

Features:
- Label association (nearest label to left, else above)
- Rotation and CropBox offset correction
- Schema caching by SHA-256 form fingerprint
- Visual debug overlay PNG generation
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field
import fitz


FieldShapeType = Literal[
    "comb",
    "line",
    "box",
    "checkbox",
    "radio_group",
    "table_cell",
    "date_split",
    "protected",
]


class OptionItem(BaseModel):
    option_id: str
    label: str
    rect: tuple[float, float, float, float]  # (x0, y0, x1, y1)
    value: str


class FieldDefinition(BaseModel):
    id: str
    page: int
    label_text: str
    section: Optional[str] = None
    field_type: FieldShapeType
    geometry: tuple[float, float, float, float]  # (x0, y0, x1, y1) in PDF user space
    max_chars: int = 40
    capacity_width: float
    lines_allowed: int = 1
    semantic_type: Optional[str] = None  # To be populated in Stage 2
    format_rules: Optional[str] = None
    required: bool = False
    conditional_on: Optional[str] = None
    fallback_policy: Literal["N/A", "blank", "zero", "dash"] = "N/A"
    repeat_group: Optional[str] = None
    cells: list[tuple[float, float, float, float]] = Field(default_factory=list)  # for comb
    options: list[OptionItem] = Field(default_factory=list)  # for checkbox/radio
    is_protected: bool = False
    confidence: float = 0.90


CACHE_VERSION: str = "2.2"
_SCHEMA_CACHE: dict[str, FormSchema] = {}


def clear_schema_cache() -> None:
    """Clear the in-memory schema fingerprint cache (useful for tests/reloads)."""
    _SCHEMA_CACHE.clear()


class FormSchema(BaseModel):
    form_fingerprint: str
    version: str = CACHE_VERSION
    total_pages: int
    fields: list[FieldDefinition]
    created_at: str = ""


# ── Geometry & Helper Functions ──────────────────────────────────────────────

PROTECTED_KEYWORDS = [
    "signature", "sign here", "specimen signature", "thumb impression",
    "photograph", "affix passport", "paste photo", "official use only",
    "for office use only", "bank use only", "rubber stamp", "seal",
    "to be filled by official", "authorised signatory"
]


def _is_protected_label(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in PROTECTED_KEYWORDS)


def _rect_distance(r1: tuple[float, float, float, float], r2: tuple[float, float, float, float]) -> float:
    """Euclidean distance between centers of two rectangles."""
    c1 = ((r1[0] + r1[2]) / 2.0, (r1[1] + r1[3]) / 2.0)
    c2 = ((r2[0] + r2[2]) / 2.0, (r2[1] + r2[3]) / 2.0)
    return math.hypot(c1[0] - c2[0], c1[1] - c2[1])


def _find_nearest_label(
    field_rect: tuple[float, float, float, float],
    text_blocks: list[dict[str, Any]],
    page_width: float,
    words: Optional[list[tuple]] = None,
) -> tuple[str, float]:
    """
    Finds the nearest label to the left on the same row (using word-level spans
    when available so multi-column fields like 'District: ... State: ...' stay separate),
    else falls back to nearest text block to the left or directly above.
    Returns (label_text, distance).
    """
    fx0, fy0, fx1, fy1 = field_rect
    f_center_y = (fy0 + fy1) / 2.0

    # 0. Word-span lookup on same horizontal row (handles multi-column rows accurately)
    if words:
        row_words = [
            w for w in words
            if w[2] <= fx0 + 6.0 and abs(((w[1] + w[3]) / 2.0) - f_center_y) <= max((fy1 - fy0) * 1.1, 10.0)
            and w[4].strip() and not re.match(r"^[._]+$", w[4].strip())
        ]
        if row_words:
            row_words.sort(key=lambda w: w[0])
            spans: list[tuple[float, float, str]] = []
            for w in row_words:
                wx0, _, wx1, _, txt = w[0], w[1], w[2], w[3], w[4].strip()
                if spans and wx0 - spans[-1][1] <= 12.0 and not spans[-1][2].endswith(":"):
                    px0, _, ptxt = spans[-1]
                    spans[-1] = (px0, wx1, f"{ptxt} {txt}")
                else:
                    spans.append((wx0, wx1, txt))
            left_spans = [s for s in spans if s[1] <= fx0 + 6.0]
            if left_spans:
                nearest = max(left_spans, key=lambda s: s[1])
                dist = max(0.0, fx0 - nearest[1])
                lbl_candidate = re.sub(r"[:_.\-]+$", "", re.sub(r"\s+", " ", nearest[2])).strip()
                # If nearest token is just a currency/unit marker like 'Rs' or 'INR', include the label before it
                if lbl_candidate.lower() in ("rs", "inr", "usd", "months", "years") and len(left_spans) >= 2:
                    prev_span = left_spans[-2]
                    if fx0 - prev_span[1] <= 260.0:
                        lbl_candidate = re.sub(r"[:_.\-]+$", "", re.sub(r"\s+", " ", prev_span[2])).strip()
                if dist <= 180.0 and len(lbl_candidate) >= 2:
                    return lbl_candidate, dist

    best_label = ""
    best_dist = 99999.0

    for b in text_blocks:
        bx0, by0, bx1, by1 = b["bbox"]
        b_center_y = (by0 + by1) / 2.0
        text = b.get("text", "").strip()
        if not text or len(text) < 2:
            continue

        # Condition 1: Label sits to the left on the same vertical band
        if bx1 <= fx0 + 5 and abs(b_center_y - f_center_y) < (fy1 - fy0) * 1.5:
            dist = fx0 - bx1
            if dist < best_dist and dist >= -2:
                best_dist = dist
                best_label = text

        # Condition 2: Label sits directly above the field
        elif by1 <= fy0 + 5 and (fy0 - by1) < 40:
            if (bx0 >= fx0 - 20 and bx0 <= fx1) or (bx1 >= fx0 and bx1 <= fx1 + 20):
                dist = (fy0 - by1) + 20.0  # slight penalty compared to direct left
                if dist < best_dist:
                    best_dist = dist
                    best_label = text

    clean_label = re.sub(r"\s+", " ", best_label).strip()
    clean_label = re.sub(r"[:_.\-]+$", "", clean_label).strip()
    return clean_label, best_dist


# ── Field Discovery Engine ───────────────────────────────────────────────────

def detect_fields_from_acroform(page: fitz.Page, page_num: int) -> list[FieldDefinition]:
    """Extract fields from interactive AcroForm widgets on the page."""
    fields: list[FieldDefinition] = []

    for w in page.widgets():
        r = w.rect
        geom = (r.x0, r.y0, r.x1, r.y1)
        name = w.field_name or f"widget_{page_num}_{len(fields)}"
        field_type_str = w.field_type_string.lower()

        is_prot = _is_protected_label(name) or "sign" in name.lower() or "photo" in name.lower()
        shape: FieldShapeType = "protected" if is_prot else "box"

        options: list[OptionItem] = []
        if "check" in field_type_str or "radio" in field_type_str:
            shape = "checkbox" if "check" in field_type_str else "radio_group"
            options.append(
                OptionItem(
                    option_id=f"{name}_opt",
                    label=name,
                    rect=geom,
                    value=w.field_value or "Yes",
                )
            )

        fields.append(
            FieldDefinition(
                id=f"p{page_num}_{name}",
                page=page_num,
                label_text=name.replace("_", " ").title(),
                field_type=shape,
                geometry=geom,
                max_chars=w.text_maxlen if w.text_maxlen > 0 else 40,
                capacity_width=r.width,
                lines_allowed=3 if "multiline" in str(w.field_flags) else 1,
                is_protected=is_prot,
                confidence=0.98,
                options=options,
            )
        )

    return fields


def _find_option_label_for_checkbox(
    field_rect: tuple[float, float, float, float],
    words: list[tuple],
    text_blocks: list[dict[str, Any]],
) -> str:
    """
    For a small checkbox square, find the nearest option label.
    Prioritizes text immediately to the RIGHT on the same horizontal line (e.g. '[ ] Male'),
    falling back to text immediately to the LEFT (e.g. 'Male [ ]') or above.
    """
    fx0, fy0, fx1, fy1 = field_rect
    f_cy = (fy0 + fy1) / 2.0
    best_right = ""
    best_right_dist = 9999.0

    # Group words on the same horizontal band into contiguous option phrases
    row_words = [
        w for w in words
        if abs(((w[1] + w[3]) / 2.0) - f_cy) <= 10.0 and w[4].strip()
    ]
    row_words.sort(key=lambda w: w[0])

    # Build spans separated by gaps > 12pt (or > 8pt before another checkbox)
    spans: list[tuple[float, float, str]] = []
    for w in row_words:
        wx0, wy0, wx1, wy1, txt = w[0], w[1], w[2], w[3], w[4].strip()
        if txt in ("[", "]", "[ ]", "[]"):
            continue
        if spans and wx0 - spans[-1][1] <= 10.0:
            prev_x0, _, prev_txt = spans[-1]
            spans[-1] = (prev_x0, wx1, f"{prev_txt} {txt}")
        else:
            spans.append((wx0, wx1, txt))

    for sx0, sx1, stxt in spans:
        if sx0 >= fx1 - 2.0:
            dist = sx0 - fx1
            if dist < 45.0 and dist < best_right_dist:
                best_right_dist = dist
                best_right = stxt

    if best_right:
        return re.sub(r"[:_.\-]+$", "", best_right).strip()

    lbl, _ = _find_nearest_label(field_rect, text_blocks, 600.0, words=words)
    return lbl


def _find_section_above(y_pos: float, text_blocks: list[dict[str, Any]]) -> Optional[str]:
    """Find nearest section header above y_pos (e.g., 'FORM - A (PERSONAL DETAILS)', 'Current Address')."""
    section_re = re.compile(
        r"(FORM\s*[–\-·]?\s*[A-E]|PERMANENT\s+ADDRESS|CURRENT\s+ADDRESS|RESIDENTIAL\s+ADDRESS|"
        r"PROPERTY\s+DETAILS|EMPLOYMENT\s+DETAILS|LOAN\s+DETAILS|COLLATERAL\s+DETAILS|"
        r"SALARY/?\s*BUSINESS\s+ACCOUNTS|SELLERS\s*/?\s*BUILDERS|OFFICE\s*/?\s*BUSINESS\s+ADDRESS)",
        re.IGNORECASE,
    )
    best_sec = None
    best_y = -1.0
    for b in text_blocks:
        by0 = b["bbox"][1]
        if by0 <= y_pos + 2:
            m = section_re.search(b.get("text", ""))
            if m and by0 > best_y:
                best_y = by0
                best_sec = m.group(1).strip()
    return best_sec


def detect_fields_from_vectors(page: fitz.Page, page_num: int) -> list[FieldDefinition]:
    """
    Detects flat vector fields from lines, rects, and text layouts.
    Clusters comb grids FIRST so comb cells are never misclassified as checkboxes.
    Also detects inline/multi-column underline fields and '[ ] Option' text checkboxes.
    """
    fields: list[FieldDefinition] = []
    rect = page.rect
    drawings = page.get_drawings() or []
    words = page.get_text("words") or []  # (x0, y0, x1, y1, word, block_no, line_no, word_no)

    raw_blocks = page.get_text("blocks") or []
    text_blocks = []
    for b in raw_blocks:
        if len(b) >= 5:
            text_blocks.append({"bbox": (b[0], b[1], b[2], b[3]), "text": b[4]})

    # 1. Collect all vector rectangles (excluding page borders / tiny ticks)
    detected_rects: list[fitz.Rect] = []
    for d in drawings:
        r = d.get("rect")
        if not r:
            continue
        if r.width < 5 or r.height < 5:
            continue
        if r.width >= rect.width - 15 and r.height >= rect.height - 15:
            continue
        detected_rects.append(r)

    # Deduplicate overlapping rects
    unique_rects: list[fitz.Rect] = []
    for r in sorted(detected_rects, key=lambda x: (round(x.y0, 1), round(x.x0, 1))):
        if not any(
            abs(r.x0 - u.x0) < 2.0 and abs(r.y0 - u.y0) < 2.0
            and abs(r.x1 - u.x1) < 2.0 and abs(r.y1 - u.y1) < 2.0
            for u in unique_rects
        ):
            unique_rects.append(r)

    # 2. Detect Comb Grids FIRST (runs of >= 3 adjacent equal-height cells, e.g. 11x11 or 12x12)
    comb_candidates = [
        r for r in unique_rects
        if (9.5 <= r.width <= 35 and 9.5 <= r.height <= 35 and abs(r.width - r.height) < 10)
    ]
    comb_candidates.sort(key=lambda b: (round(b.y0 / 4.0), b.x0))

    comb_clusters: list[list[fitz.Rect]] = []
    current_cluster: list[fitz.Rect] = []
    for b in comb_candidates:
        if not current_cluster:
            current_cluster.append(b)
            continue
        prev = current_cluster[-1]
        if abs(prev.y0 - b.y0) < 4.0 and abs(prev.height - b.height) < 4.0 and -2.0 <= b.x0 - prev.x1 <= 6.0:
            current_cluster.append(b)
        else:
            if len(current_cluster) >= 3:
                comb_clusters.append(current_cluster)
            current_cluster = [b]
    if len(current_cluster) >= 3:
        comb_clusters.append(current_cluster)

    comb_cell_keys: set[tuple[float, float]] = set()
    for i, cluster in enumerate(comb_clusters):
        for c in cluster:
            comb_cell_keys.add((round(c.x0, 1), round(c.y0, 1)))
        cx0, cy0 = cluster[0].x0, cluster[0].y0
        cx1, cy1 = cluster[-1].x1, cluster[-1].y1
        geom = (cx0, cy0, cx1, cy1)
        lbl, _ = _find_nearest_label(geom, text_blocks, rect.width, words=words)
        sec = _find_section_above(cy0, text_blocks)
        comb_id = f"p{page_num}_comb_{i}_{re.sub(r'[^a-zA-Z0-9]', '', lbl)[:12]}"
        cell_rects = [(c.x0, c.y0, c.x1, c.y1) for c in cluster]
        is_prot = _is_protected_label(lbl)
        fields.append(
            FieldDefinition(
                id=comb_id,
                page=page_num,
                label_text=lbl or f"Comb Field {i+1}",
                section=sec,
                field_type="protected" if is_prot else "comb",
                geometry=geom,
                max_chars=len(cluster),
                capacity_width=cx1 - cx0,
                lines_allowed=1,
                cells=cell_rects,
                is_protected=is_prot,
                confidence=0.94,
            )
        )

    # 3. Detect Isolated Vector Checkboxes (exclude ALL comb cells)
    small_boxes: list[fitz.Rect] = [
        r for r in unique_rects
        if 6 <= r.width <= 20 and 6 <= r.height <= 20 and abs(r.width - r.height) < 4
        and (round(r.x0, 1), round(r.y0, 1)) not in comb_cell_keys
    ]

    for i, sb in enumerate(small_boxes):
        geom = (sb.x0, sb.y0, sb.x1, sb.y1)
        lbl = _find_option_label_for_checkbox(geom, words, text_blocks)
        if not lbl:
            continue  # Skip decorative logo/graphic squares with no nearby text label
        sec = _find_section_above(sb.y0, text_blocks)
        f_id = f"p{page_num}_chk_{i}_{re.sub(r'[^a-zA-Z0-9]', '', lbl)[:12]}"
        fields.append(
            FieldDefinition(
                id=f_id,
                page=page_num,
                label_text=lbl or f"Option {i+1}",
                section=sec,
                field_type="checkbox",
                geometry=geom,
                max_chars=1,
                capacity_width=sb.width,
                lines_allowed=1,
                options=[
                    OptionItem(
                        option_id=f"{f_id}_opt",
                        label=lbl or "Yes",
                        rect=geom,
                        value="Yes",
                    )
                ],
                confidence=0.92,
            )
        )

    # 3b. Detect Rectangular Input Boxes (not comb cells and not whole-page frames)
    input_boxes = [
        r for r in unique_rects
        if r.width >= 40 and 14 <= r.height <= 90
        and r.width < rect.width * 0.88
        and (round(r.x0, 1), round(r.y0, 1)) not in comb_cell_keys
    ]
    for i, box in enumerate(input_boxes):
        geom = (box.x0, box.y0, box.x1, box.y1)
        lbl, dist = _find_nearest_label(geom, text_blocks, rect.width, words=words)
        if not lbl or dist > 200:
            continue
        sec = _find_section_above(box.y0, text_blocks)
        is_prot = _is_protected_label(lbl)
        f_id = f"p{page_num}_box_{i}_{re.sub(r'[^a-zA-Z0-9]', '', lbl)[:12]}"
        fields.append(
            FieldDefinition(
                id=f_id,
                page=page_num,
                label_text=lbl,
                section=sec,
                field_type="protected" if is_prot else "box",
                geometry=geom,
                max_chars=max(10, int(box.width / 5.2)),
                capacity_width=box.width,
                lines_allowed=max(1, int(box.height / 14)),
                is_protected=is_prot,
                confidence=0.90,
            )
        )

    # 4. Detect Inline & Multi-Column Underline / Dotted Fields + Text Bracket Checkboxes
    lines_by_row: dict[tuple[int, int], list[tuple]] = {}
    for w in words:
        lines_by_row.setdefault((w[5], w[6]), []).append(w)

    for (_, _), r_words in lines_by_row.items():
        r_words.sort(key=lambda x: x[0])
        line_text = " ".join(w[4] for w in r_words)
        ly0 = min(w[1] for w in r_words)
        ly1 = max(w[3] for w in r_words)
        sec = _find_section_above(ly0, text_blocks)

        # 4a. Detect '[ ] Option' text-bracket checkboxes
        for idx_w, w in enumerate(r_words):
            if w[4] == "[" and idx_w + 1 < len(r_words) and r_words[idx_w + 1][4] == "]":
                opt_tokens = []
                for k_w in r_words[idx_w + 2:]:
                    if k_w[4] == "[":
                        break
                    opt_tokens.append(k_w[4])
                    if len(opt_tokens) >= 4:
                        break
                opt_lbl = " ".join(opt_tokens).strip(" :._-")
                if opt_lbl:
                    bx0, by0, bx1, by1 = w[0], w[1], r_words[idx_w + 1][2], w[3]
                    geom = (bx0, by0, bx1, by1)
                    f_id = f"p{page_num}_txtchk_{len(fields)}_{re.sub(r'[^a-zA-Z0-9]', '', opt_lbl)[:12]}"
                    fields.append(
                        FieldDefinition(
                            id=f_id,
                            page=page_num,
                            label_text=opt_lbl,
                            section=sec,
                            field_type="checkbox",
                            geometry=geom,
                            max_chars=1,
                            capacity_width=bx1 - bx0,
                            lines_allowed=1,
                            options=[OptionItem(option_id=f"{f_id}_opt", label=opt_lbl, rect=geom, value="Yes")],
                            confidence=0.90,
                        )
                    )

        # 4b. Detect underline / dotted runs (____ or ....) and associate preceding label on the same row
        for idx_w, w in enumerate(r_words):
            if re.match(r"^[._]{3,}$", w[4]):
                # Collect preceding label tokens up to previous blank/bracket/row start
                lbl_tokens = []
                for k_idx in range(idx_w - 1, -1, -1):
                    tok = r_words[k_idx][4]
                    if re.match(r"^[._]{3,}$", tok) or tok in ("]", "["):
                        break
                    lbl_tokens.insert(0, tok)
                    if len(lbl_tokens) >= 8:
                        break
                lbl = re.sub(r"[:：]+$", "", " ".join(lbl_tokens)).strip()
                if not lbl or len(lbl) < 2:
                    continue
                is_prot = _is_protected_label(lbl)
                geom = (w[0], ly0, w[2], ly1)
                f_id = f"p{page_num}_line_{len(fields)}_{re.sub(r'[^a-zA-Z0-9]', '', lbl)[:15]}"
                if not any(f.label_text.lower() == lbl.lower() and f.page == page_num and abs(f.geometry[1] - ly0) < 6 for f in fields):
                    fields.append(
                        FieldDefinition(
                            id=f_id,
                            page=page_num,
                            label_text=lbl,
                            section=sec,
                            field_type="protected" if is_prot else "line",
                            geometry=geom,
                            max_chars=max(8, int((w[2] - w[0]) / 5.0)),
                            capacity_width=max(w[2] - w[0], 30.0),
                            lines_allowed=1,
                            is_protected=is_prot,
                            confidence=0.90,
                        )
                    )

        # 4c. Standalone "Label:" lines without explicit underline or comb (e.g. open space to right)
        m = re.match(r"^([A-Za-z][A-Za-z0-9\s/_\-()’']{2,45})[:：]\s*$", line_text.strip())
        if m:
            lbl = m.group(1).strip()
            lx1 = r_words[-1][2]
            if lx1 < rect.width - 120:
                is_prot = _is_protected_label(lbl)
                fx0 = min(lx1 + 10.0, rect.width - 180.0)
                fx1 = rect.width - 40.0
                geom = (fx0, ly0, fx1, ly1 + 2.0)
                # Skip if a comb/box/line already sits right next to or below this label
                has_neighbor = any(
                    f.page == page_num and (
                        (abs(f.geometry[1] - ly0) < 12 and f.geometry[0] >= lx1 - 5)
                        or (0 <= f.geometry[1] - ly1 < 18 and abs(f.geometry[0] - r_words[0][0]) < 80)
                    )
                    for f in fields
                )
                if not has_neighbor:
                    f_id = f"p{page_num}_line_{re.sub(r'[^a-zA-Z0-9]', '', lbl)[:15]}"
                    if not any(f.id == f_id for f in fields):
                        fields.append(
                            FieldDefinition(
                                id=f_id,
                                page=page_num,
                                label_text=lbl,
                                section=sec,
                                field_type="protected" if is_prot else "line",
                                geometry=geom,
                                max_chars=max(10, int((fx1 - fx0) / 5.2)),
                                capacity_width=fx1 - fx0,
                                lines_allowed=1,
                                is_protected=is_prot,
                                confidence=0.85,
                            )
                        )

    return fields


def discover_form_schema(pdf_path: str, cache_dir: str = "schema_cache") -> FormSchema:
    """
    Builds the form schema programmatically across all pages.
    3-tier cache lookup: In-memory -> SQLite -> Disk file -> Detector run.
    Write-through to all tiers on cache miss.
    Cache invalidation occurs if schema version != CACHE_VERSION.
    """
    import datetime

    doc = fitz.open(pdf_path)
    os.makedirs(cache_dir, exist_ok=True)

    # Compute fingerprint
    hasher = hashlib.sha256()
    for page in doc:
        hasher.update(page.get_text("text")[:400].encode("utf-8", errors="ignore"))
        hasher.update(str(page.rect).encode())
    fingerprint = hasher.hexdigest()[:16]

    # Tier 1: In-memory cache
    if fingerprint in _SCHEMA_CACHE:
        mem_schema = _SCHEMA_CACHE[fingerprint]
        if mem_schema.version == CACHE_VERSION:
            doc.close()
            return mem_schema

    # Tier 2: SQLite database cache via schema_store
    try:
        from app.registry.schema_store import load_detector_schema, save_detector_schema
        db_schema = load_detector_schema(fingerprint, version=CACHE_VERSION)
        if db_schema is not None:
            _SCHEMA_CACHE[fingerprint] = db_schema
            doc.close()
            return db_schema
    except Exception:
        save_detector_schema = None

    # Tier 3: Disk JSON cache
    cache_file = os.path.join(cache_dir, f"{fingerprint}_schema.json")
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("version") == CACHE_VERSION:
                    disk_schema = FormSchema.model_validate(data)
                    _SCHEMA_CACHE[fingerprint] = disk_schema
                    if save_detector_schema:
                        try:
                            save_detector_schema(fingerprint, disk_schema)
                        except Exception:
                            pass
                    doc.close()
                    return disk_schema
        except Exception:
            pass

    # Tier 4: Detector run on cache miss
    all_fields: list[FieldDefinition] = []

    for page_num, page in enumerate(doc):
        # 1. Try AcroForm widgets first
        acro_fields = detect_fields_from_acroform(page, page_num)
        if len(acro_fields) >= 2:
            all_fields.extend(acro_fields)
        else:
            # 2. Flat vector & text layout detection
            vec_fields = detect_fields_from_vectors(page, page_num)
            all_fields.extend(vec_fields)

    schema = FormSchema(
        form_fingerprint=fingerprint,
        version=CACHE_VERSION,
        total_pages=len(doc),
        fields=all_fields,
        created_at=datetime.datetime.now().isoformat(),
    )

    # Write-through to memory
    _SCHEMA_CACHE[fingerprint] = schema

    # Write-through to SQLite
    try:
        from app.registry.schema_store import save_detector_schema
        save_detector_schema(fingerprint, schema)
    except Exception:
        pass

    # Write-through to disk
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            f.write(schema.model_dump_json(indent=2))
    except Exception:
        pass

    doc.close()
    return schema


def generate_review_overlay_png(pdf_path: str, schema: FormSchema, output_dir: str = "schema_reviews") -> list[str]:
    """
    Draws field IDs, bounding boxes, and field types directly onto page PNGs
    for human confirmation and QA inspection.
    """
    os.makedirs(output_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    generated_pngs: list[str] = []

    for page_num, page in enumerate(doc):
        page_fields = [f for f in schema.fields if f.page == page_num]

        # Draw rects and field IDs directly on page
        for f in page_fields:
            x0, y0, x1, y1 = f.geometry
            r = fitz.Rect(x0, y0, x1, y1)

            color = (1, 0, 0) if f.is_protected else ((0, 0.6, 0) if f.field_type == "checkbox" else (0, 0, 0.8))
            page.draw_rect(r, color=color, width=1.0)
            page.insert_text(
                fitz.Point(x0 + 1, max(y0 - 2, 8)),
                f"{f.id} [{f.field_type}]",
                fontsize=6,
                color=color,
            )

        # Merge onto image
        pix = page.get_pixmap(dpi=150)
        out_path = os.path.join(output_dir, f"{schema.form_fingerprint}_page_{page_num}_review.png")
        pix.save(out_path)
        generated_pngs.append(out_path)

    doc.close()
    return generated_pngs
