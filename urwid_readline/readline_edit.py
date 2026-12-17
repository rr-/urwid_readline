import contextlib
import re
import string
from collections.abc import Callable, Generator
from typing import Any, cast

import urwid

from urwid_readline.vi import ViMode

# Called with the text to complete and the index of the completion
# wanted, negative from the end; returns None past the last one.
Completer = Callable[[str, int], str | None]


# urwid 5's Edit keeps an undo history, with redo, and a kill buffer;
# ReadlineEdit uses them there and keeps its own on older urwid, where
# they behave the same.
_URWID_UNDO = hasattr(urwid.Edit, "editing") and hasattr(
    urwid.Edit, "undo_limit"
)
_URWID_KILLS = hasattr(urwid.Edit, "kill_buffer")


def _is_valid_key(char: str) -> bool:
    return urwid.is_wide_char(char, 0) or (len(char) == 1 and char >= " ")


class AutocompleteState:
    def __init__(
        self, prefix: str, infix: str, suffix: str, *, cycle_forward: bool
    ) -> None:
        self.prefix = prefix
        self.infix = infix
        self.suffix = suffix
        # None once cycled past either end, back to the typed text.
        self.num: int | None = 0 if cycle_forward else -1


class UndoState:
    def __init__(self, edit_pos: int, edit_text: str) -> None:
        self.edit_pos = edit_pos
        self.edit_text = edit_text


class UndoBuffer:
    """The undo history on an urwid without one: the states before and
    after each change, and how far undo has gone back."""

    def __init__(self) -> None:
        self.pos = 0
        self.buffer: list[tuple[UndoState, UndoState, str | None]] = []

    def push(
        self, old_state: UndoState, new_state: UndoState, kind: str | None
    ) -> None:
        """Adds a change, dropping what there was to redo. A typed
        character that follows a typed run joins it, as in urwid."""
        if old_state.edit_text == new_state.edit_text:
            return
        del self.buffer[self.pos :]
        if kind and self.buffer:
            last_old, last_new, last_kind = self.buffer[-1]
            if (
                last_kind == kind
                and last_new.edit_text == old_state.edit_text
                and last_new.edit_pos == old_state.edit_pos
            ):
                self.buffer[-1] = (last_old, new_state, kind)
                return
        self.buffer.append((old_state, new_state, kind))
        self.pos = len(self.buffer)

    def undo(self) -> UndoState | None:
        if not self.pos:
            return None
        self.pos -= 1
        return self.buffer[self.pos][0]

    def redo(self) -> UndoState | None:
        if self.pos == len(self.buffer):
            return None
        self.pos += 1
        return self.buffer[self.pos - 1][1]


