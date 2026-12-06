"""One shared `nvidia-smi -lms` stream on the host feeding all GPU keys."""
import collections
import subprocess
import threading
import time

QUERY = "utilization.gpu,temperature.gpu,memory.used,memory.total"
import os
CMD = ["flatpak-spawn", "--host", f"--directory={os.path.expanduser('~')}", "nvidia-smi", f"--query-gpu={QUERY}",
       "--format=csv,noheader,nounits", "-i", "0", "-lms", "1000"]


class GPUPoller:
    def __init__(self):
        self.latest = None                          # dict or None
        self.util_history = collections.deque(maxlen=120)
        self.updated = 0.0
        self._started = False
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            if self._started:
                return
            self._started = True
        threading.Thread(target=self._run, daemon=True, name="GPUPoller").start()

    def _run(self):
        try:
            from loguru import logger
            logger.info("ClaudeTokens GPU poller thread started")
        except ImportError:
            pass
        backoff = 2
        while True:
            try:
                p = subprocess.Popen(CMD, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, bufsize=1)
                for line in p.stdout:
                    parts = [x.strip() for x in line.split(",")]
                    if len(parts) != 4:
                        continue
                    try:
                        util, temp, used, total = (float(x) for x in parts)
                    except ValueError:
                        continue
                    self.latest = {"util": util, "temp": temp, "used": used, "total": total}
                    self.util_history.append(util)
                    self.updated = time.time()
                    backoff = 2
                rc = p.wait()
                err = p.stderr.read()[:300]
                try:
                    from loguru import logger
                    logger.warning(f"ClaudeTokens GPU poller exited rc={rc}: {err}")
                except ImportError:
                    pass
            except Exception as e:
                try:
                    from loguru import logger
                    logger.warning(f"ClaudeTokens GPU poller: {e!r}")
                except ImportError:
                    pass
            self.latest = None
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)

    def current(self, max_age=5):
        if self.latest and time.time() - self.updated <= max_age:
            return self.latest
        return None


POLLER = GPUPoller()
