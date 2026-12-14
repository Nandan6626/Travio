"use client";

import { useSyncExternalStore } from "react";
import Button from "@/components/ui/Button";

function resolveTheme() {
  const explicit = document.documentElement.getAttribute("data-theme");
  if (explicit === "dark" || explicit === "light") return explicit;
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function subscribeTheme(callback) {
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const observer = new MutationObserver(callback);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  media.addEventListener("change", callback);
  return () => {
    observer.disconnect();
    media.removeEventListener("change", callback);
  };
}

export default function ThemeToggle({ className }) {
  const theme = useSyncExternalStore(
    subscribeTheme,
    resolveTheme,
    () => null
  );

  function toggleTheme() {
    const current = resolveTheme();
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
  }

  return (
    <Button
      variant="secondary"
      size="md"
      onClick={toggleTheme}
      aria-pressed={theme ? theme === "dark" : undefined}
      className={className}
    >
      {theme === "dark"
        ? "Switch to light mode"
        : theme === "light"
          ? "Switch to dark mode"
          : "Toggle theme"}
    </Button>
  );
}
