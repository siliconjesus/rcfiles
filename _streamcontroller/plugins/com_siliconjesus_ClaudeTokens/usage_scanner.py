"""Incrementally scans Claude Code JSONL transcripts and sums token usage.

Pure stdlib so it can be tested outside StreamController:
    python3 usage_scanner.py
"""
import glob
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

PROJECTS_DIR = os.path.expanduser("~/.claude/projects")
RETAIN = timedelta(days=8)  # keep a bit more than the largest window


class UsageScanner:
    def __init__(self, projects_dir=PROJECTS_DIR):
        self.projects_dir = projects_dir
        self._lock = threading.Lock()
        self._offsets = {}   # path -> byte offset already read
        self._records = {}   # message id -> (ts, input, cache_create, cache_read, output)
        self._last_scan = 0.0

    def _scan(self):
        cutoff = datetime.now(timezone.utc) - RETAIN
        paths = glob.glob(os.path.join(self.projects_dir, "**", "*.jsonl"), recursive=True)
        for path in paths:
            try:
                size = os.path.getsize(path)
                if os.path.getmtime(path) < cutoff.timestamp():
                    continue
            except OSError:
                continue
            off = self._offsets.get(path, 0)
            if size < off:          # file truncated/rewritten
                off = 0
            if size == off:
                continue
            with open(path, "rb") as f:
                f.seek(off)
                data = f.read()
            # only consume complete lines; a partial last line is re-read next time
            end = data.rfind(b"\n")
            if end < 0:
                continue
            self._offsets[path] = off + end + 1
            for line in data[:end].splitlines():
                if b'"usage"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg = rec.get("message") or {}
                u = msg.get("usage")
                ts = rec.get("timestamp")
                if not isinstance(u, dict) or not ts:
                    continue
                try:
                    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if t < cutoff:
                    continue
                # the same API message is logged once per content block; dedupe on id
                key = msg.get("id") or rec.get("requestId") or rec.get("uuid")
                self._records[key] = (
                    t,
                    u.get("input_tokens", 0) or 0,
                    u.get("cache_creation_input_tokens", 0) or 0,
                    u.get("cache_read_input_tokens", 0) or 0,
                    u.get("output_tokens", 0) or 0,
                )
        # drop old records
        self._records = {k: v for k, v in self._records.items() if v[0] >= cutoff}
        self._last_scan = time.time()

    def refresh(self, max_age=20):
        with self._lock:
            if time.time() - self._last_scan >= max_age:
                self._scan()

    def totals(self, window):
        """window: 'today' | '5h' | '7d'. Returns dict of token sums."""
        now = datetime.now(timezone.utc)
        if window == "today":
            since = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        elif window == "5h":
            since = now - timedelta(hours=5)
        else:
            since = now - timedelta(days=7)
        out = {"input": 0, "cache_create": 0, "cache_read": 0, "output": 0, "messages": 0}
        with self._lock:
            for t, i, cc, cr, o in self._records.values():
                if t >= since:
                    out["input"] += i
                    out["cache_create"] += cc
                    out["cache_read"] += cr
                    out["output"] += o
                    out["messages"] += 1
        out["total"] = out["input"] + out["cache_create"] + out["cache_read"] + out["output"]
        out["fresh"] = out["input"] + out["cache_create"] + out["output"]  # excludes cache reads
        return out


def human(n):
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if n >= div:
            v = n / div
            return f"{v:.1f}{suf}" if v < 100 else f"{v:.0f}{suf}"
    return str(int(n))


RATE_FILE = os.path.expanduser("~/.claude/rate_limits.json")


def rate_limit(window):
    """Plan usage written by ~/.claude/statusline.sh.
    window: 'five_hour' | 'seven_day'. Returns (pct or None, resets_at epoch or None)."""
    try:
        with open(RATE_FILE) as f:
            d = json.load(f).get(window) or {}
    except (OSError, ValueError):
        return None, None
    pct, reset = d.get("used_percentage"), d.get("resets_at")
    try:
        reset = float(reset) if reset is not None else None
    except (TypeError, ValueError):
        try:
            reset = datetime.fromisoformat(str(reset).replace("Z", "+00:00")).timestamp()
        except ValueError:
            reset = None
    if reset is not None and reset <= time.time():
        pct = 0.0  # window has rolled over since Claude Code last reported
    return pct, reset


def countdown(reset):
    s = max(0, int(reset - time.time()))
    if s >= 86400:
        return f"{s // 86400}d{s % 86400 // 3600}h"
    if s >= 3600:
        return f"{s // 3600}h{s % 3600 // 60:02d}m"
    return f"{s // 60}m"


SCANNER = UsageScanner()

if __name__ == "__main__":
    SCANNER.refresh(0)
    for w in ("5h", "today", "7d"):
        t = SCANNER.totals(w)
        print(f"{w:>5}: total {human(t['total']):>7}  fresh {human(t['fresh']):>7}  "
              f"out {human(t['output']):>7}  msgs {t['messages']}")
    for w in ("five_hour", "seven_day"):
        pct, reset = rate_limit(w)
        print(f"{w}: {pct}% used, resets in {countdown(reset) if reset else '?'}")
