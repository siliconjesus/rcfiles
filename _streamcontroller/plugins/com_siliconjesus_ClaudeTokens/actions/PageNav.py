"""Page Up / Home / Page Down for a fixed navigation column.

Page order: Default (home) first, then the other user pages alphabetically.
Name pages "1 Homelab", "2 Audio", ... to control the order. Wraps around.
"""
import os

from PIL import Image, ImageDraw

from src.backend.PluginManager.ActionBase import ActionBase
import globals as gl

HOME_NAME = "Default"
SIZE = 144
FG = (230, 230, 230, 255)


def _icon(kind):
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, m = SIZE // 2, SIZE // 4
    if kind == "up":
        d.polygon([(c, m), (SIZE - m, c + 10), (m, c + 10)], fill=FG)
    elif kind == "down":
        d.polygon([(m, c - 10), (SIZE - m, c - 10), (c, SIZE - m)], fill=FG)
    else:  # house
        d.polygon([(c, m - 6), (SIZE - m + 8, c), (m - 8, c)], fill=FG)
        d.rectangle([m + 6, c, SIZE - m - 6, SIZE - m + 6], fill=FG)
        d.rectangle([c - 10, c + 18, c + 10, SIZE - m + 6], fill=(0, 0, 0, 0))
    return img


def ordered_pages():
    pages = gl.page_manager.get_pages(add_custom_pages=False)
    name = lambda p: os.path.splitext(os.path.basename(p))[0]
    home = [p for p in pages if name(p) == HOME_NAME]
    rest = sorted((p for p in pages if name(p) != HOME_NAME), key=lambda p: name(p).lower())
    return home + rest


class _PageNav(ActionBase):
    KIND = "home"

    def on_ready(self):
        self.set_media(image=_icon(self.KIND), size=0.75)
        if self.KIND == "home":
            self._show_position()

    def _show_position(self):
        pages = ordered_pages()
        cur = getattr(self.deck_controller.active_page, "json_path", None) or getattr(self.page, "json_path", None)
        if len(pages) > 1 and cur in pages:
            self.set_bottom_label(f"{pages.index(cur) + 1}/{len(pages)}", font_size=12)
        else:
            self.set_bottom_label(None)

    def on_key_down(self):
        pages = ordered_pages()
        if not pages:
            return
        cur = getattr(self.deck_controller.active_page, "json_path", None)
        i = pages.index(cur) if cur in pages else 0
        if self.KIND == "up":
            target = pages[(i - 1) % len(pages)]
        elif self.KIND == "down":
            target = pages[(i + 1) % len(pages)]
        else:
            target = pages[0]
        if target == cur:
            return
        page = gl.page_manager.get_page(target, deck_controller=self.deck_controller)
        self.deck_controller.load_page(page)


class PageUp(_PageNav):
    KIND = "up"


class PageHome(_PageNav):
    KIND = "home"


class PageDown(_PageNav):
    KIND = "down"
