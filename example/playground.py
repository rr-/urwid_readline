"""Try ReadlineEdit and switch its features on and off while typing.

Run it with `uv run example/playground.py`. The function keys toggle the
features, the bar at the bottom shows the edit's state, and enter (on a
single line) submits the text to the history.
"""

import dataclasses

import urwid

from urwid_readline import ReadlineEdit

WORDS = ("start", "stop", "status", "next", "previous", "quit")
PEOPLE = ("Jane Doe", "John Roe", "Joanna Smith")
DELIMITERS = (
    ("default", " \t\n;"),
    ("no space", "\t\n;"),
    ("none", ""),
)
MAX_CHARS = (None, 20)
PALETTE = [
    ("on", "light green,bold", ""),
    ("off", "dark gray", ""),
    ("key", "yellow,bold", ""),
    ("bar", "black", "light gray"),
    ("normal", "white,bold", "dark red"),
    ("insert", "white,bold", "dark blue"),
    ("dim", "dark gray", ""),
]


def complete_word(text: str, state: int) -> str | None:
    """Completes the commands in WORDS, and names after an @."""
    head, at, typed = text.rpartition("@")
    if at:
        found = [f"{head}{at}{p}" for p in PEOPLE if p.startswith(typed)]
    else:
        found = [w for w in WORDS if w.startswith(text)]
    return found[state] if -len(found) <= state < len(found) else None


@dataclasses.dataclass
class Options:
    vi: bool = False
    history: bool = True
    autocomplete: bool = True
    delimiters: int = 0
    multiline: bool = False
    max_char: int = 0


class Playground:
    def __init__(self) -> None:
        self.options = Options()
        self.history: list[str] = ["status", "start @Jane Doe"]
        self.log = urwid.SimpleFocusListWalker([])
        self.last_key = ""
        self.toggles = urwid.Text("")
        self.bar = urwid.Text("")
        self.holder: urwid.WidgetPlaceholder = urwid.WidgetPlaceholder(
            urwid.Text("")
        )
        self.edit = self.build("", 0)
        body = urwid.Pile(
            [
                ("pack", self.toggles),
                ("pack", urwid.Divider("─")),
                ("pack", self.holder),
                ("pack", urwid.Divider("─")),
                urwid.ListBox(self.log),
                ("pack", urwid.AttrMap(self.bar, "bar")),
            ],
            focus_item=2,
        )
        self.loop = urwid.MainLoop(
            urwid.Padding(body, left=1, right=1),
            PALETTE,
            unhandled_input=self.unhandled,
            input_filter=self.remember,
        )
        self.refresh()

    def build(self, text: str, pos: int) -> ReadlineEdit:
        """A new edit with the options, holding text: multiline and
        max_char are fixed once an edit is made."""
        o = self.options
        max_char = MAX_CHARS[o.max_char]
        edit = ReadlineEdit(
            caption="> ",
            edit_text=text,
            multiline=o.multiline,
            max_char=max_char,
        )
        edit.set_edit_pos(min(pos, len(edit.edit_text)))
        if o.vi:
            edit.enable_vi_mode()
        if o.history:
            edit.enable_history(self.history)
        if o.autocomplete:
            edit.enable_autocomplete(complete_word)
        edit.set_completer_delims(DELIMITERS[o.delimiters][1])
        self.holder.original_widget = edit
        return edit

    def rebuild(self) -> None:
        self.edit = self.build(self.edit.edit_text, self.edit.edit_pos)

    def remember(
        self, keys: list[str | tuple[str, int, int, int]], raw: list[int]
    ) -> list[str | tuple[str, int, int, int]]:
        del raw
        if keys:
            self.last_key = str(keys[-1])
        self.loop.set_alarm_in(0, lambda *_: self.refresh())
        return keys

    def unhandled(self, key: str | tuple[str, int, int, int]) -> None:
        o = self.options
        flips = {
            "f2": "vi",
            "f3": "history",
            "f4": "autocomplete",
            "f6": "multiline",
        }
        if key in flips:
            setattr(o, flips[key], not getattr(o, flips[key]))
            self.rebuild()
        elif key == "f5":
            o.delimiters = (o.delimiters + 1) % len(DELIMITERS)
            self.rebuild()
        elif key == "f7":
            o.max_char = (o.max_char + 1) % len(MAX_CHARS)
            self.rebuild()
        elif key == "f8":
            self.log.clear()
        elif key in ("f10", "ctrl q"):
            raise urwid.ExitMainLoop
        elif key == "enter":
            self.submit()
        else:
            self.say(("dim", f"passed to the parent: {key!r}"))
        self.refresh()

    def submit(self) -> None:
        text = self.edit.edit_text
        self.edit.add_history(text)
        self.edit.set_edit_text("")
        self.say(["entered: ", ("key", repr(text))])

    def say(self, markup: object) -> None:
        self.log.append(urwid.Text(markup))  # ty: ignore[invalid-argument-type]
        self.log.set_focus(len(self.log) - 1)

    def refresh(self) -> None:
        o = self.options

        def flag(key: str, name: str, *, on: bool, value: str = "") -> list:
            shown = value or ("on" if on else "off")
            return [
                ("key", key),
                " ",
                name,
                " ",
                ("on" if on else "off", shown),
                "   ",
            ]

        self.toggles.set_text(
            [
                *flag("F2", "vi", on=o.vi),
                *flag("F3", "history", on=o.history),
                *flag("F4", "complete", on=o.autocomplete),
                *flag(
                    "F5", "delims", on=True, value=DELIMITERS[o.delimiters][0]
                ),
                "\n",
                *flag("F6", "multiline", on=o.multiline),
                *flag(
                    "F7",
                    "max",
                    on=bool(MAX_CHARS[o.max_char]),
                    value=str(MAX_CHARS[o.max_char]),
                ),
                ("key", "F8"),
                " clear log   ",
                ("key", "F10"),
                " quit",
            ]
        )
        edit = self.edit
        mode: list = []
        if o.vi:
            mode = [
                ("normal", " NORMAL ")
                if edit.vi_normal
                else ("insert", " INSERT "),
                " ",
            ]
        buffer = list(edit._paste_buffer[-3:])
        self.bar.set_text(
            [
                *mode,
                f"pos {edit.edit_pos}/{len(edit.edit_text)}  ",
                f"key {self.last_key!r}  ",
                f"kills {buffer!r}  ",
                f"history {self.history[-3:]!r}",
            ]
        )

    def run(self) -> None:
        self.say(
            (
                "dim",
                (
                    "Type away. Tab completes words, and names after @ "
                    "(try delimiters 'none'). Enter submits to the history."
                ),
            )
        )
        self.loop.run()


if __name__ == "__main__":
    Playground().run()
