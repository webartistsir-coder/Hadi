#!/usr/bin/env python3
"""Public-repository connectivity proof. Executes PING only; never runs shell."""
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

def main():
    if not gh(["auth", "status"]):
        raise SystemExit("GitHub CLI authentication required.")
    print("Hadi PING agent running. Only HADI_CMD:PING:<nonce> is accepted. Ctrl+C to stop.")
    last = STATE.read_text().strip() if STATE.exists() else ""
    while True:
        try:
            comments = json.loads(gh(["api", f"repos/{REPO}/issues/{ISSUE}/comments", "-f", "per_page=100"]))
            for c in comments:
                body = (c.get("body") or "").strip()
                if c.get("user", {}).get("login") != OWNER or not body.startswith("HADI_CMD:PING:"):
                    continue
                nonce = body.removeprefix("HADI_CMD:PING:").strip()
                if not nonce or nonce == last or len(nonce) > 80:
                    continue
                result = {
                    "nonce": nonce,
                    "status": "TERMUX_WORKER_EXECUTED_PING",
                    "python": platform.python_version(),
                    "system": platform.system(),
                    "machine": platform.machine(),
                }
                reply = "HADI_RESULT:" + json.dumps(result, separators=(",", ":"))
                gh(["api", f"repos/{REPO}/issues/{ISSUE}/comments", "-f", "body=" + reply])
                STATE.write_text(nonce)
                last = nonce
                print("PING acknowledged:", nonce)
            time.sleep(INTERVAL)
        except KeyboardInterrupt:
            print("\nStopped.")
            return
        except Exception as exc:
            print("Bridge poll error:", str(exc)[:300])
            time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
