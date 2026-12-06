import os
import subprocess
import sys
import threading
import time

from src.backend.PluginManager.ActionBase import ActionBase

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from usage_scanner import SCANNER, human, rate_limit, countdown

# (setting key, label, rate-limit window in rate_limits.json)
WINDOWS = [("5h", "5-hour limit", "five_hour"), ("7d", "Weekly limit", "seven_day")]
METRICS = [("total", "All tokens (incl. cache reads)"),
           ("fresh", "Fresh tokens (excl. cache reads)"),
           ("output", "Output tokens only")]
REFRESH_TICKS = 15  # on_tick fires ~1/s
HOST = ["flatpak-spawn", "--host", f"--directory={os.path.expanduser('~')}"]  # StreamController runs in a flatpak
DEFAULT_LAUNCH = "ptyxis --new-window -d {dir} -- bash -lc claude"

GREEN = [30, 110, 50, 255]
AMBER = [160, 110, 0, 255]
RED = [160, 35, 35, 255]
NONE = [0, 0, 0, 0]


def _window(s):
    keys = [w[0] for w in WINDOWS]
    w = s.get("window", "5h")
    return WINDOWS[keys.index(w)] if w in keys else WINDOWS[0]


class TokenMonitor(ActionBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_configuration = True
        self._ticks = 0
        self._busy = False

    def on_ready(self):
        self.set_center_label("…", font_size=18)
        self._kick(force=True)

    def on_tick(self):
        self._ticks += 1
        if self._ticks >= REFRESH_TICKS:
            self._ticks = 0
            self._kick()

    def on_key_down(self):
        # Claude not running -> open it in a terminal; running -> toggle 5h/weekly
        threading.Thread(target=self._press, daemon=True).start()

    def _claude_running(self):
        try:
            r = subprocess.run(HOST + ["pgrep", "-x", "claude"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            return r.returncode == 0
        except Exception:
            return True  # can't tell; fall back to toggling rather than spawning windows

    def _press(self):
        if not self._claude_running():
            if time.time() - getattr(self, "_launched_at", 0) < 15:
                return  # debounce: launch already in progress
            self._launched_at = time.time()
            s = self.get_settings()
            d = os.path.expanduser(s.get("launch_dir") or "~")
            cmd = (s.get("launch_cmd") or DEFAULT_LAUNCH).replace("{dir}", d)
            try:
                subprocess.Popen(HOST + ["bash", "-c", cmd],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
                self.set_bottom_label("starting", font_size=12)
            except Exception as e:
                self.set_bottom_label(type(e).__name__[:10], font_size=10)
            return
        s = self.get_settings()
        keys = [w[0] for w in WINDOWS]
        cur = _window(s)[0]
        s["window"] = keys[(keys.index(cur) + 1) % len(keys)]
        self.set_settings(s)
        self._kick(force=True)

    def _kick(self, force=False):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._update, args=(force,), daemon=True).start()

    def _update(self, force):
        try:
            s = self.get_settings()
            key, _, rl_key = _window(s)
            pct, reset = rate_limit(rl_key)

            # top: % of plan limit used
            if pct is None:
                self.set_top_label("--%", font_size=16)
                self.set_background_color(NONE)
            else:
                p = round(pct)
                self.set_top_label(f"{p}%", font_size=16)
                self.set_background_color(RED if p >= 80 else AMBER if p >= 50 else GREEN)

            # middle: window tag + tokens used in that window
            SCANNER.refresh(0 if force else 10)
            t = SCANNER.totals(key)
            self.set_center_label(f"{key} {human(t.get(s.get('metric', 'total'), 0))}", font_size=13)

            # bottom: time until the limit resets
            self.set_bottom_label(f"↻{countdown(reset)}" if reset else "↻ ?", font_size=14)
        except Exception as e:  # never kill the deck over a parse error
            self.set_center_label("err", font_size=18)
            self.set_bottom_label(type(e).__name__[:10], font_size=10)
        finally:
            self._busy = False

    def get_config_rows(self):
        s = self.get_settings()
        self.window_model = Gtk.StringList()
        for _, name, _ in WINDOWS:
            self.window_model.append(name)
        self.window_row = Adw.ComboRow(title="Limit", model=self.window_model)
        self.window_row.set_selected(WINDOWS.index(_window(s)))
        self.window_row.connect("notify::selected", self._on_window)

        self.metric_model = Gtk.StringList()
        for _, name in METRICS:
            self.metric_model.append(name)
        self.metric_row = Adw.ComboRow(title="Token count (middle)", model=self.metric_model)
        mkeys = [m for m, _ in METRICS]
        m = s.get("metric", "total")
        self.metric_row.set_selected(mkeys.index(m) if m in mkeys else 0)
        self.metric_row.connect("notify::selected", self._on_metric)
        self.dir_row = Adw.EntryRow(title="Launch in directory (when Claude isn't running)")
        self.dir_row.set_text(s.get("launch_dir", "~"))
        self.dir_row.connect("changed", self._on_entry, "launch_dir")

        self.cmd_row = Adw.EntryRow(title="Launch command ({dir} = directory above)")
        self.cmd_row.set_text(s.get("launch_cmd", DEFAULT_LAUNCH))
        self.cmd_row.connect("changed", self._on_entry, "launch_cmd")
        return [self.window_row, self.metric_row, self.dir_row, self.cmd_row]

    def _on_entry(self, row, key):
        s = self.get_settings()
        s[key] = row.get_text()
        self.set_settings(s)

    def _on_window(self, row, *_):
        s = self.get_settings()
        s["window"] = WINDOWS[row.get_selected()][0]
        self.set_settings(s)
        self._kick(force=True)

    def _on_metric(self, row, *_):
        s = self.get_settings()
        s["metric"] = METRICS[row.get_selected()][0]
        self.set_settings(s)
        self._kick(force=True)
