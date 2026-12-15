import { useCallback, useEffect, useRef, useState } from "react";

import { checkHealth, type HealthResult } from "../../api/health";

export interface HealthSnapshot {
  live: HealthResult | null;
  ready: HealthResult | null;
  checking: boolean;
  checkedAt: Date | null;
}

const initialState: HealthSnapshot = {
  live: null,
  ready: null,
  checking: false,
  checkedAt: null,
};

export function useSystemHealth(): HealthSnapshot & { refresh: () => Promise<boolean> } {
  const [snapshot, setSnapshot] = useState<HealthSnapshot>(initialState);
  const controller = useRef<AbortController | null>(null);

  const run = useCallback(async () => {
    controller.current?.abort();
    const signal = new AbortController();
    controller.current = signal;

    setSnapshot((previous) => ({ ...previous, checking: true }));
    const liveRequest = checkHealth("live", signal.signal);
    const readyRequest = checkHealth("ready", signal.signal);

    return Promise.all([liveRequest, readyRequest]).then(
      ([live, ready]) => {
        if (signal.signal.aborted) return false;
        setSnapshot({ live, ready, checking: false, checkedAt: new Date() });
        return live.state === "alive" && ready.state === "ready";
      },
      () => {
        // Abort during refresh is expected; keep the last snapshot.
        if (!signal.signal.aborted) {
          setSnapshot((previous) => ({ ...previous, checking: false }));
        }
        return false;
      }
    );
  }, []);

  useEffect(() => {
    void run();
    return () => controller.current?.abort();
  }, [run]);

  return { ...snapshot, refresh: run };
}
