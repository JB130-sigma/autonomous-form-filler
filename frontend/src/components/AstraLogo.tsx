import React from "react";

interface AstraLogoProps {
  size?: number;
  animated?: boolean;
  className?: string;
}

/**
 * Futuristic vector logo representing autonomous form-filling automation:
 * - Chamfered hexagonal cyber frame
 * - Translucent document/form sheet with precision auto-filled lines
 * - Glowing cyan neural scanline / automation beam
 * - Verified checkmark completion node
 */
export const AstraLogo: React.FC<AstraLogoProps> = ({
  size = 32,
  animated = false,
  className = "",
}) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 drop-shadow-[0_0_10px_rgba(34,211,238,0.55)] ${className}`}
      aria-label="Astra Form-Filling Automation Logo"
      role="img"
    >
      <defs>
        <linearGradient id="astraFrameGrad" x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#22d3ee" />
          <stop offset="50%" stopColor="#3b82f6" />
          <stop offset="100%" stopColor="#818cf8" />
        </linearGradient>
        <linearGradient id="astraBgGrad" x1="6" y1="6" x2="58" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#0b152b" />
          <stop offset="100%" stopColor="#060c1a" />
        </linearGradient>
        <linearGradient id="astraBeamGrad" x1="14" y1="0" x2="50" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#22d3ee" stopOpacity="0" />
          <stop offset="50%" stopColor="#67e8f9" stopOpacity="1" />
          <stop offset="100%" stopColor="#818cf8" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="astraCheckGrad" x1="36" y1="36" x2="54" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#34d399" />
          <stop offset="100%" stopColor="#06b6d4" />
        </linearGradient>
      </defs>

      {/* Outer chamfered cyber tile */}
      <path
        d="M16 4H48L60 16V48L48 60H16L4 48V16L16 4Z"
        fill="url(#astraBgGrad)"
        stroke="url(#astraFrameGrad)"
        strokeWidth="2.5"
      />

      {/* Inner form document sheet */}
      <path
        d="M19 14H39L47 22V48C47 49.6569 45.6569 51 44 51H19C17.3431 51 16 49.6569 16 48V17C16 15.3431 17.3431 14 19 14Z"
        fill="rgba(15, 23, 42, 0.9)"
        stroke="#38bdf8"
        strokeWidth="1.6"
        strokeOpacity="0.8"
      />
      {/* Folded document corner */}
      <path d="M39 14V22H47" stroke="#67e8f9" strokeWidth="1.5" strokeLinejoin="round" />

      {/* Auto-filled form lines */}
      <rect x="21" y="23" width="12" height="3" rx="1.5" fill="#22d3ee" />
      <rect x="21" y="30" width="21" height="3" rx="1.5" fill="#60a5fa" opacity="0.9" />
      <rect x="21" y="37" width="16" height="3" rx="1.5" fill="#818cf8" opacity="0.85" />
      <rect x="21" y="44" width="11" height="3" rx="1.5" fill="#38bdf8" opacity="0.7" />

      {/* Robotic precision scan beam */}
      <rect
        x="13"
        y="31"
        width="38"
        height="2.2"
        rx="1.1"
        fill="url(#astraBeamGrad)"
        opacity="0.95"
      >
        {animated && (
          <animate
            attributeName="y"
            values="19;46;19"
            dur="1.8s"
            repeatCount="indefinite"
          />
        )}
      </rect>

      {/* Robotic circuit nodes */}
      <circle cx="16" cy="10" r="1.6" fill="#22d3ee" />
      <circle cx="48" cy="10" r="1.6" fill="#818cf8" />
      <circle cx="16" cy="54" r="1.6" fill="#38bdf8" />

      {/* Verification checkmark badge */}
      <circle
        cx="46"
        cy="45"
        r="9.5"
        fill="#061224"
        stroke="url(#astraCheckGrad)"
        strokeWidth="2.2"
      />
      <path
        d="M41.8 45.2L44.7 48.1L50.4 42.2"
        stroke="#34d399"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
};
