import {
  Cloud,
  CloudFog,
  CloudLightning,
  CloudRain,
  Snowflake,
  Sun,
} from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import { weatherIcon } from "@/lib/itinerary";

const ICON_COMPONENTS = {
  sun: Sun,
  cloud: Cloud,
  rain: CloudRain,
  storm: CloudLightning,
  fog: CloudFog,
  snow: Snowflake,
  mixed: Cloud,
};

export default function WeatherChip({ weather }) {
  if (!weather || typeof weather !== "object") return null;

  const iconKey = weatherIcon(weather.summary);
  const WeatherIcon = ICON_COMPONENTS[iconKey] || Cloud;
  const isEstimate = weather.source === "estimate";
  const highRain =
    typeof weather.rain_chance_pct === "number" &&
    weather.rain_chance_pct >= 70;

  const minC = Math.round(weather.temp_min_c);
  const maxC = Math.round(weather.temp_max_c);
  const rainPct = Math.round(weather.rain_chance_pct ?? 0);

  return (
    <Badge
      tone={highRain ? "warning" : "neutral"}
      title={isEstimate ? "Estimated, not a live forecast" : "Forecast from Open-Meteo"}
      className="gap-1.5 py-1 text-xs font-normal"
    >
      <WeatherIcon className="h-3.5 w-3.5 shrink-0" />
      <span>
        {weather.summary} · {minC}–{maxC}°C · {rainPct}% rain
        {isEstimate ? " (typical)" : ""}
      </span>
    </Badge>
  );
}
