export default function DestinationArt({ type = "palace" }) {
  switch (type) {
    case "beach":
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="235" cy="58" r="26" fill="var(--accent)" opacity="0.85" />
          <path
            d="M0 120 Q80 105 160 120 T320 120 L320 200 L0 200 Z"
            fill="var(--success)"
            opacity="0.75"
          />
          <path
            d="M0 155 Q110 138 220 158 T320 152 L320 200 L0 200 Z"
            fill="var(--accent)"
            opacity="0.45"
          />
          <path
            d="M58 152 Q66 105 84 74"
            stroke="var(--primary)"
            strokeWidth="6"
            strokeLinecap="round"
            fill="none"
          />
          <path
            d="M84 74 Q58 64 42 78 M84 74 Q74 52 96 46 M84 74 Q106 60 118 76 M84 74 Q102 84 114 96"
            stroke="var(--primary)"
            strokeWidth="4"
            strokeLinecap="round"
            fill="none"
          />
        </svg>
      );

    case "fort":
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="72" cy="54" r="24" fill="var(--accent)" opacity="0.85" />
          <path
            d="M0 165 L95 108 L195 135 L320 96 L320 200 L0 200 Z"
            fill="var(--border)"
            opacity="0.7"
          />
          <rect x="108" y="96" width="112" height="68" fill="var(--primary)" opacity="0.9" />
          <path
            d="M108 96 V82 H124 V96 H140 V82 H156 V96 H172 V82 H188 V96 H204 V82 H220 V96"
            fill="var(--primary)"
          />
          <path
            d="M150 164 V134 A14 14 0 0 1 178 134 V164 Z"
            fill="var(--accent)"
          />
          <rect x="124" y="114" width="14" height="20" rx="7" fill="var(--surface)" />
          <rect x="190" y="114" width="14" height="20" rx="7" fill="var(--surface)" />
        </svg>
      );

    case "hills":
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="242" cy="52" r="20" fill="var(--accent)" opacity="0.8" />
          <path
            d="M0 130 Q90 70 185 120 T320 105 L320 200 L0 200 Z"
            fill="var(--primary)"
            opacity="0.22"
          />
          <path
            d="M0 150 Q85 95 170 140 T320 130 L320 200 L0 200 Z"
            fill="var(--success)"
            opacity="0.7"
          />
          <path
            d="M0 172 Q95 125 190 165 T320 155 L320 200 L0 200 Z"
            fill="var(--success)"
          />
          <path
            d="M20 176 Q105 144 190 174"
            stroke="var(--surface)"
            strokeWidth="3"
            strokeLinecap="round"
            fill="none"
            opacity="0.7"
          />
          <path
            d="M135 186 Q215 154 295 178"
            stroke="var(--surface)"
            strokeWidth="3"
            strokeLinecap="round"
            fill="none"
            opacity="0.7"
          />
        </svg>
      );

    case "ghats":
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="160" cy="72" r="30" fill="var(--accent)" opacity="0.9" />
          <rect x="0" y="132" width="320" height="68" fill="var(--success)" opacity="0.55" />
          <rect x="46" y="88" width="54" height="58" fill="var(--primary)" opacity="0.85" />
          <polygon points="42,88 73,54 104,88" fill="var(--primary)" />
          <rect x="24" y="146" width="120" height="12" fill="var(--border)" />
          <rect x="14" y="158" width="142" height="12" fill="var(--border)" />
          <path
            d="M185 162 Q220 152 252 162 L242 174 H195 Z"
            fill="var(--primary)"
          />
          <circle cx="160" cy="170" r="6" fill="var(--accent)" />
        </svg>
      );

    case "ruins":
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="80" cy="56" r="24" fill="var(--accent)" opacity="0.85" />
          <ellipse cx="242" cy="112" rx="44" ry="30" fill="var(--border)" />
          <ellipse cx="268" cy="130" rx="34" ry="24" fill="var(--primary)" opacity="0.25" />
          <rect x="88" y="102" width="14" height="58" fill="var(--primary)" opacity="0.9" />
          <rect x="134" y="102" width="14" height="58" fill="var(--primary)" opacity="0.9" />
          <rect x="180" y="102" width="14" height="58" fill="var(--primary)" opacity="0.9" />
          <rect x="78" y="92" width="126" height="14" rx="2" fill="var(--primary)" />
          <rect x="0" y="160" width="320" height="40" fill="var(--accent)" opacity="0.3" />
        </svg>
      );

    case "palace":
    default:
      return (
        <svg
          viewBox="0 0 320 200"
          aria-hidden="true"
          className="h-full w-full"
          preserveAspectRatio="xMidYMid slice"
        >
          <rect width="320" height="200" fill="var(--bg)" />
          <circle cx="246" cy="52" r="22" fill="var(--accent)" opacity="0.85" />
          <rect x="52" y="106" width="216" height="66" rx="4" fill="var(--primary)" opacity="0.9" />
          <path d="M132 106 Q160 60 188 106 Z" fill="var(--accent)" />
          <path d="M74 106 Q94 74 114 106 Z" fill="var(--success)" opacity="0.85" />
          <path d="M206 106 Q226 74 246 106 Z" fill="var(--success)" opacity="0.85" />
          <rect x="148" y="130" width="24" height="42" rx="12" fill="var(--surface)" />
          <rect x="86" y="128" width="16" height="24" rx="8" fill="var(--surface)" />
          <rect x="218" y="128" width="16" height="24" rx="8" fill="var(--surface)" />
          <rect x="0" y="172" width="320" height="28" fill="var(--border)" opacity="0.6" />
        </svg>
      );
  }
}
