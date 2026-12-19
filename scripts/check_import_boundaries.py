"""AST import graph for the implemented slice; not a sandbox or authorization engine."""

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "eaag_domain": ROOT / "packages/domain/src/eaag_domain",
    "eaag_application": ROOT / "packages/application/src/eaag_application",
    "eaag_control_plane": ROOT / "apps/control-plane/src/eaag_control_plane",
    "eaag_persistence": ROOT / "packages/persistence/src/eaag_persistence",
    "eaag_identity_adapters": ROOT / "packages/identity-adapters/src/eaag_identity_adapters",
    "eaag_policy_engine": ROOT / "packages/policy-engine/src/eaag_policy_engine",
}


def imported_modules(source: str, module: str, is_package: bool = False) -> set[str]:
    imports: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parent = module.split(".") if is_package else module.split(".")[:-1]
                parent = parent[: len(parent) - node.level + 1]
                target = ".".join(parent + ([node.module] if node.module else []))
            else:
                target = node.module or ""
            imports.add(target)
            for alias in node.names:
                if alias.name in {
                    "model",
                    "repository",
                    "repositories",
                    "internal",
                    "adapters",
                    "testing",
                }:
                    imports.add(target + "." + alias.name)
                if node.module == "builtins" and alias.name in {"eval", "exec", "__import__"}:
                    imports.add("FORBIDDEN_DYNAMIC_EXECUTION")
                if alias.name == "*":
                    imports.add("FORBIDDEN_STAR_IMPORT")
            if node.module is None:
                imports.update(target + "." + alias.name for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"__import__", "eval", "exec"}:
                imports.add("FORBIDDEN_DYNAMIC_EXECUTION")
    return imports


