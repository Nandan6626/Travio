const CONTROL_CHARS = /[\u0000-\u001F\u007F]/;

export function safeNext(next) {
  if (typeof next !== "string") return null;
  const trimmed = next.trim();
  if (!trimmed || trimmed.length > 1000) {
    return null;
  }
  if (CONTROL_CHARS.test(trimmed)) {
    return null;
  }
  if (
    !trimmed.startsWith("/") ||
    trimmed.startsWith("//") ||
    trimmed.includes("\\")
  ) {
    return null;
  }
  return trimmed;
}
