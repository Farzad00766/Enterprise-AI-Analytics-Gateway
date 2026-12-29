"""Owner-operated lifecycle for the attested isolated IAM P01 app process.

No process or network action on import. Uses exact run attestation/credential
paths, bounded readiness/termination timeouts and sanitized diagnostics. A stop
followed by start is an actual new operating-system process, not a new database
connection or in-process object.
"""
import argparse
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "scripts" / "iam_p01_isolated_runtime_app.py"
FORBIDDEN_PORTS = {55485, 55486, 55487, 55488, 55489, 8765}


def _require(value, message):
    if not value:
        raise SystemExit("Isolated runtime refused: " + message)


def load_run(directory):
    run_dir = Path(directory).resolve()
    _require(run_dir.is_dir() and not run_dir.is_symlink(), "run directory")
    attestation_path = run_dir / "attestation.json"
    _require(attestation_path.is_file() and not attestation_path.is_symlink(), "attestation")
    raw = attestation_path.read_bytes()
    attestation = json.loads(raw.decode("utf-8"))
    _require(attestation.get("schemaVersion") == "iam-p01-isolated-attestation-v1"
             and attestation.get("profile") == "nexus-isolated-validation-v1",
             "isolated attestation profile")
    _require(isinstance(attestation.get("taskId"), str)
             and attestation["taskId"].startswith("nexus-val-"), "task identity")
    _require(attestation.get("database") == "nexus_val_" + attestation["taskId"].removeprefix("nexus-val-"),
             "database identity")
    _require(attestation.get("marker") == "nexus-validation:" + attestation["taskId"], "marker")
    _require(attestation.get("revision") == "acc01_008", "revision")
    _require(attestation.get("productionAllowed") is False, "production boundary")
    credentials = run_dir / "credentials"
    _require(credentials.is_dir() and not credentials.is_symlink(), "credentials directory")
    for role in ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator"):
        path = credentials / role
        _require(path.is_file() and not path.is_symlink(), "credential file")
    return run_dir, attestation_path, attestation, credentials, hashlib.sha256(raw).hexdigest()


def _state_path(run_dir):
    return run_dir / "runtime-process.json"


def _read_state(run_dir):
    path = _state_path(run_dir)
    if not path.is_file() or path.is_symlink():
        return None
    return json.loads(path.read_text("utf-8"))


def _write_state(run_dir, state):
    path = _state_path(run_dir)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _pid_alive(pid):
    if type(pid) is not int or pid <= 0:
        return False
    if os.name == "nt":
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 f"if (Get-Process -Id {pid} -ErrorAction SilentlyContinue) {{ '1' }} else {{ '0' }}"],
                capture_output=True, text=True, timeout=15, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            raise SystemExit("Isolated runtime refused: process inspection unavailable") from None
        return result.returncode == 0 and result.stdout.strip() == "1"
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _process_command(pid):
    if os.name == "nt":
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                capture_output=True, text=True, timeout=15, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        return result.stdout.strip() if result.returncode == 0 else ""
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode("utf-8", "replace").replace("\x00", " ")
    except OSError:
        return ""


def _owned(state, attestation_path, run_dir, attestation):
    pid = state.get("pid")
    _require(_pid_alive(pid), "recorded runtime process is not alive")
    command = _process_command(pid)
    _require(str(WORKER) in command and str(attestation_path) in command and str(run_dir / "credentials") in command,
             "process command ownership mismatch")
    _require(state.get("taskId") == attestation["taskId"]
             and state.get("database") == attestation["database"]
             and state.get("marker") == attestation["marker"]
             and state.get("revision") == attestation["revision"], "process target binding mismatch")
    return pid


def _http_ready(port, timeout=2):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/v1/health/ready", method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and data == {"status": "ready"}
    except Exception:
        return False


def _http_live(port, timeout=2):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/v1/health/live", method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and data == {"status": "alive"}
    except Exception:
        return False


def _free_port(attestation):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    _require(1024 <= port <= 65535 and port not in FORBIDDEN_PORTS
             and port != attestation["port"], "application loopback port")
    return port


def stop_runtime(run_dir, attestation_path, attestation, timeout=10):
    state = _read_state(run_dir)
    _require(state is not None, "runtime process state missing")
    if not state.get("running", False):
        return {"status": "already_stopped", "pid": state.get("pid")}
    pid = _owned(state, attestation_path, run_dir, attestation)
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and _pid_alive(pid):
        time.sleep(0.2)
    if _pid_alive(pid):
        try:
            os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
        except OSError:
            pass
        time.sleep(0.5)
    _require(not _pid_alive(pid), "process did not stop within bound")
    state.update({"running": False})
    _write_state(run_dir, state)
    return {"status": "stopped", "pid": pid}