class ReadlineEdit(urwid.Edit):
    ignore_focus = False

    def __init__(
        self,
        *args: Any,  # noqa: ANN401 - passed on to urwid.Edit
        word_chars: str = string.ascii_letters + string.digits + "_",
        max_char: int | None = None,
        **kwargs: Any,  # noqa: ANN401
    ) -> None:
        if max_char and "edit_text" in kwargs:
            kwargs["edit_text"] = kwargs["edit_text"][:max_char]
        # urwid's undo history and kill buffer are off unless asked for.
        if _URWID_UNDO:
            kwargs.setdefault("undo_limit", 1000)
        if _URWID_KILLS:
            kwargs.setdefault("kill_buffer", [])
        super().__init__(*args, **kwargs)
        self._word_chars = word_chars
        word_class = "".join(re.escape(ch) for ch in word_chars)
        self._word_regex1 = re.compile(f"([{word_class}]+)")
        self._word_regex2 = re.compile(f"([^{word_class}]+)")
        self._autocomplete_state: AutocompleteState | None = None
        self._autocomplete_func: Completer | None = None
        self._autocomplete_key: str | None = None
        self._autocomplete_key_reverse: str | None = None
        self._autocomplete_delims = " \t\n;"
        self._max_char = max_char
        self._own_kills: list[str] = []
        # The newest kill while kills follow one another, which the next
        # joins, and whether this key killed.
        self._kill_chain: tuple[int, str] | None = None
        self._killed = False
        # The undo history on an urwid without one, its open steps and
        # the kind of the step (typed for a typed character).
        self._undo_buffer = UndoBuffer()
        self._undo_depth = 0
        self._undo_step_kind: str | None = None
        # Off until enable_history; _history_pos is len(_history) while
        # editing the line not yet in it, which _history_draft keeps.
        self._history: list[str] | None = None
        self._history_pos = 0
        self._history_draft = ""
        # While ctrl r searches the history: what is typed, the entry
        # found, and the caption and undo state to go back to.
        self._search: str | None = None
        self._search_at = 0
        self._search_failed = False
        self._search_caption: Any = ""
        self._search_undo: UndoState | None = None
        self._vi: ViMode | None = None  # off until enable_vi_mode
        # The size of the last keypress; 30 columns until the first.
        self.size: tuple[int] = (30,)

        self.keymap: dict[str, Callable[[], object]] = {
            "ctrl f": self.forward_char,
            "ctrl b": self.backward_char,
            "ctrl a": self.beginning_of_line,
            "ctrl e": self.end_of_line,
            "home": self.beginning_of_line,
            "end": self.end_of_line,
            "meta f": self.forward_word,
            "meta b": self.backward_word,
            "shift right": self.forward_word,
            "shift left": self.backward_word,
            "ctrl d": self.delete_char,
            "ctrl h": self.backward_delete_char,
            "delete": self.delete_char,
            "backspace": self.backward_delete_char,
            "ctrl u": self.backward_kill_line,
            "ctrl k": self.forward_kill_line,
            "meta x": self.kill_whole_line,
            "meta d": self.kill_word,
            "ctrl w": self.backward_kill_word,
            "meta backspace": self.backward_kill_word,
            "ctrl t": self.transpose_chars,
            "ctrl l": self.clear_screen,
            "ctrl y": self.paste,
            "ctrl _": self.undo,
        }

        if self.multiline:
            self.keymap.update(
                {
                    "enter": self.insert_new_line,
                }
            )

    def keypress(self, size: tuple[int], key: str) -> str | None:
        """Takes a key as one undo step, and ends a run of kills unless
        it kills too."""
        self._killed = False
        with self._capture_undo():
            passed = self._keypress(size, key)
        if not self._killed:
            self._kill_chain = None
        return passed

    def _keypress(self, size: tuple[int], key: str) -> str | None:
        self.size = size
        if self._search_keypress(key):
            return None
        if self._vi and self._vi.takes(key):
            return self._vi.keypress(key)
        keys = (self._autocomplete_key, self._autocomplete_key_reverse)
        if self._autocomplete_func and key in keys:
            self._complete(cycle_forward=key == self._autocomplete_key)
            return None
        self._autocomplete_state = None

        # A move that cannot go any further leaves the key to the parent
        # widget, which may move the focus instead.
        moves: dict[str, Callable[[], bool]] = {
            "right": self.forward_char,
            "left": self.backward_char,
            "up": self._up,
            "ctrl p": self._up,
            "down": self._down,
            "ctrl n": self._down,
        }
        if key in moves:
            return None if moves[key]() else key

        command = self.keymap.get(key)
        if command is None:
            return self._urwid_keypress(size, key)
        command()
        self._invalidate()
        return None

    def _urwid_keypress(self, size: tuple[int], key: str) -> str | None:
        """Leaves a key no readline command takes to urwid's Edit, which
        types it (with overwrite, max_length and selection as urwid has
        them), sends submit and cancel, and inserts a tab or completes
        with allow_tab and text_completer where urwid has them."""
        if (
            self._max_char
            and _is_valid_key(key)
            and len(self.edit_text) >= self._max_char
        ):
            return None
        if _is_valid_key(key) and not _URWID_UNDO:
            self._undo_step_kind = "typed"  # urwid 5 joins typed runs itself
        return super().keypress(size, key)

    def clear_screen(self) -> None:
        self.set_edit_pos(0)
        self.set_edit_text("")

    def _make_undo_state(self) -> UndoState:
        return UndoState(self.edit_pos, self.edit_text)

    def _apply_undo_state(self, state: UndoState) -> None:
        self.set_edit_text(state.edit_text)
        self.set_edit_pos(state.edit_pos)

    @contextlib.contextmanager
    def _capture_undo(self) -> Generator[None]:
        """Makes the changes in its body one undo step: urwid's editing()
        where urwid keeps the history, else one step of ours. Steps nest;
        the outermost one counts."""
        if _URWID_UNDO:
            with self.editing():
                yield
            return
        if self._undo_depth:
            self._undo_depth += 1
            try:
                yield
            finally:
                self._undo_depth -= 1
            return
        old_state = self._make_undo_state()
        self._undo_depth, self._undo_step_kind = 1, None
        try:
            yield
        finally:
            self._undo_depth = 0
            self._undo_buffer.push(
                old_state, self._make_undo_state(), self._undo_step_kind
            )

    def undo(self) -> bool:
        """Takes back the last change; False when there is none."""
        if _URWID_UNDO:
            return super().undo()
        if (state := self._undo_buffer.undo()) is None:
            return False
        self._apply_undo_state(state)
        return True

    def redo(self) -> bool:
        """Makes the last change undo took back again; False when there
        is none."""
        if _URWID_UNDO:
            return super().redo()
        if (state := self._undo_buffer.redo()) is None:
            return False
        self._apply_undo_state(state)
        return True

    @property
    def _paste_buffer(self) -> list[str]:
        """The kills: urwid's kill_buffer where urwid has one, which other
        edits may share, else a list of this edit's own."""
        kills = self.kill_buffer if _URWID_KILLS else None
        return self._own_kills if kills is None else cast("list[str]", kills)

    def _kill_text(self, text: str, *, forward: bool) -> None:
        """Puts killed text into the kills, joined to the newest kill
        while kills follow one another, as in readline: after it when
        killed forward, before it when killed backward."""
        if not text:
            return
        kills = self._paste_buffer
        chain = self._kill_chain
        if (
            chain
            and kills
            and len(kills) == chain[0]
            and kills[-1] is chain[1]
        ):
            kills[-1] = entry = (
                kills[-1] + text if forward else text + kills[-1]
            )
        else:
            kills.append(entry := text)
        self._kill_chain = (len(kills), entry)
        self._killed = True

    def paste(self) -> None:
        # do not paste if empty buffer
        if not len(self._paste_buffer):
            return

        text = self._fit(self._paste_buffer[-1])

        self.set_edit_text(
            self.edit_text[: self.edit_pos]
            + text
            + self.edit_text[self.edit_pos :]
        )
        self.set_edit_pos(self.edit_pos + len(text))

    def _fit(self, text: str) -> str:
        """As much of text as the edit has room for: max_char, and
        urwid's max_length where urwid has it, limit its length."""
        limits = [self._max_char, getattr(self, "max_length", None)]
        if not (limits := [n for n in limits if n]):
            return text
        return text[: max(min(limits) - len(self.edit_text), 0)]

    def previous_line(self) -> bool:
        if (coords := self.get_cursor_coords(self.size)) is None:
            return False
        x, y = coords
        return self.move_cursor_to_coords(self.size, x, y - 1)

    def next_line(self) -> bool:
        if (coords := self.get_cursor_coords(self.size)) is None:
            return False
        x, y = coords
        return self.move_cursor_to_coords(self.size, x, y + 1)

    def backward_char(self) -> bool:
        if self._edit_pos > 0:
            self.set_edit_pos(self._edit_pos - 1)
            return True
        return False

    def forward_char(self) -> bool:
        if self._edit_pos < len(self._edit_text):
            self.set_edit_pos(self._edit_pos + 1)
            return True
        return False

    def backward_word(self) -> None:
        for match in self._word_regex1.finditer(
            self._edit_text[0 : self._edit_pos][::-1]
        ):
            self.set_edit_pos(self._edit_pos - match.end(1))
            return
        self.set_edit_pos(0)

    def forward_word(self) -> None:
        for match in self._word_regex2.finditer(
            self._edit_text[self._edit_pos :]
        ):
            self.set_edit_pos(self._edit_pos + match.end(1))
            return
        self.set_edit_pos(len(self._edit_text))

    def delete_char(self) -> None:
        if self._edit_pos < len(self._edit_text):
            self.set_edit_text(
                self._edit_text[0 : self._edit_pos]
                + self._edit_text[self._edit_pos + 1 :]
            )

    def backward_delete_char(self) -> None:
        if self._edit_pos > 0:
            self.set_edit_pos(self._edit_pos - 1)
            self.set_edit_text(
                self._edit_text[0 : self._edit_pos]
                + self._edit_text[self._edit_pos + 1 :]
            )

    def backward_kill_line(self) -> None:
        for pos in reversed(range(self.edit_pos)):
            if self.edit_text[pos] == "\n":
                self._kill_text(
                    self.edit_text[pos + 1 : self.edit_pos], forward=False
                )
                self.set_edit_text(
                    self._edit_text[: pos + 1]
                    + self._edit_text[self.edit_pos :]
                )
                self.edit_pos = pos + 1
                return
        self._kill_text(self.edit_text[: self.edit_pos], forward=False)
        self.set_edit_text(self._edit_text[self.edit_pos :])
        self.edit_pos = 0

    def forward_kill_line(self) -> None:
        for pos in range(self.edit_pos, len(self.edit_text)):
            if self.edit_text[pos] == "\n":
                self._kill_text(
                    self.edit_text[self.edit_pos : pos], forward=True
                )
                self.set_edit_text(
                    self._edit_text[: self.edit_pos] + self._edit_text[pos:]
                )
                return
        self._kill_text(self.edit_text[self.edit_pos :], forward=True)
        self.set_edit_text(self._edit_text[: self.edit_pos])

    def kill_whole_line(self) -> None:
        # The two halves join into one kill, pasted back as a whole.
        self._kill_chain = None
        self.backward_kill_line()
        self.forward_kill_line()

    def backward_kill_word(self) -> None:
        pos = self._edit_pos
        self.backward_word()
        self._kill_text(self._edit_text[self.edit_pos : pos], forward=False)
        self.set_edit_text(
            self._edit_text[: self._edit_pos] + self._edit_text[pos:]
        )

    def kill_word(self) -> None:
        pos = self._edit_pos
        self.forward_word()
        self._kill_text(self.edit_text[pos : self.edit_pos], forward=True)
        self.set_edit_text(
            self._edit_text[0:pos] + self._edit_text[self._edit_pos :]
        )
        self.set_edit_pos(pos)

    def beginning_of_line(self) -> None:
        if (coords := self.get_cursor_coords(self.size)) is None:
            return
        x, y = coords
        if x == 0 and y > 0:
            y -= 1
        self.move_cursor_to_coords(self.size, 0, y)

    def end_of_line(self) -> None:
        text_length = len(self.edit_text)
        # Move one character forward if at the end of a line.
        if (
            self.edit_pos < text_length
            and self.edit_text[self.edit_pos] == "\n"
        ):
            self.forward_char()
        # Set the position of cursor at the next '\n'.
        for pos in range(self.edit_pos, text_length + 1):
            if pos == text_length or self.edit_text[pos] == "\n":
                self.set_edit_pos(pos)
                return

    def transpose_chars(self) -> None:
        if (coords := self.get_cursor_coords(self.size)) is None:
            return
        x, y = coords
        self.move_cursor_to_coords(self.size, max(2, x + 1), y)
        if (coords := self.get_cursor_coords(self.size)) is None:
            return
        x, y = coords
        if x == 1:
            # Don't transpose in case of single character
            return
        self.set_edit_text(
            self._edit_text[0 : self._edit_pos - 2]
            + self._edit_text[self._edit_pos - 1]
            + self._edit_text[self._edit_pos - 2]
            + self._edit_text[self._edit_pos :]
        )

    def insert_new_line(self) -> None:
        if self.multiline:
            self.insert_text("\n")

    def enable_autocomplete(
        self,
        func: Completer,
        key: str = "tab",
        key_reverse: str = "shift tab",
    ) -> None:
        self._autocomplete_func = func
        self._autocomplete_key = key
        self._autocomplete_key_reverse = key_reverse
        self._autocomplete_state = None

    def _up(self) -> bool:
        return self.previous_line() or self.previous_history()

    def _down(self) -> bool:
        return self.next_line() or self.next_history()

    def enable_history(self, history: list[str] | None = None) -> None:
        """Lets up and down, on the first and the last line, step through
        history: the list given, which the widget then shares, or a new
        one. add_history adds the lines entered."""
        self._history = history if history is not None else []
        self._history_pos = len(self._history)
        self._history_draft = ""

    def add_history(self, text: str) -> None:
        """Adds an entered line to the history, turning it on if it is
        off, and starts the next line past its end. An empty line and a
        repeat of the last one are not added."""
        if self._history is None:
            self._history = []
        history = self._history
        if text and (not history or history[-1] != text):
            history.append(text)
        self._history_pos = len(history)
        self._history_draft = ""

    def previous_history(self) -> bool:
        """Recalls the history entry before the one shown; False at the
        oldest, or with history off."""
        if not self._history or self._history_pos == 0:
            return False
        if self._history_pos >= len(self._history):
            self._history_draft = self.edit_text
            self._history_pos = len(self._history)
        self._history_pos -= 1
        self._recall(self._history[self._history_pos])
        return True

    def next_history(self) -> bool:
        """Recalls the history entry after the one shown, and past the
        newest the line being typed before; False there, or with history
        off."""
        if self._history is None or self._history_pos >= len(self._history):
            return False
        self._history_pos += 1
        if self._history_pos == len(self._history):
            self._recall(self._history_draft)
        else:
            self._recall(self._history[self._history_pos])
        return True

    @property
    def searching(self) -> bool:
        """Whether ctrl r is searching the history."""
        return self._search is not None

    def _start_search(self) -> None:
        history = self._history or []
        self._search = ""
        self._search_failed = False
        self._search_caption = self.caption
        self._search_undo = self._make_undo_state()
        if self._history_pos >= len(history):
            self._history_draft = self.edit_text
        self._search_at = min(self._history_pos, len(history))
        self._show_search()

    def _search_keypress(self, key: str) -> bool:
        """Takes ctrl r, and every key while searching; False for a key
        that is no search key, which ends a search and does its own
        command."""
        if self._search is None:
            if key != "ctrl r" or not self._history:
                return False
            self._start_search()
            return True
        newest = len(self._history or ()) - 1
        typed = self._search or ""
        if key == "ctrl r":
            self._find_search(self._search_at - 1)
        elif key == "ctrl g":
            self._end_search(accept=False)
        elif key in ("backspace", "ctrl h"):
            self._search = typed[:-1]
            self._find_search(newest)
        elif len(key) == 1:
            self._search = typed + key
            self._find_search(min(self._search_at, newest))
        else:
            self._end_search(accept=True)
            return False
        return True

    def _find_search(self, start: int) -> None:
        """Shows the newest entry from start back that holds the text
        searched for, or marks the search failed and keeps the line."""
        history = self._history or []
        for at in range(start, -1, -1):
            found = history[at].rfind(self._search or "")
            if found != -1:
                self._search_at = at
                self._search_failed = False
                self.set_edit_text(history[at])
                self.set_edit_pos(found)
                break
        else:
            self._search_failed = True
        self._show_search()

    def _show_search(self) -> None:
        failed = "failed " if self._search_failed else ""
        self.set_caption(f"({failed}reverse-i-search)`{self._search}': ")

    def _end_search(self, *, accept: bool) -> None:
        """Keeps the entry found (accept) or goes back to the line the
        search started on. Each key of the search was an undo step."""
        old = self._search_undo
        self._search = None
        self._search_undo = None
        self.set_caption(self._search_caption)
        if old is None:
            return
        if accept:
            if self._history and self._search_at < len(self._history):
                self._history_pos = self._search_at
        else:
            self._apply_undo_state(old)

    def _recall(self, text: str) -> None:
        with self._capture_undo():
            self.set_edit_text(text)
            self.set_edit_pos(len(text))

    def set_completer_delims(self, delimiters: str) -> None:
        self._autocomplete_delims = delimiters

    def _complete(self, *, cycle_forward: bool) -> None:
        func = self._autocomplete_func
        if func is None:
            return
        state = self._autocomplete_state
        if state is not None and state.num is not None:
            # Past either end of the completions, back to the typed text.
            if (state.num == 0 and not cycle_forward) or (
                state.num == -1 and cycle_forward
            ):
                state.num = None
            else:
                state.num += 1 if cycle_forward else -1
        else:
            text_before_caret = self.edit_text[0 : self.edit_pos]
            text_after_caret = self.edit_text[self.edit_pos :]

            if self._autocomplete_delims:
                group = re.escape(self._autocomplete_delims)
                match = re.match(
                    "^(?P<prefix>.*[" + group + "])(?P<infix>.*?)$",
                    text_before_caret,
                    flags=re.M | re.DOTALL,
                )
                if match:
                    prefix = match.group("prefix")
                    infix = match.group("infix")
                else:
                    prefix = ""
                    infix = text_before_caret
            else:
                match = re.match(
                    "^(?P<infix>.*?)$",
                    text_before_caret,
                    flags=re.M | re.DOTALL,
                )
                prefix = ""
                infix = match.group("infix") if match else text_before_caret

            suffix = text_after_caret

            state = AutocompleteState(
                prefix, infix, suffix, cycle_forward=cycle_forward
            )
            self._autocomplete_state = state

        completion = (
            None if state.num is None else func(state.infix, state.num)
        )
        if not completion:
            completion = state.infix
            self._autocomplete_state = None

        self.edit_text = state.prefix + completion + state.suffix
        self.edit_pos = len(state.prefix) + len(completion)

    # vi mode

    @property
    def vi_normal(self) -> bool:
        """Whether vi mode is on and in normal (command) mode."""
        return self._vi is not None and self._vi.normal

    def enable_vi_mode(self) -> None:
        """Turns on vi editing: the keys edit as without it (insert mode)
        until esc switches to normal mode, where letters are commands."""
        self._vi = ViMode(self, self._word_chars)
