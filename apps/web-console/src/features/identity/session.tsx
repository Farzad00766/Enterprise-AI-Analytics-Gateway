import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { identityRequest, IdentityFailure, type Account } from "./api";
import "./translations";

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
  const run = useCallback(async (action: "login" | "me" | "logout", credentials?: { principalId: string; password: string }) => {
    const number = ++serial.current;
    pending.current?.abort();
    const control = new AbortController();
    pending.current = control;
    operation.current = action === "me" ? "restore" : action;
    setAccount(null);
    setPhase(action === "me" ? "initializing" : action === "login" ? "authenticating" : "logging-out");
    try {
      const result = await identityRequest(action, control.signal, credentials);
      if (number !== serial.current) return;
      setAccount(result);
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
  useEffect(() => {
    void restore();
    const check = () => {
      if (!operation.current && phaseRef.current === "authenticated" && document.visibilityState === "visible") void restore();
    };
    window.addEventListener("focus", check);
    document.addEventListener("visibilitychange", check);
    const timer = setInterval(check, 60000);
    return () => {
      ++serial.current; pending.current?.abort(); clearInterval(timer);
      window.removeEventListener("focus", check); document.removeEventListener("visibilitychange", check);
    };
  }, [restore]);
  return <Context.Provider value={{
    phase, account, restore,
    login: (principalId, password) => run("login", { principalId, password }),
    logout: () => run("logout"),
  }}>{children}</Context.Provider>;
}
export function ProtectedRoute() {
  const { phase } = useSession();
  const { t } = useTranslation();
  if (phase === "initializing" || phase === "logging-out") return <p role="status" className="p-8">{t("identity.checking")}</p>;
  return phase === "authenticated" ? <Outlet /> : <Navigate to="/login" replace />;
}