def violations(module: str, imports: set[str]) -> list[str]:
    layer = module.split(".")[0]
    allowed = {
        "eaag_domain": {"eaag_domain"},
        "eaag_application": {"eaag_domain", "eaag_application"},
        "eaag_persistence": {
            "eaag_domain",
            "eaag_application",
            "eaag_persistence",
            "sqlalchemy",
            "psycopg",
        },
        "eaag_control_plane": set(SOURCES),
        "eaag_identity_adapters": {
            "eaag_identity_adapters",
            "eaag_domain",
            "eaag_application",
            "argon2",
        },
        "eaag_policy_engine": {"eaag_policy_engine", "eaag_domain", "eaag_application"},
    }[layer]
    if module in {"eaag_control_plane.postgresql_test", "eaag_control_plane.acc01_postgresql"}:
        allowed = allowed | {"sqlalchemy"}
    if module == "eaag_control_plane.http":
        allowed = allowed | {"fastapi", "pydantic", "starlette"}
    if module in {
        "eaag_control_plane.__main__", "eaag_control_plane.identity_runtime",
        "eaag_control_plane.organization_runtime", "eaag_control_plane.acc01_runtime",
    }:
        allowed = allowed | {"uvicorn"}
    failures: list[str] = []
    for target in sorted(imports):
        root = target.split(".")[0]
        if layer == "eaag_policy_engine" and root == "eaag_application":
            if (
                not (
                    module == "eaag_policy_engine.information"
                    and target
                    in {
                        "eaag_application.context.service",
                        "eaag_application.identity.session_ports",
                    }
                )
                and target != "eaag_application.policy.ports"
            ):
                failures.append(f"{module} -> {target}: policy adapter may use owned ports only")
        if (
            root == "eaag_policy_engine"
            and layer == "eaag_control_plane"
            and module not in {
                "eaag_control_plane.policy_test", "eaag_control_plane.identity_runtime",
            }
        ):
            failures.append(f"{module} -> {target}: policy adapters outside explicit test host")
        if layer == "eaag_policy_engine" and root in {
            "socket",
            "subprocess",
            "urllib",
            "http",
            "sqlite3",
            "pathlib",
            "os",
        }:
            failures.append(f"{module} -> {target}: reference policy side-effect boundary")
        if layer == "eaag_persistence" and target.startswith("eaag_application."):
            persistence_ports = {
                "eaag_application.organizations.ports",
                "eaag_application.policy.ports",
                "eaag_application.identity.ports",
                "eaag_application.governance.ports",
                "eaag_application.identity.eligibility",
                "eaag_application.organizations.eligibility",
                "eaag_application.identity.session_ports",
                "eaag_application.organizations.context_ports",
                "eaag_application.audit.ports",
                "eaag_application.audit.operation_ports",
                "eaag_application.audit.approval_binding",
            }
            if module == "eaag_persistence.acc01_management":
                persistence_ports = persistence_ports | {"eaag_application.context.service"}
            if target not in persistence_ports and not (
                module in {
                    "eaag_persistence.context_governance",
                    "eaag_persistence.fp005_management_context",
                    "eaag_persistence.acc01_management",
                }
                and target == "eaag_application.governance"
            ) and not (
                module == "eaag_persistence.memory_management"
                and target in {
                    "eaag_application.organizations.creation",
                    "eaag_application.coordination.initial_administration",
                    "eaag_application.governance.candidates",
                    "eaag_application.context.service",
                }
            ):
                failures.append(f"{module} -> {target}: persistence may use application ports only")
        if layer == "eaag_control_plane" and root == "eaag_persistence":
            if module not in {
                "eaag_control_plane.postgresql_test",
                "eaag_control_plane.identity_test",
                "eaag_control_plane.access_test",
                "eaag_control_plane.coordination_test",
                "eaag_control_plane.context_test",
                "eaag_control_plane.identity_runtime",
                "eaag_control_plane.organization_runtime",
                "eaag_control_plane.management_composition",
                "eaag_control_plane.acc01_postgresql",
                "eaag_control_plane.acc01_runtime",
            }:
                failures.append(f"{module} -> {target}: persistence outside explicit test host")
        if (
            layer == "eaag_control_plane"
            and root == "eaag_identity_adapters"
            and module not in {
                "eaag_control_plane.identity_test", "eaag_control_plane.identity_runtime",
                "eaag_control_plane.organization_runtime",
                "eaag_control_plane.management_composition",
                "eaag_control_plane.acc01_runtime",
            }
        ):
            failures.append(f"{module} -> {target}: identity adapters outside explicit test host")
        if root not in allowed and root not in sys.stdlib_module_names:
            failures.append(f"{module} -> {target}: forbidden layer or third-party dependency")
        if root == "importlib" or root == "FORBIDDEN_DYNAMIC_EXECUTION":
            failures.append(f"{module} -> {target}: dynamic imports/execution not permitted")
        if layer == "eaag_domain" and root in {
            "socket",
            "subprocess",
            "urllib",
            "http",
            "sqlite3",
            "pathlib",
            "os",
        }:
            failures.append(f"{module} -> {target}: domain side-effect boundary")
        for namespace in ("eaag_domain", "eaag_application"):
            parts = module.split(".")
            dependency = target.split(".")
            if (
                layer == namespace
                and root == namespace
                and len(parts) > 2
                and len(dependency) > 2
                and parts[1] != dependency[1]
                and dependency[1] not in {"values", "errors"}
                and parts[1] not in {"testing", "coordination"}
                and not (namespace == "eaag_application" and parts[1] == "context")
                and not (
                    module == "eaag_application.policy.ports"
                    and target == "eaag_application.governance.ports"
                )
            ):
                failures.append(f"{module} -> {target}: foreign context internals")
            if (
                layer == "eaag_application"
                and parts[1] in {"coordination", "context"}
                and root == namespace
                and len(dependency) > 2
                and dependency[1] != parts[1]
                and dependency[-1]
                not in (
                    {"ports", "eligibility", "session_ports", "context_ports"}
                    if parts[1] == "context"
                    else {"ports", "eligibility"}
                )
                and not (
                    module == "eaag_application.coordination.audit_operation"
                    and target == "eaag_application.audit.operation_ports"
                )
            ):
                failures.append(f"{module} -> {target}: coordination must use public facades/ports")
        if root == "eaag_domain" and layer != "eaag_domain":
            parts = target.split(".")
            if len(parts) > 2 and parts[-1] not in {"ports"}:
                failures.append(
                    f"{module} -> {target}: use domain public facade or repository port"
                )
        if layer == "eaag_application" and module.startswith("eaag_application.organizations."):
            if target.startswith("eaag_domain.") and target.split(".")[1] not in {
                "organizations",
                "values",
                "errors",
            }:
                failures.append(f"{module} -> {target}: foreign bounded-context state")
        if target.startswith("eaag_application.testing") and layer == "eaag_control_plane":
            if module not in {"eaag_control_plane.isolated", "eaag_control_plane.access_test"}:
                failures.append(f"{module} -> {target}: fake adapters outside isolated composition")
    return failures


def cycle_in(graph: dict[str, set[str]]) -> bool:
    done: set[str] = set()
    active: set[str] = set()

    def visit(node: str) -> bool:
        if node in active:
            return True
        if node in done:
            return False
        active.add(node)
        for target in graph.get(node, set()):
            if target in graph and visit(target):
                return True
        active.remove(node)
        done.add(node)
        return False

    return any(visit(node) for node in graph)


def inspect_graph() -> tuple[dict[str, set[str]], list[str]]:
    graph: dict[str, set[str]] = {}
    failures: list[str] = []
    for namespace, directory in SOURCES.items():
        for file in sorted(directory.rglob("*.py")):
            parts = file.relative_to(directory).with_suffix("").parts
            suffix = parts[:-1] if parts[-1] == "__init__" else parts
            module = ".".join((namespace, *suffix))
            graph[module] = imported_modules(
                file.read_text(encoding="utf-8"), module, file.name == "__init__.py"
            )
            failures.extend(violations(module, graph[module]))
    if cycle_in(graph):
        failures.append("Implemented module import graph contains a cycle")
    return graph, failures


if __name__ == "__main__":
    graph, failures = inspect_graph()
    print(json.dumps({"modules": len(graph), "violations": failures}, indent=2))
    sys.exit(bool(failures))
