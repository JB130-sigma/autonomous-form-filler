"""
graph/checkpointer.py
---------------------
Persistent SQLAlchemy-backed LangGraph checkpointer.
Extends LangGraph's InMemorySaver with write-through persistence to the
`graph_thread_states` table so interrupted sessions and human-review checkpoints
survive FastAPI server restarts.
"""

from __future__ import annotations

import pickle
import threading
from typing import Any, Iterator

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import ChannelVersions, Checkpoint, CheckpointMetadata, CheckpointTuple
from langgraph.checkpoint.memory import InMemorySaver

from app.db.models import Base, GraphThreadState
from app.db.session import SessionLocal, engine


class PersistentSQLAlchemySaver(InMemorySaver):
    """Thread-safe persistent LangGraph checkpointer backed by SQLAlchemy (SQLite / PostgreSQL)."""

    def __init__(self) -> None:
        super().__init__()
        self._db_lock = threading.Lock()
        Base.metadata.create_all(bind=engine)

    def _hydrate_thread(self, thread_id: str) -> None:
        if not thread_id or thread_id in self.storage:
            return
        db = SessionLocal()
        try:
            rec = db.query(GraphThreadState).filter_by(thread_id=thread_id).first()
            if rec and rec.state_blob:
                data = pickle.loads(rec.state_blob)
                self.storage[thread_id] = data.get("storage", {})
                for k, v in data.get("writes", {}).items():
                    self.writes[k] = v
                for k, v in data.get("blobs", {}).items():
                    self.blobs[k] = v
        except Exception:
            pass
        finally:
            db.close()

    def _flush_thread(self, thread_id: str) -> None:
        if not thread_id:
            return
        thread_storage = dict(self.storage.get(thread_id, {}))
        thread_writes = {k: v for k, v in self.writes.items() if k[0] == thread_id}
        thread_blobs = {k: v for k, v in self.blobs.items() if k[0] == thread_id}
        blob = pickle.dumps({
            "storage": thread_storage,
            "writes": thread_writes,
            "blobs": thread_blobs,
        })
        db = SessionLocal()
        try:
            rec = db.query(GraphThreadState).filter_by(thread_id=thread_id).first()
            if rec is None:
                rec = GraphThreadState(thread_id=thread_id, state_blob=blob)
                db.add(rec)
            else:
                rec.state_blob = blob
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id = str(config["configurable"]["thread_id"])
        with self._db_lock:
            self._hydrate_thread(thread_id)
            return super().get_tuple(config)

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        if config and "configurable" in config and "thread_id" in config["configurable"]:
            with self._db_lock:
                self._hydrate_thread(str(config["configurable"]["thread_id"]))
        return super().list(config, filter=filter, before=before, limit=limit)

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = str(config["configurable"]["thread_id"])
        with self._db_lock:
            self._hydrate_thread(thread_id)
            res = super().put(config, checkpoint, metadata, new_versions)
            self._flush_thread(thread_id)
            return res

    def put_writes(
        self,
        config: RunnableConfig,
        writes: list[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = str(config["configurable"]["thread_id"])
        with self._db_lock:
            self._hydrate_thread(thread_id)
            super().put_writes(config, writes, task_id, task_path)
            self._flush_thread(thread_id)

    def delete_thread(self, thread_id: str) -> None:
        with self._db_lock:
            super().delete_thread(thread_id)
            db = SessionLocal()
            try:
                db.query(GraphThreadState).filter_by(thread_id=thread_id).delete()
                db.commit()
            except Exception:
                db.rollback()
            finally:
                db.close()
