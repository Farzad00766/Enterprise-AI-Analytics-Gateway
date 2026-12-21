import { useCallback, useEffect, useRef, useState } from "react";

import { checkHealth, type HealthResult } from "../../api/health";
import {
  backgroundRefreshAllowed,
  healthRefreshInterval,
  type HealthRefreshPurpose,
} from "../../app/refreshPolicy";

export interface HealthSnapshot {
  live: HealthResult | null;
  ready: HealthResult | null;
  /** Initial or manual refresh only; background revalidation never sets this. */
  checking: boolean;
  /** A background revalidation is in flight while existing data stays visible. */
  revalidating: boolean;
  /** True when a refresh failed and the last verified data is retained. */
  stale: boolean;
  checkedAt: Date | null;
}

type RefreshMode = "initial" | "manual" | "background";
type ActiveRequest = {
  controller: AbortController;
  generation: number;
  mode: RefreshMode;
  promise: Promise<boolean>;
};
type VerifiedHealth = {
  live: HealthResult;
  ready: HealthResult;
  checkedAt: Date;
};

const initialState: HealthSnapshot = {
  live: null,
  ready: null,
  checking: true,
  revalidating: false,
  stale: false,
  checkedAt: null,
};

const failedStates = new Set<HealthResult["state"]>([
  "unreachable", "timeout", "invalid_response", "server_error", "busy",
]);

function probeFailed(result: HealthResult): boolean {
  return !result.responseReceived || failedStates.has(result.state);
}

export function useSystemHealth(purpose: HealthRefreshPurpose = "system-health"): HealthSnapshot & {
  refresh: () => Promise<boolean>;
  revalidate: () => Promise<boolean>;
} {
  const [snapshot, setSnapshot] = useState<HealthSnapshot>(initialState);
  const active = useRef<ActiveRequest | null>(null);
  const generation = useRef(0);
  const lastVerified = useRef<VerifiedHealth | null>(null);

  const run = useCallback((mode: RefreshMode): Promise<boolean> => {
    const existing = active.current;
    if (existing) {
      if (mode === "background") return Promise.resolve(false);
      if (existing.mode === "manual" || existing.mode === "initial") return existing.promise;
      existing.controller.abort();
    }
    const requestGeneration = ++generation.current;
    const controller = new AbortController();
    if (mode === "background") {
      setSnapshot((previous) => ({ ...previous, revalidating: true }));
    } else {
      setSnapshot((previous) => ({ ...previous, checking: true, revalidating: false }));
    }

    const promise = Promise.all([
      checkHealth("live", controller.signal),
      checkHealth("ready", controller.signal),
    ]).then(([live, ready]) => {
      if (controller.signal.aborted || requestGeneration !== generation.current) return false;
      const failed = probeFailed(live) || probeFailed(ready);
      if (failed) {
        const baseline = lastVerified.current;
        if (baseline) {
          setSnapshot({
            live: baseline.live,
            ready: baseline.ready,
            checking: false,
            revalidating: false,
            stale: true,
            checkedAt: baseline.checkedAt,
          });
        } else {
          setSnapshot({
            live,
            ready,
            checking: false,
            revalidating: false,
            stale: false,
            checkedAt: new Date(),
          });
        }
        return false;
      }
      const checkedAt = new Date();
      lastVerified.current = { live, ready, checkedAt };
      setSnapshot({
        live,
        ready,
        checking: false,
        revalidating: false,
        stale: false,
        checkedAt,
      });
      return live.state === "alive" && ready.state === "ready";
    }, () => {
      if (controller.signal.aborted || requestGeneration !== generation.current) return false;
      const baseline = lastVerified.current;
      if (baseline) {
        setSnapshot({
          live: baseline.live,
          ready: baseline.ready,
          checking: false,
          revalidating: false,
          stale: true,
          checkedAt: baseline.checkedAt,
        });
      } else {
        const unreachable: HealthResult = { state: "unreachable", responseReceived: false };
        setSnapshot({
          live: unreachable,
          ready: unreachable,
          checking: false,
          revalidating: false,
          stale: false,
          checkedAt: new Date(),
        });
      }
      return false;
    });

    active.current = {
      controller, generation: requestGeneration, mode, promise,
    };
    const clearActive = () => {
      if (active.current?.generation === requestGeneration) active.current = null;
    };
    void promise.then(clearActive, clearActive);
    return promise;
  }, []);

  useEffect(() => {
    void run("initial");
    return () => {
      generation.current += 1;
      active.current?.controller.abort();
      active.current = null;
    };
  }, [run]);

  useEffect(() => {
    const interval = healthRefreshInterval(purpose);
    let timer: ReturnType<typeof setTimeout> | undefined;
    let disposed = false;
    const clear = () => {
      if (timer !== undefined) {
        clearTimeout(timer);
        timer = undefined;
      }
    };
    const schedule = () => {
      clear();
      if (disposed) return;
      timer = setTimeout(() => {
        timer = undefined;
        const tick = async () => {
          if (backgroundRefreshAllowed(document)) await run("background");
          if (!disposed) schedule();
        };
        void tick();
      }, interval);
    };
    const onVisibility = () => {
      if (document.visibilityState === "visible") schedule();
      else clear();
    };
    schedule();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      disposed = true;
      clear();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [purpose, run]);

  const refresh = useCallback(() => run("manual"), [run]);
  const revalidate = useCallback(() => run("background"), [run]);
  return { ...snapshot, refresh, revalidate };
}
