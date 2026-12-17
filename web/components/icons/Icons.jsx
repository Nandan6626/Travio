import { cn } from "@/lib/cn";

function baseSvgProps(className) {
  return {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: "1.75",
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": "true",
    className: cn("h-5 w-5 shrink-0", className),
  };
}

export function Home({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M3 10.5L12 3l9 7.5" />
      <path d="M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5" />
    </svg>
  );
}

export function Sparkle({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3Z" />
      <path d="M18.5 16.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z" />
    </svg>
  );
}

export function Suitcase({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <rect x="3" y="7" width="18" height="13" rx="2.5" />
      <path d="M9 7V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v2" />
      <path d="M3 12h18" />
    </svg>
  );
}

export function Compass({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="12" cy="12" r="9" />
      <polygon points="15.5 8.5 13.8 13.8 8.5 15.5 10.2 10.2 15.5 8.5" />
    </svg>
  );
}

export function Heart({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 20s-7-4.5-8.5-9.2C2.3 7 5 4 8.3 4c1.7 0 3.1.9 3.7 2.2C12.6 4.9 14 4 15.7 4 19 4 21.7 7 20.5 10.8 19 15.5 12 20 12 20Z" />
    </svg>
  );
}

export function User({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="12" cy="8" r="3.75" />
      <path d="M5 20a7 7 0 0 1 14 0" />
    </svg>
  );
}

export function LogOut({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <path d="M16 17l5-5-5-5" />
      <path d="M21 12H9" />
    </svg>
  );
}

export function Menu({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M4 7h16" />
      <path d="M4 12h16" />
      <path d="M4 17h16" />
    </svg>
  );
}

export function ChevronDown({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6 9l6 6 6-6" />
    </svg>
  );
}

export function ArrowRight({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M5 12h14" />
      <path d="M13 6l6 6-6 6" />
    </svg>
  );
}

export function Calendar({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M8 3v4" />
      <path d="M16 3v4" />
      <path d="M3 10h18" />
    </svg>
  );
}

export function MapPin({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 1 1 13 0c0 5.4-6.5 11-6.5 11Z" />
      <circle cx="12" cy="10" r="2.25" />
    </svg>
  );
}

export function Sun({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 3v2" />
      <path d="M12 19v2" />
      <path d="M5.6 5.6l1.4 1.4" />
      <path d="M17 17l1.4 1.4" />
      <path d="M3 12h2" />
      <path d="M19 12h2" />
      <path d="M5.6 18.4L7 17" />
      <path d="M17 7l1.4-1.4" />
    </svg>
  );
}

export function Users({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="9" cy="8.5" r="3" />
      <path d="M3.5 19.5a5.5 5.5 0 0 1 11 0" />
      <circle cx="16.5" cy="9.5" r="2.25" />
      <path d="M16.5 14.5a4.5 4.5 0 0 1 4 4.5" />
    </svg>
  );
}

export function Search({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  );
}

export function Utensils({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M5 3v7a2.5 2.5 0 0 0 5 0V3" />
      <path d="M7.5 3v18" />
      <path d="M16 3v18" />
      <path d="M16 3c2.2 0 3.5 1.8 3.5 4.5S18.2 12 16 12" />
    </svg>
  );
}

export function Bed({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M3 7v11" />
      <path d="M21 11v7" />
      <path d="M3 14h18" />
      <path d="M3 11h8a3 3 0 0 1 3 3" />
      <circle cx="7" cy="9" r="1.5" />
    </svg>
  );
}

export function Trees({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 3l5 7h-3l4 6H6l4-6H7l5-7Z" />
      <path d="M12 16v5" />
    </svg>
  );
}

export function Landmark({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M3 20h18" />
      <path d="M4 10h16" />
      <path d="M12 3l8 7H4l8-7Z" />
      <path d="M7 10v10" />
      <path d="M12 10v10" />
      <path d="M17 10v10" />
    </svg>
  );
}

export function ShoppingBag({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6 7h12l1 13H5L6 7Z" />
      <path d="M9 7V6a3 3 0 0 1 6 0v1" />
    </svg>
  );
}

export function Phone({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2Z" />
    </svg>
  );
}

export function Globe({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18" />
      <path d="M12 3a13 13 0 0 1 0 18" />
      <path d="M12 3a13 13 0 0 0 0 18" />
    </svg>
  );
}

