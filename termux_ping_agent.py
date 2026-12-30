#!/usr/bin/env python3
"""Hadi public bridge: fixed read-only diagnostics. Never executes shell or reads file contents."""
import json
import platform
import subprocess
import tarfile
import time
from pathlib import Path

REPO = "webartistsir-coder/Hadi"
ISSUE = "1"
OWNER = "webartistsir-coder"
STATE = Path.home() / ".hadi_bridge_last_comment_id"
INTERVAL = 5
HOME = Path.home()
ROOTS = {
    "AIVideoEditor": HOME / "storage" / "shared" / "AIVideoEditor",
    "MotionStudio_Backups": HOME / "storage" / "shared" / "MotionStudio_Backups",
}
ARCHIVE = ROOTS["MotionStudio_Backups"] / "MotionStudio_hadibahrami_v3_20261230.tar.gz"

def gh(args):
    p = subprocess.run(["gh", *args], check=True, capture_output=True, text=True, timeout=30)
    return p.stdout

def make_result(command, nonce):
    result = {
        "nonce": nonce, "command": command, "status": "OK",
        "python": platform.python_version(), "system": platform.system(),
        "machine": platform.machine(),
    }
    if command in {"STATUS", "LIST", "ARCHIVE_LIST"}:
        result["storage_shared_available"] = (HOME / "storage" / "shared").is_dir()
        result["project_folders"] = {name: path.is_dir() for name, path in ROOTS.items()}
    if command == "LIST":
        result["directories"] = {}
        for name, path in ROOTS.items():
            if not path.is_dir():
                result["directories"][name] = {"exists": False}
                continue
            try:
                entries = sorted(p.name + ("/" if p.is_dir() else "") for p in path.iterdir())
                result["directories"][name] = {"exists": True, "entries": entries[:80], "truncated": len(entries) > 80}
            except OSError as exc:
                result["directories"][name] = {"exists": True, "error": type(exc).__name__}
    if command == "ARCHIVE_LIST":
        if not ARCHIVE.is_file():
            result["archive"] = {"exists": False}
        else:
            try:
                stat = ARCHIVE.stat()
                names = []
                with tarfile.open(ARCHIVE, "r:gz") as tf:
                    for member in tf:
                        names.append(member.name)
                        if len(names) >= 251:
                            break
                result["archive"] = {
                    "exists": True, "name": ARCHIVE.name,
                    "size_bytes": stat.st_size, "entries": names[:250],
                    "truncated": len(names) > 250,
                }
            except Exception as exc:
                result["archive"] = {
                    "exists": True, "error": type(exc).__name__,
                    "detail": str(exc)[:180],
                }
    return result

def main():
    gh(["auth", "status"])
    print("Hadi bridge running. Allowed commands: PING, STATUS, LIST, ARCHIVE_LIST. No shell or file-content access.")
    cursor = int(STATE.read_text().strip()) if STATE.exists() else None
    while True:
        try:
            comments = json.loads(gh(["api", "--method", "GET", f"repos/{REPO}/issues/{ISSUE}/comments?per_page=100"]))
            comments.sort(key=lambda c: int(c.get("id", 0)))
            if cursor is None:
                cursor = max((int(c.get("id", 0)) for c in comments), default=0)
                STATE.write_text(str(cursor))
                print("Bridge ready; waiting for new commands.")
            for c in comments:
                comment_id = int(c.get("id", 0))
                if comment_id <= cursor:
                    continue
                cursor = comment_id
                STATE.write_text(str(cursor))
                body = (c.get("body") or "").strip()
                if c.get("user", {}).get("login") != OWNER or not body.startswith("HADI_CMD:"):
                    continue
                parts = body.split(":", 2)
                if len(parts) != 3:
                    continue
                _, command, nonce = parts
                command, nonce = command.strip(), nonce.strip()
                if command not in {"PING", "STATUS", "LIST", "ARCHIVE_LIST"} or not nonce or len(nonce) > 80:
                    continue
                reply = "HADI_RESULT:" + json.dumps(make_result(command, nonce), separators=(",", ":"))
                gh(["api", "--method", "POST", f"repos/{REPO}/issues/{ISSUE}/comments", "-f", "body=" + reply])
                print(command + " acknowledged:", nonce)
            time.sleep(INTERVAL)
        except KeyboardInterrupt:
            print("\nStopped.")
            return
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or str(exc)).strip()
            print("Bridge API error:", detail[:500])
            time.sleep(INTERVAL)
        except Exception as exc:
            print("Bridge poll error:", str(exc)[:300])
            time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
