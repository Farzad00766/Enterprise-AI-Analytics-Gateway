"""Inert, bounded diagnostics: no source excerpts, locals, environment or private paths."""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    "interpreter_validation", "repository_root_resolution",
    "authorized_source_root_discovery", "required_layout_validation",
    "shadow_source_detection", "internal_package_resolution",
    "external_dependency_validation", "internal_origin_verification",
    "entry_point_readiness", "dynamic_capability_loading", "evidence_serialization",
)


def safe_message(error):
    """Only allow known contract messages; arbitrary exception text is untrusted."""
    try:
        message = str(error)
    except Exception:
        return "[exception message unavailable]"
    if re.fullmatch(
        r"(?:BOOTSTRAP|PINNED|INTERNAL|EXTERNAL|PACKAGE|MODULE|DYNAMIC|ENTRY|REQUIRED|"
        r"SUPPORTING|ORCHESTRATOR|CANDIDATE|ONE_OR_MORE|REPOSITORY|LINKED)_[A-Z_]{1,100}",
        message,
    ):
        return message
    if isinstance(error, TypeError):
        # Preserve Python's relevant type-contract wording, never arbitrary values.
        match = re.fullmatch(
            r"expected str, bytes or os\.PathLike object, not ([A-Za-z_][A-Za-z0-9_]*)",
            message,
        )
        if match:
            return "expected str, bytes or os.PathLike object, not " + match[1]
    return "[untrusted exception text withheld; sha256=" + hashlib.sha256(
        message.encode("utf-8", errors="replace"),
    ).hexdigest() + "]"


def exception_diagnostic(error, *, step, candidate_sha256, exit_code, root=ROOT):
    """Capture repository-relative frames and bounded cause/context, without locals."""
    chain, seen = [], set()
    current, relation = error, "original"
    while current is not None and id(current) not in seen and len(chain) < 8:
        seen.add(id(current))
        frames = []
        tb = current.__traceback__
        while tb is not None:
            filename = Path(tb.tb_frame.f_code.co_filename)
            try:
                relative = filename.resolve().relative_to(Path(root).resolve()).as_posix()
            except (OSError, ValueError):
                relative = None
            if relative:
                frames.append({
                    "file": relative, "function": tb.tb_frame.f_code.co_name,
                    "line": tb.tb_lineno,
                })
            tb = tb.tb_next
        chain.append({
            "relation": relation, "exceptionClass": type(current).__name__,
            "message": safe_message(current), "frames": frames[-12:],
        })
        if current.__cause__ is not None:
            current, relation = current.__cause__, "cause"
        else:
            current, relation = current.__context__, "context"
    module = getattr(error, "module", None) or getattr(error, "name", None)
    if not isinstance(module, str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,180}", module):
        module = None
    return {
        "step": step, "exceptionClass": type(error).__name__,
        "message": safe_message(error),
        "location": next(
            (entry["frames"][-1] for entry in chain if entry["frames"]), None,
        ),
        "chain": chain, "failedModule": module,
        "candidateSha256": candidate_sha256, "nativeExitCode": exit_code,
    }


def run_step(record, name, action):
    """Only executed steps become PASS/FAIL; dependent unexecuted steps stay unknown."""
    record["currentStep"] = name
    try:
        value = action()
    except Exception:
        record["steps"][name] = "FAIL"
        record["failedStep"] = name
        raise
    record["steps"][name] = "PASS"
    return value