export function Clock({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

export function ExternalLink({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M14 4h6v6" />
      <path d="M10 14L20 4" />
      <path d="M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5" />
    </svg>
  );
}

export function Close({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6 6l12 12" />
      <path d="M18 6l-12 12" />
    </svg>
  );
}

export function Check({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M5 12l5 5L20 7" />
    </svg>
  );
}

export function MoreHorizontal({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="6" cy="12" r="1.25" fill="currentColor" stroke="none" />
      <circle cx="12" cy="12" r="1.25" fill="currentColor" stroke="none" />
      <circle cx="18" cy="12" r="1.25" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function Trash({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M4 7h16" />
      <path d="M10 11v6" />
      <path d="M14 11v6" />
      <path d="M6 7l1 13a1.5 1.5 0 0 0 1.5 1.5h7A1.5 1.5 0 0 0 17 20l1-13" />
      <path d="M9 7V4.5A1.5 1.5 0 0 1 10.5 3h3A1.5 1.5 0 0 1 15 4.5V7" />
    </svg>
  );
}

export function Cloud({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6.5 18h11a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 7.6 8.6 3.8 3.8 0 0 0 6.5 18Z" />
    </svg>
  );
}

export function CloudRain({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6.5 15h11a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 7.6 5.6 3.8 3.8 0 0 0 6.5 15Z" />
      <path d="M9 18l-1 3" />
      <path d="M13 18l-1 3" />
      <path d="M17 18l-1 3" />
    </svg>
  );
}

export function CloudLightning({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6.5 15h11a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 7.6 5.6 3.8 3.8 0 0 0 6.5 15Z" />
      <path d="M13 15l-2 4h3l-2 3" />
    </svg>
  );
}

export function CloudFog({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6.5 14h11a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 7.6 4.6 3.8 3.8 0 0 0 6.5 14Z" />
      <path d="M5 17.5h14" />
      <path d="M7 20.5h10" />
    </svg>
  );
}

export function Snowflake({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 3v18" />
      <path d="M5 7l14 10" />
      <path d="M19 7L5 17" />
    </svg>
  );
}

export function Copy({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}

export function Printer({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M6 9V4h12v5" />
      <rect x="3" y="9" width="18" height="8" rx="2" />
      <rect x="6" y="14" width="12" height="6" rx="1" />
    </svg>
  );
}

export function Car({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M5 16v2a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-4l2.2-5A2 2 0 0 1 6 8h12a2 2 0 0 1 1.8 1l2.2 5v4a1 1 0 0 1-1 1h-1a1 1 0 0 1-1-1v-2H5Z" />
      <circle cx="6.5" cy="14" r="1" fill="currentColor" stroke="none" />
      <circle cx="17.5" cy="14" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function AlertTriangle({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 3L2 20h20L12 3Z" />
      <path d="M12 10v4" />
      <circle cx="12" cy="17" r="0.75" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function RotateCcw({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
      <path d="M3 3v5h5" />
    </svg>
  );
}

export function GripVertical({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <circle cx="9" cy="6" r="1" fill="currentColor" stroke="none" />
      <circle cx="15" cy="6" r="1" fill="currentColor" stroke="none" />
      <circle cx="9" cy="12" r="1" fill="currentColor" stroke="none" />
      <circle cx="15" cy="12" r="1" fill="currentColor" stroke="none" />
      <circle cx="9" cy="18" r="1" fill="currentColor" stroke="none" />
      <circle cx="15" cy="18" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function Plane({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z" />
    </svg>
  );
}

export function Plus({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </svg>
  );
}

export function Wallet({ className }) {
  return (
    <svg {...baseSvgProps(className)}>
      <path d="M19 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0 0 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5" />
      <path d="M16 14h2" />
    </svg>
  );
}

const ICON_MAP = {
  home: Home,
  sparkle: Sparkle,
  suitcase: Suitcase,
  compass: Compass,
  heart: Heart,
  user: User,
  logout: LogOut,
  menu: Menu,
  "chevron-down": ChevronDown,
  "arrow-right": ArrowRight,
  calendar: Calendar,
  "map-pin": MapPin,
  sun: Sun,
  users: Users,
  search: Search,
  utensils: Utensils,
  bed: Bed,
  trees: Trees,
  landmark: Landmark,
  "shopping-bag": ShoppingBag,
  phone: Phone,
  globe: Globe,
  clock: Clock,
  "external-link": ExternalLink,
  close: Close,
  check: Check,
  "more-horizontal": MoreHorizontal,
  trash: Trash,
  cloud: Cloud,
  "cloud-rain": CloudRain,
  "cloud-lightning": CloudLightning,
  "cloud-fog": CloudFog,
  snowflake: Snowflake,
  copy: Copy,
  printer: Printer,
  car: Car,
  "alert-triangle": AlertTriangle,
  "rotate-ccw": RotateCcw,
  "grip-vertical": GripVertical,
  plane: Plane,
  plus: Plus,
  wallet: Wallet,
};

export function Icon({ name, className }) {
  const Component = ICON_MAP[name] || Home;
  return <Component className={className} />;
}
