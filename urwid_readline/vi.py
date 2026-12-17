"""vi editing for ReadlineEdit: insert mode leaves keys to the edit,
normal mode turns letters into motions, operators and commands."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # only for annotations: readline_edit imports this
    from collections.abc import Callable

    from urwid_readline.readline_edit import ReadlineEdit

# The motion of an f, t, F or T that got its character: no key's name.
_FIND = "\0find"


class ViMode:
    """The vi state of one edit, which hands it the keys while in normal
    mode, and esc."""

    def __init__(self, edit: "ReadlineEdit", word_chars: str) -> None:
        self.edit = edit
        self.word_chars = frozenset(word_chars)
        # In normal mode count holds the digits typed so far and pending
        # an operator (d, c, y) or r waiting for the key that completes
        # it, with op_count the count typed before it.
        self.normal = False
        self.count = ""
        self.pending = ""
        self.op_count = 1
        # f t F T wait for their character in find, with the count;
        # last_find is the last one done, which ; and , repeat.
        self.find = ""
        self.find_count = 1
        self.last_find: tuple[str, str] | None = None

    def takes(self, key: str) -> bool:
        """Whether the key is vi's: every key in normal mode, esc in
        insert mode."""
        return self.normal or key == "esc"

    def enter_normal(self) -> None:
        self.normal = True
        self.count = ""
        self.pending = ""
        # As in vi, the cursor steps back onto the last character typed.
        if (
            self.edit.edit_pos > 0
            and self.edit.edit_text[self.edit.edit_pos - 1] != "\n"
        ):
            self.edit.set_edit_pos(self.edit.edit_pos - 1)

    def _insert(self) -> None:
        self.normal = False

    def _kind(self, char: str) -> int:
        """0 for a space, 1 for a word char, 2 for any other."""
        if char.isspace():
            return 0
        return 1 if char in self.word_chars else 2

    def _line_bounds(self, pos: int) -> tuple[int, int]:
        text = self.edit.edit_text
        start = text.rfind("\n", 0, pos) + 1
        end = text.find("\n", pos)
        return start, len(text) if end == -1 else end

    def _word_start(self, pos: int) -> int:
        """Where w goes: the start of the next word or run of other
        characters."""
        text = self.edit.edit_text
        if pos < len(text) and (kind := self._kind(text[pos])):
            while pos < len(text) and self._kind(text[pos]) == kind:
                pos += 1
        while pos < len(text) and text[pos].isspace():
            pos += 1
        return pos

    def _word_end(self, pos: int) -> int:
        """Where e goes: the last character of this or the next word."""
        text = self.edit.edit_text
        pos += 1
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            return max(len(text) - 1, 0)
        kind = self._kind(text[pos])
        while pos + 1 < len(text) and self._kind(text[pos + 1]) == kind:
            pos += 1
        return pos

    def _word_back(self, pos: int) -> int:
        """Where b goes: the start of this or the previous word."""
        text = self.edit.edit_text
        pos -= 1
        while pos > 0 and text[pos].isspace():
            pos -= 1
        if pos <= 0:
            return 0
        kind = self._kind(text[pos])
        while pos > 0 and self._kind(text[pos - 1]) == kind:
            pos -= 1
        return pos

    def _motion(self, key: str, count: int) -> tuple[int, bool] | None:
        """Where a motion takes the cursor, and whether an operator takes
        the character there too (e, $ is up to the line end); None for a
        key that is no motion."""
        pos = self.edit.edit_pos
        start, end = self._line_bounds(pos)
        back, ahead = max(start, pos - count), min(end, pos + count)
        on_line = {"h": back, "left": back, "l": ahead, "right": ahead}
        on_line |= {
            " ": ahead,
            "0": start,
            "^": self._first_nonblank(),
            "$": end,
        }
        if key in on_line:
            return on_line[key], False
        if key in (";", ",", _FIND) and self.last_find:
            kind, char = self.last_find
            if key == ",":
                kind = kind.swapcase()
            return self._find_target(kind, char, count, repeat=key != _FIND)
        steps = {
            "w": self._word_start,
            "e": self._word_end,
            "b": self._word_back,
        }
        if key not in steps:
            return None
        for _ in range(count):
            pos = steps[key](pos)
        return pos, key == "e"

    def _find_target(
        self, kind: str, char: str, count: int, *, repeat: bool = False
    ) -> tuple[int, bool] | None:
        """Where f, t (forward, taking the character too) and F, T (back)
        go: the count-th char on the line, or for t and T next to it; None
        when the line has too few. A repeated t or T skips the char it
        stopped next to, as vi's ; does."""
        pos = self.edit.edit_pos
        start, end = self._line_bounds(pos)
        text = self.edit.edit_text
        skip = 1 if repeat and kind in "tT" else 0
        if kind in "ft":
            found = pos + skip
            for _ in range(count):
                found = text.find(char, found + 1, end)
                if found == -1:
                    return None
            return (found if kind == "f" else found - 1), True
        found = pos - skip
        for _ in range(count):
            found = text.rfind(char, start, max(found, start))
            if found == -1:
                return None
        return (found if kind == "F" else found + 1), False

    def _first_nonblank(self) -> int:
        """Where ^ goes: the first character of the line past its indent."""
        pos, end = self._line_bounds(self.edit.edit_pos)
        while pos < end and self.edit.edit_text[pos] in " \t":
            pos += 1
        return pos

    def _delete(self, start: int, end: int, *, kill: bool = True) -> None:
        """Cuts start:end to the paste buffer (kill) or copies it there."""
        start, end = min(start, end), max(start, end)
        self.edit._kill_text(self.edit.edit_text[start:end], forward=True)
        if kill:
            self.edit.set_edit_text(
                self.edit.edit_text[:start] + self.edit.edit_text[end:]
            )
            self.edit.set_edit_pos(start)

    def _operate(self, op: str, key: str, count: int) -> None:
        pos = self.edit.edit_pos
        if key == op:  # dd, cc, yy: the whole line
            start, end = self._line_bounds(pos)
        else:
            # cw changes to the end of the word, as ce does.
            motion = "e" if op == "c" and key == "w" else key
            if (
                op == "c"
                and key == "w"
                and self._kind(self.edit.edit_text[pos : pos + 1] or " ") == 0
            ):
                motion = "l"  # on a space, cw changes just the space
            found = self._motion(motion, count)
            if found is None:
                return
            target, inclusive = found
            start, end = sorted((pos, target))
            if inclusive:
                end = min(end + 1, len(self.edit.edit_text))
        self._delete(start, end, kill=op != "y")
        if op == "y":
            self.edit.set_edit_pos(start)
        elif op == "c":
            self._insert()

    def keypress(self, key: str) -> str | None:
        """Takes a key in normal mode, or esc in insert mode: completes
        what waits for a character, gathers the count and runs the
        command."""
        if not self.normal:  # esc in insert mode
            self.enter_normal()
            return None
        if self.pending == "r":
            self.pending = ""
            pos = self.edit.edit_pos
            if len(key) == 1 and pos < len(self.edit.edit_text):
                with self.edit._capture_undo():
                    text = self.edit.edit_text
                    self.edit.set_edit_text(text[:pos] + key + text[pos + 1 :])
                    self.edit.set_edit_pos(pos)
            return None
        if kind := self.find:
            self.find = ""
            if len(key) != 1:  # esc and the like cancel, operator too
                self.pending = ""
                return None
            self.last_find = (kind, key)
            self.count = str(self.find_count)
            key = _FIND
        elif key.isdigit() and len(key) == 1 and (key != "0" or self.count):
            self.count += key
            return None
        count = int(self.count or 1)
        self.count = ""
        passed = self._command(key, count)
        if self.normal:
            # As in vi, normal mode keeps the cursor on a character: on
            # the last one of the line rather than past it.
            start, end = self._line_bounds(self.edit.edit_pos)
            if self.edit.edit_pos > max(start, end - 1):
                self.edit.set_edit_pos(max(start, end - 1))
        return passed

    def _command(self, key: str, count: int) -> str | None:  # noqa: PLR0911, PLR0912
        # One return per kind of command, as in keypress.
        if key in ("f", "t", "F", "T"):  # their char comes next
            self.find = key
            self.find_count = count
            if self.pending:
                self.find_count *= self.op_count
                self.op_count = 1
            return None

        if op := self.pending:
            self.pending = ""
            with self.edit._capture_undo():
                # 2d3w deletes six words, as d6w does.
                self._operate(op, key, self.op_count * count)
            self.edit._invalidate()
            return None

        found = self._motion(key, count)
        if found is not None:
            self.edit.set_edit_pos(found[0])
            return None
        if key in ("j", "k"):
            step = self.edit._down if key == "j" else self.edit._up
            for _ in range(count):
                step()
            return None
        if key in ("d", "c", "y", "r"):
            self.pending = key
            self.op_count = count
            return None
        if key == "u":
            for _ in range(count):
                self.edit.undo()
            return None
        if key == "esc":
            return None

        _, end = self._line_bounds(self.edit.edit_pos)
        edits: dict[str, Callable[[], None]] = {
            "x": lambda: self._operate("d", "l", count),
            "X": lambda: self._operate("d", "h", count),
            "D": lambda: self._operate("d", "$", 1),
            "C": lambda: self._operate("c", "$", 1),
            "s": lambda: self._operate("c", "l", count),
            "S": lambda: self._operate("c", "c", 1),
            "p": lambda: self._put(after=True, count=count),
            "P": lambda: self._put(after=False, count=count),
        }
        if key in edits:
            with self.edit._capture_undo():
                edits[key]()
            self.edit._invalidate()
            return None
        inserts = {
            "i": self.edit.edit_pos,
            "a": min(self.edit.edit_pos + 1, end),
            "I": self._first_nonblank(),
            "A": end,
        }
        if key in inserts:
            self.edit.set_edit_pos(inserts[key])
            self._insert()
            return None
        if len(key) == 1:
            return None  # an unbound letter does nothing, never types
        # Other keys (enter, arrows, ctrl ones) act as in insert mode.
        self.normal = False
        try:
            return self.edit.keypress(self.edit.size, key)
        finally:
            self.normal = True

    def _put(self, *, after: bool, count: int) -> None:
        if not self.edit._paste_buffer:
            return
        if after and self.edit.edit_pos < len(self.edit.edit_text):
            self.edit.set_edit_pos(self.edit.edit_pos + 1)
        text = self.edit._fit(self.edit._paste_buffer[-1] * count)
        if not text:
            return
        pos = self.edit.edit_pos
        self.edit.set_edit_text(
            self.edit.edit_text[:pos] + text + self.edit.edit_text[pos:]
        )
        self.edit.set_edit_pos(pos + len(text) - 1)
