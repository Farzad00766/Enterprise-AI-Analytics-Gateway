import { Building2, Boxes, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@eaag/shared-ui";
import "./organizations.css";

/** Presentation only: never infer membership, permission or operational context. */
export function ScopeAvatar({ workspace = false }: { workspace?: boolean }) {
  const Icon = workspace ? Boxes : Building2;
  return <span className="org-avatar" aria-hidden="true"><Icon size={20} /></span>;
}

export function LifecycleBadge({ value, children }: { value: string; children: ReactNode }) {
  return (
    <Badge variant={value === "active" ? "success" : "warning"} className={`org-status ${value === "blocked" ? "org-status-blocked" : ""}`}>
      <span className="org-status-dot" aria-hidden="true" />{children}
    </Badge>
  );
}

export function ManagementNote({ children }: { children: ReactNode }) {
  return <p className="org-management-note"><ShieldCheck size={15} aria-hidden="true" /><span>{children}</span></p>;
}
