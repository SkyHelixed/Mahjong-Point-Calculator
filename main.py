"""Responsive touch GUI (Kivy) with tile images - desktop, Android, iOS. Entry point: main.py

Layout adapts to the window: landscape/wide = input panel left, results right;
portrait/narrow = input on top, results below. The tile palette is sized to the space
actually left over, so nothing overflows in windowed or fullscreen mode.
"""
import os
import traceback

from kivy.app import App
from kivy.base import ExceptionHandler, ExceptionManager
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.widget import Widget

from mahjong_core import NAMES, RULESETS, Set, tiles_of

TILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tiles")
RATIO = 4 / 3  # tile height / width
WINDS = ["E", "S", "W", "N"]
MELD_MODES = {"Chow": ("C", False), "Pung": ("P", False),
              "Kong": ("K", False), "Concealed Kong": ("K", True)}
FS = sp(12)  # control font size
clamp = lambda v, lo, hi: max(lo, min(hi, v))


def img(t):
    return os.path.join(TILE_DIR, f"{NAMES[t]}.png")


def tile_button(t, on_tap, **kw):
    b = Button(background_normal=img(t), background_down=img(t), border=(0, 0, 0, 0), **kw)
    b.bind(on_press=lambda w: setattr(w, "background_color", (.6, .6, .6, 1)),
           on_release=lambda w: (setattr(w, "background_color", (1, 1, 1, 1)), on_tap()))
    return b


def strip(groups, w, gap=None, taps=None):
    """Horizontally scrolling row of tile groups; taps[g][i] is an optional tap callback."""
    gap = gap or w * .4
    box = BoxLayout(size_hint=(None, None), height=w * RATIO, spacing=dp(1))
    box.bind(minimum_width=box.setter("width"))
    for gi, group in enumerate(groups):
        if gi:
            box.add_widget(Widget(size_hint=(None, None), size=(gap, 1)))
        for ti, t in enumerate(group):
            kw = dict(size_hint=(None, None), size=(w, w * RATIO))
            box.add_widget(tile_button(t, taps[gi][ti], **kw) if taps else Image(source=img(t), **kw))
    sv = ScrollView(size_hint_y=None, height=w * RATIO + dp(4), do_scroll_y=False)
    sv.add_widget(box)
    return sv


def note(text, fs=sp(14)):
    lab = Label(text=text, markup=True, size_hint_y=None, halign="left", valign="top", font_size=fs)
    lab.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
             texture_size=lambda w, s: setattr(w, "height", s[1]))
    return lab


def row(*widgets, h=dp(40)):
    box = BoxLayout(size_hint_y=None, height=h, spacing=dp(3))
    for w in widgets:
        box.add_widget(w)
    return box


class KeepRunning(ExceptionHandler):
    """Last line of defence: an error inside any button callback is shown in the window, not fatal."""

    def handle_exception(self, inst):
        traceback.print_exception(type(inst), inst, inst.__traceback__)
        app = App.get_running_app()
        try:
            if app:
                app.shown = f"Unexpected error: {inst}"
                app.render()
        except Exception:
            pass
        return ExceptionManager.PASS


ExceptionManager.add_handler(KeepRunning())


