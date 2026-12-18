"use client";

import { useEffect, useState } from "react";

export function useNow(intervalMs = 60000) {
  const [now, setNow] = useState(null);

  useEffect(() => {
    const init = setTimeout(() => setNow(Date.now()), 0);
    const timer = setInterval(() => setNow(Date.now()), intervalMs);
    return () => {
      clearTimeout(init);
      clearInterval(timer);
    };
  }, [intervalMs]);

  return now;
}
