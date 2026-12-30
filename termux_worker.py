#!/usr/bin/env python3
"""Hadi Termux Bridge worker: read-only, allowlisted prototype.

This prototype is NOT a production-secure remote shell. It only supports
ping, directory listing, bounded text reads, and git status. It refuses to
poll a public repository because issue bodies/comments would be public.
"""
from __future__ import annotations
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

REPO = os.environ.get("HADI_BRIDGE_REPO", "").strip()
ROOT = Path(os.environ.get("HADI_BRIDGE_ROOT", str(Path.home()))).expanduser().resolve()
LABEL = os.environ.get("HADI_BRIDGE_LABEL", "termux-task").strip()
POLL_SECONDS = max(10, int(os.environ.get("HADI_BRIDGE_POLL_SECONDS", "20")))
MAX_OUTPUT = 8000
MAX_READ = 12000
BLOCKED_NAMES = {".env", ".env.local", ".env.production", "config.json",
                 "credentials.json", "secrets.json", "id_rsa", "id_ed25519"}
BLOCKED_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}

def run_gh(args: list[str], timeout: int = 30) -> str:
    result = subprocess.run(["gh", *args], check=True, capture_output=True,
                            text=True, timeout=timeout)
    return result.stdout

def gh_api(endpoint: str, *args: str) -> str:
    return run_gh(["api", endpoint, *args])

def safe_path(relative: str) -> Path:
    candidate = (ROOT / relative).resolve()
    if candidate != ROOT and ROOT not in candidate.parents:
        raise ValueError("Path is outside the configured project root.")
    if candidate.name.lower() in BLOCKED_NAMES or candidate.suffix.lower() in BLOCKED_SUFFIXES:
        raise ValueError("Access to this file name/type is blocked.")
    if any(part.lower() in {".git", "__pycache__", "node_modules"} for part in candidate.parts):
        raise ValueError("Access to this directory is blocked.")
    return candidate

def handle(task: dict[str, Any]) -> str:
    op = task.get("op")
    if op == "ping":
        return json.dumps({"ok": True, "worker": "online"})
    if op == "list_dir":
        path = safe_path(str(task.get("path", ".")))
        if not path.is_dir():
            raise ValueError("Requested path is not a directory.")
        names = sorted(p.name + ("/" if p.is_dir() else "") for p in path.iterdir())
        return json.dumps({"entries": names[:200]}, ensure_ascii=False)
    if op == "read_text":
        path = safe_path(str(task.get("path", "")))
        if not path.is_file():
            raise ValueError("Requested file does not exist.")
        if path.stat().st_size > MAX_READ:
            raise ValueError(f"File exceeds the {MAX_READ}-byte read limit.")
        return path.read_text(encoding="utf-8")[:MAX_OUTPUT]
    if op == "git_status":
        path = safe_path(str(task.get("path", ".")))
        result = subprocess.run(["git", "-C", str(path), "status", "--short", "--branch"],
                                check=False, capture_output=True, text=True, timeout=15)
        if result.returncode:
            raise ValueError(result.stderr.strip()[:1000] or "Not a Git working tree.")
        return result.stdout[:MAX_OUTPUT]
    raise ValueError("Operation not allowlisted: ping, list_dir, read_text, git_status.")

def main() -> None:
    if not REPO or "/" not in REPO:
        raise SystemExit("Set HADI_BRIDGE_REPO to owner/name for a PRIVATE repository.")
    try:
        metadata = json.loads(run_gh(["repo", "view", REPO, "--json", "isPrivate"]))
    except Exception as exc:
        raise SystemExit(f"Cannot verify repository privacy; refusing to start: {exc}")
    if metadata.get("isPrivate") is not True:
        raise SystemExit("SECURITY STOP: repository is public. Worker will not start.")
    print(f"Hadi Bridge read-only worker started. Repo={REPO}; label={LABEL}")
    while True:
        try:
            issues = json.loads(gh_api(f"repos/{REPO}/issues", "-f", "state=open",
                                      "-f", f"labels={LABEL}", "-f", "per_page=20"))
            for issue in issues:
                if "pull_request" in issue:
                    continue
                number = issue["number"]
                try:
                    task = json.loads(issue.get("body") or "{}")
                    if not isinstance(task, dict):
                        raise ValueError("Issue body must be a JSON object.")
                    response = "HADI_BRIDGE_RESULT\n" + handle(task)[:MAX_OUTPUT]
                except Exception as exc:
                    response = "HADI_BRIDGE_ERROR\n" + str(exc)[:1000]
                gh_api(f"repos/{REPO}/issues/{number}/comments", "-f", "body=" + response)
                gh_api(f"repos/{REPO}/issues/{number}", "-X", "PATCH", "-f", "state=closed")
                print(f"Processed issue #{number}.")
        except KeyboardInterrupt:
            print("\nWorker stopped.")
            return
        except Exception as exc:
            print(f"Bridge poll error: {exc}")
        time.sleep(POLL_SECONDS)

if __name__ == "__main__":
    main()