class MahjongApp(App):
    title = "Mahjong Scorer"

    def build(self):
        self.tiles, self.melds, self.shown = [], [], None
        self.root_box = BoxLayout(padding=dp(4), spacing=dp(6))
        self.root_box.bind(size=self.relayout)

        # ---- input panel (flexible palette in the middle, fixed small rows around it)
        self.panel = BoxLayout(orientation="vertical", spacing=dp(3))
        self.rules = Spinner(text="MCR", values=list(RULESETS), font_size=FS)
        self.mode = Spinner(text="Tile", values=["Tile", *MELD_MODES], font_size=FS)
        self.prev = Spinner(text="Round: E", values=[f"Round: {w}" for w in WINDS], font_size=FS)
        self.seat = Spinner(text="Seat: E", values=[f"Seat: {w}" for w in WINDS], font_size=FS)
        self.panel.add_widget(row(self.rules, self.mode, self.prev, self.seat))

        self.info = note("", sp(11))
        self.panel.add_widget(self.info)
        self.hand_box = BoxLayout(size_hint_y=None)
        self.panel.add_widget(self.hand_box)

        self.pad_holder = AnchorLayout(anchor_x="center", anchor_y="center")  # takes leftover space
        self.pad = GridLayout(cols=9, size_hint=(None, None), spacing=dp(2),
                              row_force_default=True, col_force_default=True)
        for i in range(len(NAMES)):
            self.pad.add_widget(tile_button(i, lambda i=i: self.tap(i)))
        self.pad_holder.add_widget(self.pad)
        self.pad_holder.bind(size=self.fit_pad)
        self.panel.add_widget(self.pad_holder)

        self.self_draw = ToggleButton(text="Self-drawn", font_size=FS)
        self.last = ToggleButton(text="Last tile", font_size=FS)
        self.kong_win = ToggleButton(text="Kong win", font_size=FS)
        self.final = ToggleButton(text="4th tile", font_size=FS)
        self.flowers = Spinner(text="Flowers: 0", values=[f"Flowers: {i}" for i in range(9)], font_size=FS)
        self.panel.add_widget(row(self.self_draw, self.last, self.kong_win, self.final, self.flowers))

        clear, calc = Button(text="Clear", font_size=FS), Button(text="Calculate", font_size=sp(14))
        clear.bind(on_release=lambda *_: self.clear())
        calc.bind(on_release=lambda *_: self.calculate())
        self.panel.add_widget(row(clear, calc, h=dp(46)))
        self.panel.bind(width=lambda *_: self.refresh())

        # ---- results panel
        self.results = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        self.results.bind(minimum_height=self.results.setter("height"))
        self.scroll = ScrollView()
        self.scroll.add_widget(self.results)
        self.scroll.bind(width=lambda *_: self.render())

        self.root_box.add_widget(self.panel)
        self.root_box.add_widget(self.scroll)
        self.refresh()
        return self.root_box

    # -- responsive layout ---------------------------------------------
    def relayout(self, box, size):
        wide = size[0] > size[1] * 1.1
        box.orientation = "horizontal" if wide else "vertical"
        self.panel.size_hint = (.5, 1) if wide else (1, .66)
        self.scroll.size_hint = (.5, 1) if wide else (1, .34)

    def fit_pad(self, *_):
        gap = dp(2)
        w, h = self.pad_holder.size
        cell = clamp(min((w - 8 * gap) / 9, (h - 3 * gap) / (4 * RATIO)), dp(8), dp(70))
        self.pad.col_default_width = cell
        self.pad.row_default_height = cell * RATIO
        self.pad.size = (9 * cell + 8 * gap, 4 * cell * RATIO + 3 * gap)

    # -- input ---------------------------------------------------------
    def tap(self, i):
        mode = self.mode.text
        if mode == "Tile":
            self.tiles.append(i)
        elif len(self.melds) < 4 and not (mode == "Chow" and (i >= 27 or i % 9 > 6)):
            kind, conc = MELD_MODES[mode]
            self.melds.append(Set(kind, i, conc))
        self.refresh()

    def drop_tile(self, i):
        if i < len(self.tiles):
            del self.tiles[i]
        self.refresh()

    def drop_meld(self, i):
        if i < len(self.melds):
            del self.melds[i]
        self.refresh()

    def clear(self):
        self.tiles, self.melds, self.shown = [], [], None
        self.render()
        self.refresh()

    def refresh(self):
        need = 14 - 3 * len(self.melds)
        self.info.text = f"Hand {len(self.tiles)}/{need} - tap a tile to remove; last tile = winning tile"
        groups, taps = [], []
        for mi, m in enumerate(self.melds):
            ts = tiles_of(m)
            groups.append(ts)
            taps.append([lambda mi=mi: self.drop_meld(mi)] * len(ts))
        body = self.tiles[:-1]
        if body:
            groups.append(body)
            taps.append([lambda i=i: self.drop_tile(i) for i in range(len(body))])
        if self.tiles:
            groups.append(self.tiles[-1:])
            taps.append([lambda: self.drop_tile(len(self.tiles) - 1)])
        w = clamp((self.panel.width - dp(8)) / 17, dp(16), dp(38))  # fits ~16 tiles across
        self.hand_box.height = w * RATIO + dp(4)
        self.hand_box.clear_widgets()
        self.hand_box.add_widget(strip(groups, w, taps=taps))

    # -- scoring / display ---------------------------------------------
    def calculate(self):
        try:
            self.shown = RULESETS[self.rules.text](
                self.tiles, self.melds, self.tiles[-1] if self.tiles else None,
                self_draw=self.self_draw.state == "down",
                prev=27 + WINDS.index(self.prev.text[-1]),
                seat=27 + WINDS.index(self.seat.text[-1]),
                last=self.last.state == "down", kong_win=self.kong_win.state == "down",
                final=self.final.state == "down", flowers=int(self.flowers.text.split(": ")[1]))
        except ValueError as e:  # incomplete / invalid hand: explain it in the window
            self.shown = str(e)
        except Exception as e:  # anything unexpected must never close the app
            traceback.print_exc()
            self.shown = f"Could not score this hand ({type(e).__name__}: {e}). Please check the tiles."
        self.render()

    def render(self):
        """Draw self.shown (list of results, an error string, or None); re-run on resize."""
        box, res = self.results, self.shown
        box.clear_widgets()
        if res is None:
            return
        if isinstance(res, str):
            box.add_widget(note(f"[color=ff5555]{res}[/color]"))
            return
        if not res:
            box.add_widget(note("[color=ffaa44]Not a winning hand.[/color] These tiles don't form four sets "
                                "and a pair (or a special hand such as seven pairs). Check the tiles, "
                                "especially the last one - it is treated as the winning tile."))
            return
        w = clamp((self.scroll.width - dp(8)) / 17, dp(14), dp(30))
        for r in res:
            tag = "[color=66ff66]valid (>= 8)[/color]" if r["valid"] else "[color=ffaa44]below 8[/color]"
            wait = f"   wait: {r['wait']}" if r["wait"] else ""
            box.add_widget(note(f"[b]{r['total']} pts[/b]  {tag}{wait}"))
            box.add_widget(strip(r["groups"], w))
            box.add_widget(note("\n".join(
                f"   {n}{' x' + str(k) if k > 1 else ''}: {p * k}" for n, p, k in r["fans"]), sp(13)))
            box.add_widget(Widget(size_hint_y=None, height=dp(10)))


if __name__ == "__main__":
    MahjongApp().run()
