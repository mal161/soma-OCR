import { useEffect, useState } from "react";

export type Health = { state: "checking" } | { state: "up"; engine: string; languages: string[] } | { state: "down" };

/** Asks /health once on load and again every minute, so the sidebar status reflects the instance right now. */
export function useHealth(): Health {
  const [health, setHealth] = useState<Health>({ state: "checking" });
  useEffect(() => {
    let alive = true;
    const check = async () => {
      try {
        const res = await fetch("/health", { cache: "no-store" });
        const body = await res.json();
        if (alive) setHealth(res.ok && body.ok ? { state: "up", engine: body.engine, languages: body.languages } : { state: "down" });
      } catch {
        if (alive) setHealth({ state: "down" });
      }
    };
    check();
    const timer = window.setInterval(check, 60_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);
  return health;
}
