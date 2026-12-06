"""GPU Graph, GPU Temp and VRAM keys for the NVIDIA card (via nvidia-smi on the host)."""
import os
import sys

from PIL import Image, ImageDraw
from loguru import logger as log

from src.backend.PluginManager.ActionBase import ActionBase

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from gpu_poller import POLLER

SIZE = 144
GRAPH_SECONDS = 30
LINE = (255, 255, 255, 255)
FILL = (255, 255, 255, 110)


def _graph(values):
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    vals = list(values)[-GRAPH_SECONDS:]
    if len(vals) < 2:
        return img
    vals = [0.0] * (GRAPH_SECONDS - len(vals)) + vals
    top, bottom = 34, SIZE - 30          # leave room for top/bottom labels
    step = SIZE / (GRAPH_SECONDS - 1)
    pts = [(i * step, bottom - (bottom - top) * min(max(v, 0), 100) / 100) for i, v in enumerate(vals)]
    d = ImageDraw.Draw(img)
    d.polygon(pts + [(SIZE, bottom), (0, bottom)], fill=FILL)
    d.line(pts, fill=LINE, width=4, joint="curve")
    return img


class _GPUBase(ActionBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_configuration = False

    def on_ready(self):
        log.info(f"ClaudeTokens GPU key ready: {type(self).__name__}")
        POLLER.start()
        self._safe_update()

    def on_tick(self):
        self._safe_update()

    def _safe_update(self):
        try:
            self.update()
        except Exception:
            log.exception(f"ClaudeTokens {type(self).__name__} update failed")


class GPUGraph(_GPUBase):
    def update(self):
        g = POLLER.current()
        self.set_top_label("GPU %", font_size=15)
        self.set_media(image=_graph(POLLER.util_history), size=1.0)
        self.set_bottom_label(f"{g['util']:.0f}%" if g else "N/A", font_size=14)


class GPUTemp(_GPUBase):
    def update(self):
        g = POLLER.current()
        self.set_top_label("GPU", font_size=15)
        self.set_center_label(f"{g['temp']:.0f} °C" if g else "N/A", font_size=18)


class VRAM(_GPUBase):
    def update(self):
        g = POLLER.current()
        self.set_top_label("VRAM", font_size=15)
        if not g or not g["total"]:
            self.set_center_label("N/A", font_size=18)
            self.set_bottom_label(None)
            return
        pct = 100 * g["used"] / g["total"]
        self.set_center_label(f"{pct:.0f}%", font_size=18)
        self.set_bottom_label(f"{g['used'] / 1024:.1f}/{g['total'] / 1024:.0f}G", font_size=13)