def start_runtime(run_dir, attestation_path, attestation, credentials, port, operator,
                  initial_administrator, console_directory, timeout=25):
    _require(isinstance(operator, str) and operator and operator != initial_administrator, "distinct principals")
    _require(isinstance(initial_administrator, str) and initial_administrator, "initial administrator")
    existing = _read_state(run_dir)
    if existing is not None and existing.get("running") is True:
        _require(False, "runtime already running; use restart")
    if not console_directory and existing is not None:
        console_directory = existing.get("consoleDirectory")
    if port is None:
        port = _free_port(attestation)
    _require(1024 <= port <= 65535 and port not in FORBIDDEN_PORTS and port != attestation["port"],
             "application loopback port")
    log_path = run_dir / "runtime-process.log"
    _require(not log_path.is_symlink(), "runtime log path")
    log = log_path.open("ab")
    command = [
        sys.executable, str(WORKER), "--attestation", str(attestation_path),
        "--credentials", str(credentials), "--operator", operator,
        "--initial-administrator", initial_administrator, "--port", str(port),
    ]
    if console_directory:
        command += ["--console-directory", str(console_directory)]
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"PYTHONPATH", "PYTHONHOME"}}
    environment["PYTHONPATH"] = os.pathsep.join([
        str(ROOT / "packages/domain/src"), str(ROOT / "packages/application/src"),
        str(ROOT / "packages/persistence/src"), str(ROOT / "packages/identity-adapters/src"),
        str(ROOT / "packages/policy-engine/src"), str(ROOT / "apps/control-plane/src"),
    ])
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONNOUSERSITE"] = "1"
    creation = 0
    if os.name == "nt":
        creation = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    process = subprocess.Popen(
        command, cwd=str(ROOT), env=environment, stdin=subprocess.DEVNULL,
        stdout=log, stderr=subprocess.STDOUT, close_fds=True, creationflags=creation,
        start_new_session=False if os.name == "nt" else True,
    )
    log.close()
    state = {
        "schemaVersion": "iam-p01-isolated-runtime-process-v1",
        "pid": process.pid, "port": port, "running": True,
        "taskId": attestation["taskId"], "database": attestation["database"],
        "marker": attestation["marker"], "revision": attestation["revision"],
        "attestationSha256": hashlib.sha256(attestation_path.read_bytes()).hexdigest(),
        "consoleDirectory": str(console_directory) if console_directory else None,
        "startedAt": time.time(),
    }
    _write_state(run_dir, state)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pid_alive(process.pid):
            break
        if _http_ready(port) and _http_live(port):
            return state
        time.sleep(0.25)
    try:
        if _pid_alive(process.pid):
            stop_runtime(run_dir, attestation_path, attestation, timeout=5)
    except Exception:
        pass
    state["running"] = False
    _write_state(run_dir, state)
    _require(False, "runtime did not become ready within bound")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--action", required=True, choices=["start", "ready", "stop", "restart", "status"])
    parser.add_argument("--directory", required=True)
    parser.add_argument("--port", type=int)
    parser.add_argument("--operator")
    parser.add_argument("--initial-administrator")
    parser.add_argument("--console-directory")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()
    run_dir, attestation_path, attestation, credentials, _ = load_run(args.directory)
    if args.action == "start":
        state = start_runtime(
            run_dir, attestation_path, attestation, credentials, args.port,
            args.operator, args.initial_administrator, args.console_directory, args.timeout,
        )
        print(json.dumps(state, indent=2))
    elif args.action == "ready":
        state = _read_state(run_dir)
        _require(state is not None and state.get("running") is True, "runtime state")
        pid = _owned(state, attestation_path, run_dir, attestation)
        _require(_http_ready(args.port or state["port"]) and _http_live(args.port or state["port"]),
                 "runtime readiness failed")
        print(json.dumps({"status": "ready", "pid": pid, "port": state["port"],
                          "taskId": attestation["taskId"], "revision": attestation["revision"]}, indent=2))
    elif args.action == "stop":
        print(json.dumps(stop_runtime(run_dir, attestation_path, attestation, args.timeout), indent=2))
    elif args.action == "restart":
        before = stop_runtime(run_dir, attestation_path, attestation, args.timeout)
        state = start_runtime(
            run_dir, attestation_path, attestation, credentials, args.port or None,
            args.operator, args.initial_administrator, args.console_directory, args.timeout,
        )
        _require(state["pid"] != before.get("pid"), "restart did not create a new process")
        print(json.dumps({"status": "restarted", "previousPid": before.get("pid"), "pid": state["pid"],
                          "port": state["port"], "ready": _http_ready(state["port"])}, indent=2))
    else:
        print(json.dumps(_read_state(run_dir), indent=2))


if __name__ == "__main__":
    main()
