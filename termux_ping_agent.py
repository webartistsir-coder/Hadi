#!/usr/bin/env python3
"""Hadi public bridge: read-only STATUS and PING commands only. Never executes shell."""
import json
import platform
import subprocess
import time
from pathlib import Path

REPO = "webartistsir-coder/Hadi"
ISSUE = "1"
OWNER = "webartistsir-coder"
STATE = Path.home() / ".hadi_bridge_last_nonce"
INTERVAL = 5

def gh(args):
    p = subprocess.run(["gh", *args], check=True, capture_output=True, text=True, timeout=30)
    return p.stdout

def make_result(command, nonce):
    result = {
        "nonce": nonce,
        "command": command,
        "status": "OK",
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
    }
    if command == "STATUS":
        result["storage_shared_available"] = (Path.home() / "storage" / "shared").is_dir()
        result["motionstudio_backup_folder_available"] = (Path.home() / "storage" / "shared" / "MotionStudio_Backups").is_dir()
        result["aivideoeditor_folder_available"] = (Path.home() / "storage" / "shared" / "AIVideoEditor").is_dir()
    return result

def main():
    gh(["auth", "status"])
    print("Hadi bridge running. Allowed commands: PING, STATUS. No shell or file-content access.")
    last = STATE.read_text().strip() if STATE.exists() else ""
    while True:
        try:
            comments = json.loads(gh(["api", "--method", "GET", f"repos/{REPO}/issues/{ISSUE}/comments?per_page=100"]))
            for c in comments:
                body = (c.get("body") or "").strip()
                if c.get("user", {}).get("login") != OWNER:
                    continue
                if not body.startswith("HADI_CMD:"):
                    continue
                parts = body.split(":", 2)
                if len(parts) != 3:
                    continue
                _, command, nonce = parts
                command, nonce = command.strip(), nonce.strip()
                if command not in {"PING", "STATUS"} or not nonce or nonce == last or len(nonce) > 80:
                    continue
                result = make_result(command, nonce)
                reply = "HADI_RESULT:" + json.dumps(result, separators=(",", ":"))
                gh(["api", "--method", "POST", f"repos/{REPO}/issues/{ISSUE}/comments", "-f", "body=" + reply])
                STATE.write_text(nonce)
                last = nonce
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
