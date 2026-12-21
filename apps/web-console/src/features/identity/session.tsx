import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { AppLoading } from "../../app/AppLoading";
import { REFRESH_POLICY } from "../../app/refreshPolicy";
import { identityRequest, IdentityFailure, type Account } from "./api";
import "./translations";

function sameAccount(previous: Account | null, next: Account): boolean {
  return previous !== null
    && previous.principalId === next.principalId
    && previous.principalType === next.principalType
    && previous.displayName === next.displayName
    && previous.status === next.status
    && previous.version === next.version;
}

type Phase = "initializing" | "unauthenticated" | "authenticating" | "authenticated" | "expired" | "unavailable" | "invalid" | "logging-out" | "uncertain";
type Session = {
  phase: Phase; account: Account | null;
  login: (id: string, password: string) => Promise<void>;
  logout: () => Promise<void>; restore: () => Promise<void>;
};
const Context = createContext<Session | null>(null);
export function useSession() {
  const value = useContext(Context);
  if (!value) throw new Error("SessionProvider required");
  return value;
}
export function SessionProvider({ children }: { children: ReactNode }) {
  const [phase, setPhase] = useState<Phase>("initializing");
  const [account, setAccount] = useState<Account | null>(null);
  const phaseRef = useRef(phase);
  phaseRef.current = phase;
  const serial = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const operation = useRef<"login" | "restore" | "logout" | null>(null);
  const run = useCallback(async (
    action: "login" | "me" | "logout",
    credentials?: { principalId: string; password: string },
    options?: { background?: boolean },
  ) => {
    const background = options?.background === true;
    const number = ++serial.current;
    pending.current?.abort();
    const control = new AbortController();
    pending.current = control;
    operation.current = action === "me" ? "restore" : action;
    if (!background) {
      setAccount(null);
      setPhase(action === "me" ? "initializing" : action === "login" ? "authenticating" : "logging-out");
    }
    try {
      const result = await identityRequest(action, control.signal, credentials);
      if (number !== serial.current) return;
      if (result) {
        const nextAccount = result;
        setAccount((previous) => background && sameAccount(previous, nextAccount) ? previous : nextAccount);
      } else {
        setAccount(null);
      }
      setPhase(result ? "authenticated" : "unauthenticated");
    } catch (error) {
      if (number !== serial.current) return;
      setAccount(null);
      if (action === "logout") setPhase("uncertain");
      else if (error instanceof IdentityFailure) {
        setPhase(error.kind === "denied" ? (action === "me" ? "expired" : "unauthenticated") : error.kind);
      } else setPhase("unavailable");
      if (action !== "me") throw error;
    } finally {
      if (number === serial.current) { operation.current = null; pending.current = null; }
    }
  }, []);
  const restore = useCallback(() => run("me"), [run]);
  const revalidate = useCallback(() => run("me", undefined, { background: true }), [run]);
  useEffect(() => {
    void restore();
    const check = () => {
      if (!operation.current && phaseRef.current === "authenticated" && document.visibilityState === "visible") void revalidate();
    };
    window.addEventListener("focus", check);
    document.addEventListener("visibilitychange", check);
    const timer = setInterval(check, REFRESH_POLICY.sessionRevalidationMs);
    return () => {
      ++serial.current; pending.current?.abort(); clearInterval(timer);
      window.removeEventListener("focus", check); document.removeEventListener("visibilitychange", check);
    };
  }, [revalidate, restore]);
  return <Context.Provider value={{
    phase, account, restore,
    login: (principalId, password) => run("login", { principalId, password }),
    logout: () => run("logout"),
  }}>{children}</Context.Provider>;
}
export function ProtectedRoute() {
  const { phase } = useSession();
  if (phase === "initializing" || phase === "logging-out") {
    return <AppLoading labelKey="identity.checking" />;
  }
  return phase === "authenticated" ? <Outlet /> : <Navigate to="/login" replace />;
}
