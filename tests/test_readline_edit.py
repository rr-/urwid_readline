from collections.abc import Callable

import pytest
import urwid

from urwid_readline import ReadlineEdit, readline_edit
from urwid_readline.readline_edit import Completer

# The undo history and the kills are urwid's where urwid has them (5 and
# newer) and the edit's own elsewhere: every test runs on each path this
# urwid can take, the edit's own forced by turning urwid's off.
PATHS = ["urwid", "own"] if readline_edit._URWID_UNDO else ["own"]


@pytest.fixture(autouse=True, params=PATHS)
def history_path(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> str:
    if request.param == "own":
        monkeypatch.setattr(readline_edit, "_URWID_UNDO", False)
        monkeypatch.setattr(readline_edit, "_URWID_KILLS", False)
    return request.param


def test_each_path_keeps_history_and_kills_where_it_says(
    history_path: str,
) -> None:
    edit = ReadlineEdit(edit_text="one")
    edit.keypress(edit.size, "ctrl u")
    if history_path == "urwid":
        assert edit.undo_limit == 1000
        assert edit._paste_buffer is edit.kill_buffer
    else:
        assert edit._paste_buffer is edit._own_kills
        assert edit._undo_buffer.buffer
    assert edit._paste_buffer == ["one"]
    assert edit.undo()
    assert edit.edit_text == "one"


def needs_urwid(*features: str) -> pytest.MarkDecorator:
    """Skips a test on an urwid whose Edit lacks the features: newer
    attributes, or signals."""
    missing = [
        f
        for f in features
        if not hasattr(urwid.Edit(), f) and f not in urwid.Edit.signals
    ]
    return pytest.mark.skipif(
        bool(missing), reason=f"this urwid's Edit has no {missing}"
    )


CompleterFactory = Callable[[list[str]], Completer]


@pytest.mark.parametrize(("set_pos", "end_pos"), [(100, 3), (-1, 0)])
def test_edit_pos_clamp(set_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text="asd", edit_pos=0)
    assert edit.edit_pos == 0
    edit.edit_pos = set_pos
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [("ab", 2, 1), ("ab", 1, 0), ("ab", 0, 0)],
)
def test_backward_char(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.backward_char()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [("ab", 0, 1), ("ab", 1, 2), ("ab", 2, 2)],
)
def test_forward_char(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.forward_char()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("ab", 2, 0),
        ("ab", 1, 0),
        ("line 1\nline 2", 13, 7),
        ("line 1\nline 2", 8, 7),
        ("line 1\nline 2", 7, 0),
        ("line 1\nline 2", 6, 0),
        ("line 1\nline 2", 1, 0),
        ("line 1\nline 2", 0, 0),
    ],
)
def test_beginnining_of_line(
    start_text: str, start_pos: int, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.beginning_of_line()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("ab", 0, 2),
        ("ab", 1, 2),
        ("ab", 2, 2),
        ("line 1\nline 2", 0, 6),
        ("line 1\nline 2", 1, 6),
        ("line 1\nline 2", 5, 6),
        ("line 1\nline 2", 6, 13),
        ("line 1\nline 2", 7, 13),
        ("line 1\nline 2", 8, 13),
        ("line 1\nline 2", 13, 13),
    ],
)
def test_end_of_line(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.end_of_line()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("'x'", 3, 1),
        ("'x'", 2, 1),
        ("'x'", 1, 0),
        ("'x'", 0, 0),
        ("'x' x", 4, 1),
        ("'x' x", 3, 1),
        ("'x' x", 2, 1),
        ("'x' x", 1, 0),
        ("'x'' x", 5, 1),
        ("'x'' x", 4, 1),
        ("'x'' x", 3, 1),
        ("'x'' x", 2, 1),
        ("'x'' x", 1, 0),
        ("'x'' x'", 6, 5),
        ("'x'' x'", 5, 1),
        ("'x'' x'", 4, 1),
        ("'x'' x'", 3, 1),
        ("'x'' x'", 2, 1),
        ("'x'' x'", 1, 0),
        ("xx'xx x", 7, 6),
        ("xx'xx x", 6, 3),
        ("xx'xx x", 3, 0),
    ],
)
def test_backward_word(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.backward_word()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("'x'", 0, 1),
        ("'x'", 1, 3),
        ("'x'", 2, 3),
        ("'x'", 3, 3),
        ("'x' x", 1, 4),
        ("'x' x", 2, 4),
        ("'x' x", 3, 4),
        ("'x' x", 4, 5),
        ("'x'' x", 1, 5),
        ("'x'' x", 2, 5),
        ("'x'' x", 3, 5),
        ("'x'' x", 4, 5),
        ("'x'' x", 5, 6),
        ("'x'' x'", 1, 5),
        ("'x'' x'", 2, 5),
        ("'x'' x'", 3, 5),
        ("'x'' x'", 4, 5),
        ("'x'' x'", 5, 7),
        ("'x'' x'", 6, 7),
        ("xx'xx x", 0, 3),
        ("xx'xx x", 3, 6),
    ],
)
def test_forward_word(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.forward_word()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("abc", 0, "bc", 0),
        ("abc", 1, "ac", 1),
        ("abc", 2, "ab", 2),
        ("abc", 3, "abc", 3),
    ],
)
def test_delete_char(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.delete_char()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("abc", 3, "ab", 2),
        ("abc", 2, "ac", 1),
        ("abc", 1, "bc", 0),
        ("abc", 0, "abc", 0),
    ],
)
def test_backward_delete_char(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.backward_delete_char()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("ab", 0, 0),
        ("ab", 1, 1),
        ("ab", 2, 2),
        ("line 1\nline 2", 13, 6),
        ("line 1\nline 2", 8, 1),
        ("line 1\nline 2", 7, 0),
        ("line 1\nline 2", 6, 6),
        ("line 1\nline 2", 1, 1),
        ("line 1\nline 2", 0, 0),
    ],
)
def test_previous_line(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.previous_line()
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [
        ("ab", 0, 0),
        ("ab", 1, 1),
        ("ab", 2, 2),
        ("line 1\nline 2", 0, 7),
        ("line 1\nline 2", 1, 8),
        ("line 1\nline 2", 6, 13),
        ("line 1\nline 2", 7, 7),
        ("line 1\nline 2", 8, 8),
        ("line 1\nline 2", 13, 13),
    ],
)
def test_next_line(start_text: str, start_pos: int, end_pos: int) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.next_line()
    assert edit.edit_pos == end_pos


def test_clear_screen() -> None:
    edit = ReadlineEdit(edit_text="line 1\nline 2", edit_pos=4)
    edit.clear_screen()
    assert edit.edit_pos == 0
    assert edit.edit_text == ""


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("", 0, "", 0),
        ("ab", 1, "b", 0),
        ("line 1\nline 2", 0, "line 1\nline 2", 0),
        ("line 1\nline 2", 1, "ine 1\nline 2", 0),
        ("line 1\nline 2", 6, "\nline 2", 0),
        ("line 1\nline 2", 7, "line 1\nline 2", 7),
        ("line 1\nline 2", 8, "line 1\nine 2", 7),
        ("line 1\nline 2", 13, "line 1\n", 7),
        ("line 1\nline 2\nline 3", 7, "line 1\nline 2\nline 3", 7),
        ("line 1\nline 2\nline 3", 8, "line 1\nine 2\nline 3", 7),
        ("line 1\nline 2\nline 3", 13, "line 1\n\nline 3", 7),
    ],
)
def test_backward_kill_line(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.backward_kill_line()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("", 0, "", 0),
        ("ab", 1, "a", 1),
        ("line 1\nline 2", 0, "\nline 2", 0),
        ("line 1\nline 2", 1, "l\nline 2", 1),
        ("line 1\nline 2", 6, "line 1\nline 2", 6),
        ("line 1\nline 2", 7, "line 1\n", 7),
        ("line 1\nline 2", 8, "line 1\nl", 8),
        ("line 1\nline 2", 13, "line 1\nline 2", 13),
        ("line 1\nline 2\nline 3", 7, "line 1\n\nline 3", 7),
        ("line 1\nline 2\nline 3", 8, "line 1\nl\nline 3", 8),
        ("line 1\nline 2\nline 3", 13, "line 1\nline 2\nline 3", 13),
    ],
)
def test_forward_kill_line(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.forward_kill_line()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("", 0, "", 0),
        ("ab", 1, "", 0),
        ("line 1\nline 2", 0, "\nline 2", 0),
        ("line 1\nline 2", 6, "\nline 2", 0),
        ("line 1\nline 2", 7, "line 1\n", 7),
        ("line 1\nline 2", 13, "line 1\n", 7),
        ("line 1\nline 2\nline 3", 7, "line 1\n\nline 3", 7),
        ("line 1\nline 2\nline 3", 8, "line 1\n\nline 3", 7),
        ("line 1\nline 2\nline 3", 13, "line 1\n\nline 3", 7),
    ],
)
def test_kill_whole_line(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.kill_whole_line()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


def test_kill_whole_line_joins_its_own_kills() -> None:
    edit = ReadlineEdit(edit_text="one two", edit_pos=3)
    edit._paste_buffer[:] = ["old 1", "old 2"]
    edit.kill_whole_line()
    assert edit._paste_buffer == ["old 1", "old 2", "one two"]


def test_kill_whole_line_of_nothing_keeps_the_kills() -> None:
    edit = ReadlineEdit(edit_text="", edit_pos=0)
    edit._paste_buffer[:] = ["old"]
    edit.kill_whole_line()
    assert edit._paste_buffer == ["old"]


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("'x'", 3, "'", 1),
        ("'x'", 2, "''", 1),
        ("'x'", 1, "x'", 0),
        ("'x'", 0, "'x'", 0),
        ("'x' x", 4, "'x", 1),
        ("'x' x", 3, "' x", 1),
        ("'x' x", 2, "'' x", 1),
        ("'x' x", 1, "x' x", 0),
        ("'x'' x", 5, "'x", 1),
        ("'x'' x", 4, "' x", 1),
        ("'x'' x", 3, "'' x", 1),
        ("'x'' x", 2, "''' x", 1),
        ("'x'' x", 1, "x'' x", 0),
        ("'x'' x'", 6, "'x'' '", 5),
        ("'x'' x'", 5, "'x'", 1),
        ("'x'' x'", 4, "' x'", 1),
        ("'x'' x'", 3, "'' x'", 1),
        ("'x'' x'", 2, "''' x'", 1),
        ("'x'' x'", 1, "x'' x'", 0),
        ("xx'xx x", 7, "xx'xx ", 6),
        ("xx'xx x", 6, "xx'x", 3),
        ("xx'xx x", 3, "xx x", 0),
    ],
)
def test_backward_kill_word(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.backward_kill_word()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("'x'", 1, "'", 1),
        ("'x'", 2, "'x", 2),
        ("'x'", 3, "'x'", 3),
        ("'x' x", 1, "'x", 1),
        ("'x' x", 2, "'xx", 2),
        ("'x' x", 3, "'x'x", 3),
        ("'x' x", 4, "'x' ", 4),
        ("'x'' x", 1, "'x", 1),
        ("'x'' x", 2, "'xx", 2),
        ("'x'' x", 3, "'x'x", 3),
        ("'x'' x", 4, "'x''x", 4),
        ("'x'' x", 5, "'x'' ", 5),
        ("'x'' x'", 1, "'x'", 1),
        ("'x'' x'", 2, "'xx'", 2),
        ("'x'' x'", 3, "'x'x'", 3),
        ("'x'' x'", 4, "'x''x'", 4),
        ("'x'' x'", 5, "'x'' ", 5),
        ("'x'' x'", 6, "'x'' x", 6),
        ("xx'xx x", 0, "xx x", 0),
        ("xx'xx x", 3, "xx'x", 3),
    ],
)
def test_kill_word(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.kill_word()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_text", "end_pos"),
    [
        ("a", 0, "a", 1),
        ("a", 1, "a", 1),
        ("abc", 0, "bac", 2),
        ("abc", 1, "bac", 2),
        ("abc", 2, "acb", 3),
        ("abc", 3, "acb", 3),
        ("line 1\nline 2", 6, "line1 \nline 2", 6),
        ("line 1\nline 2", 7, "line 1\nilne 2", 9),
        ("line 1\nline 2", 8, "line 1\nilne 2", 9),
        ("line 1\nline 2", 9, "line 1\nlnie 2", 10),
        ("line 1\nline 2", 10, "line 1\nlien 2", 11),
        ("line 1\nline 2", 13, "line 1\nline2 ", 13),
    ],
)
def test_transpose(
    start_text: str, start_pos: int, end_text: str, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    edit.transpose_chars()
    assert edit.text == end_text
    assert edit.edit_pos == end_pos


@pytest.fixture
def completion_func_for_source() -> CompleterFactory:
    def _factory(source: list[str]) -> Completer:
        def compl(text: str, state: int) -> str | None:
            tmp = (
                [c for c in source if c and c.startswith(text)]
                if text
                else source
            )
            try:
                return tmp[state]
            except IndexError:
                return None

        return compl

    return _factory


@pytest.mark.parametrize(
    ("start_text", "start_pos", "source", "positions"),
    [
        (
            "",
            0,
            ["start", "stop", "next"],
            [("start", 5), ("stop", 4), ("next", 4), ("", 0), ("start", 5)],
        ),
        (
            "non-matching",
            12,
            ["start", "stop", "next"],
            [("non-matching", 12), ("non-matching", 12)],
        ),
        (
            "s",
            1,
            ["start", "stop", "next"],
            [("start", 5), ("stop", 4), ("s", 1)],
        ),
        (
            "trailing",
            0,
            ["start", "stop", "next"],
            [
                ("starttrailing", 5),
                ("stoptrailing", 4),
                ("nexttrailing", 4),
                ("trailing", 0),
            ],
        ),
        (
            "trailing trailing",
            0,
            ["start", "stop", "next"],
            [
                ("starttrailing trailing", 5),
                ("stoptrailing trailing", 4),
                ("nexttrailing trailing", 4),
                ("trailing trailing", 0),
            ],
        ),
        (
            "strailing trailing",
            1,
            ["start", "stop", "next"],
            [
                ("starttrailing trailing", 5),
                ("stoptrailing trailing", 4),
                ("strailing trailing", 1),
            ],
        ),
        (
            "preceding s",
            11,
            ["start", "stop", "next"],
            [
                ("preceding start", 15),
                ("preceding stop", 14),
                ("preceding s", 11),
            ],
        ),
        (
            "multiline\npreceding s\ntrailing",
            21,
            ["start", "stop", "next"],
            [
                ("multiline\npreceding start\ntrailing", 25),
                ("multiline\npreceding stop\ntrailing", 24),
                ("multiline\npreceding s\ntrailing", 21),
            ],
        ),
    ],
)
@pytest.mark.parametrize("autocomplete_key", [None, "tab", "ctrl q"])
def test_enable_autocomplete(
    completion_func_for_source: CompleterFactory,
    start_text: str,
    start_pos: int,
    source: list[str],
    positions: list[tuple[str, int]],
    autocomplete_key: str | None,
) -> None:
    keypress = autocomplete_key if autocomplete_key else "tab"

    compl = completion_func_for_source(source)

    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    kwargs = {}
    if autocomplete_key:
        kwargs["key"] = autocomplete_key
    edit.enable_autocomplete(compl, **kwargs)
    for position in positions:
        expected_text, expected_pos = position
        edit.keypress(edit.size, keypress)
        assert edit.edit_text == expected_text
        assert edit.edit_pos == expected_pos


@pytest.mark.parametrize(
    ("start_text", "start_pos", "edits"),
    [
        ("", 0, [("forward", "start", 5), ("reverse", "", 0)]),
        (
            "",
            0,
            [
                ("reverse", "next", 4),
                ("reverse", "stop", 4),
                ("reverse", "start", 5),
                ("reverse", "", 0),
            ],
        ),
        (
            "",
            0,
            [
                ("forward", "start", 5),
                ("forward", "stop", 4),
                ("forward", "next", 4),
                ("reverse", "stop", 4),
            ],
        ),
        (
            "",
            0,
            [
                ("forward", "start", 5),
                ("forward", "stop", 4),
                ("forward", "next", 4),
                ("forward", "", 0),
                ("forward", "start", 5),
            ],
        ),
        (
            "",
            0,
            [("reverse", "next", 4), ("forward", "", 0)],
        ),
        (
            "st",
            2,
            [
                ("forward", "start", 5),
                ("reverse", "st", 2),
                ("reverse", "stop", 4),
            ],
        ),
    ],
)
@pytest.mark.parametrize(
    ("autocomplete_key", "autocomplete_key_reverse"),
    [
        (None, None),
        ("tab", "shift tab"),
        ("ctrl q", "ctrl m"),
    ],
)
def test_enable_autocomplete_reverse(
    completion_func_for_source: CompleterFactory,
    start_text: str,
    start_pos: int,
    edits: list[tuple[str, str, int]],
    autocomplete_key: str | None,
    autocomplete_key_reverse: str | None,
) -> None:
    source = ["start", "stop", "next"]
    keypress = autocomplete_key if autocomplete_key else "tab"
    keypress_reverse = (
        autocomplete_key_reverse if autocomplete_key_reverse else "shift tab"
    )

    compl = completion_func_for_source(source)

    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    kwargs = {}
    if autocomplete_key:
        kwargs["key"] = autocomplete_key
    if autocomplete_key_reverse:
        kwargs["key_reverse"] = autocomplete_key_reverse
    edit.enable_autocomplete(compl, **kwargs)

    for direction, expected_text, expected_pos in edits:
        if direction == "forward":
            edit.keypress(edit.size, keypress)
        else:
            edit.keypress(edit.size, keypress_reverse)

        assert edit.edit_text == expected_text
        assert edit.edit_pos == expected_pos


def test_enable_autocomplete_clear_state(
    completion_func_for_source: CompleterFactory,
) -> None:
    source = ["start", "stop", "next"]

    compl = completion_func_for_source(source)

    edit = ReadlineEdit(edit_text="s", edit_pos=1)
    edit.enable_autocomplete(compl)
    edit.keypress(edit.size, "tab")
    assert edit.edit_text == "start"
    assert edit.edit_pos == 5
    edit.keypress(edit.size, "home")
    edit.keypress(edit.size, "right")
    assert edit.edit_pos == 1
    edit.keypress(edit.size, "tab")
    assert edit.edit_text == "starttart"
    assert edit.edit_pos == 5


@pytest.mark.parametrize(
    ("autocomplete_delimiters", "word_separator", "final_phrase"),
    [
        (None, " ", "firstw firstw secondw"),
        (None, ";", "firstw;firstw;secondw"),
        (";", " ", "firstw secondw"),
        (";", ";", "firstw;firstw;secondw"),
        ("#", " ", "firstw secondw"),
        ("", " ", "firstw secondw"),
        ("", "-", "firstw-secondw"),
    ],
    ids=[
        "default:space/tab/newline/semicolon-space",
        "default:space/tab/newline/semicolon-semicolon",
        "custom:semicolon-space",
        "custom:semicolon-semicolon",
        "custom:hash-space",
        "no delimiters-space",  # matches from start of text box
        "no delimiters-hyphen",  # matches from start of text box
    ],
)
def test_autocomplete_delimiters(
    completion_func_for_source: CompleterFactory,
    autocomplete_delimiters: str | None,
    word_separator: str,
    final_phrase: str,
) -> None:
    word1 = "firstw"
    word2 = "secondw"
    phrase = word_separator.join([word1, word2])
    phrase_length = len(phrase)

    source = [phrase]

    compl = completion_func_for_source(source)

    edit = ReadlineEdit(edit_text=word1, edit_pos=len(word1))
    edit.enable_autocomplete(compl)
    if autocomplete_delimiters is not None:
        edit.set_completer_delims(autocomplete_delimiters)

    # Completion from word1 to phrase
    edit.keypress(edit.size, "tab")
    assert edit.edit_text == phrase
    assert edit.edit_pos == phrase_length

    # Backspace to after word1 + space
    for _ in range(len(word2)):
        edit.keypress(edit.size, "backspace")
    assert edit.edit_text == word1 + word_separator
    assert edit.edit_pos == len(word1) + 1

    # Completion from word1 + word_separator
    edit.keypress(edit.size, "tab")
    assert edit.edit_text == final_phrase
    assert edit.edit_pos == len(final_phrase)


@pytest.mark.parametrize(
    ("keys", "expected_edit_pos", "expected_text"),
    [
        ([], 0, ""),
        (["F"], 0, ""),
        # A typed run is one step, as in urwid.
        (["F", "O"], 0, ""),
        (["F", "O", "O"], 0, ""),
        (["F", "O", "O", "ctrl w"], 3, "FOO"),
        (["F", "O", "O", "ctrl w", "ctrl _"], 0, ""),
        (["a", "s", "d", "ctrl u", "ctrl u"], 3, "asd"),
    ],
)
def test_undo(
    keys: list[str], expected_edit_pos: int, expected_text: str
) -> None:
    edit = ReadlineEdit()
    for key in keys:
        edit.keypress(edit.size, key)
    edit.undo()
    assert edit.edit_pos == expected_edit_pos
    assert edit.text == expected_text


@pytest.mark.parametrize(
    (
        "paste_buffer",
        "text",
        "max_char",
        "pos",
        "expected_pos",
        "expected_text",
    ),
    [
        (["OO"], "F", None, 1, 3, "FOO"),
        (["BOO", "FOO"], "", None, 0, 3, "FOO"),
        (["BCDE"], "A", 3, 1, 3, "ABC"),
        (["FOO", "BOO", "FOOBAR"], "", 3, 0, 3, "FOO"),
        (["FOOBAR"], "BAR", 3, 0, 0, "BAR"),
    ],
)
def test_paste(
    paste_buffer: list[str],
    text: str,
    max_char: int | None,
    pos: int,
    expected_pos: int,
    expected_text: str,
) -> None:
    edit = ReadlineEdit(edit_text=text, max_char=max_char, edit_pos=pos)
    edit._paste_buffer[:] = paste_buffer
    edit.paste()
    assert edit.edit_pos == expected_pos
    assert edit.edit_text == expected_text


@pytest.mark.parametrize(
    ("text", "key", "max_char", "pos", "expected_pos", "expected_text"),
    [
        ("FOAA", "S", None, 4, 5, "FOAAS"),
        ("FOOBAR", "A", 3, 3, 3, "FOO"),
        ("OO", "F", 3, 0, 1, "FOO"),
        ("ABCDE", "F", 4, 3, 3, "ABCD"),
    ],
)
def test_typing(
    text: str,
    key: str,
    max_char: int | None,
    pos: int,
    expected_pos: int,
    expected_text: str,
) -> None:
    edit = ReadlineEdit(edit_text=text, max_char=max_char, edit_pos=pos)
    assert edit.keypress(edit.size, key) is None
    assert edit.edit_pos == expected_pos
    assert edit.edit_text == expected_text


@pytest.mark.parametrize(
    ("start_text", "start_pos", "end_pos"),
    [("a|b c", 0, 2), ("a|b", 3, 2)],
)
def test_bar_is_not_a_word_char(
    start_text: str, start_pos: int, end_pos: int
) -> None:
    edit = ReadlineEdit(edit_text=start_text, edit_pos=start_pos)
    if start_pos:
        edit.backward_word()
    else:
        edit.forward_word()
    assert edit.edit_pos == end_pos


def test_completes_text_with_spaces_without_delimiters() -> None:
    # #13: zulip-terminal completes full names after an @.
    people = ("Jane Doe", "John Roe")

    def complete_name(text: str, state: int) -> str | None:
        head, at, typed = text.rpartition("@")
        names = [
            f"{head}{at}{p}" for p in people if at and p.startswith(typed)
        ]
        return names[state] if -len(names) <= state < len(names) else None

    edit = ReadlineEdit(edit_text="hi @Jane D", edit_pos=10)
    edit.enable_autocomplete(complete_name)
    edit.set_completer_delims("")
    edit.keypress(edit.size, "tab")
    assert edit.edit_text == "hi @Jane Doe"
    assert edit.edit_pos == len("hi @Jane Doe")


def test_up_and_down_leave_the_key_without_history() -> None:
    edit = ReadlineEdit(edit_text="typed", edit_pos=5)
    assert edit.keypress(edit.size, "up") == "up"
    assert edit.keypress(edit.size, "down") == "down"
    assert edit.edit_text == "typed"


@pytest.mark.parametrize(
    ("up", "down"), [("up", "down"), ("ctrl p", "ctrl n")]
)
def test_history_steps_back_and_forth_to_the_draft(up: str, down: str) -> None:
    edit = ReadlineEdit()
    edit.add_history("first")
    edit.add_history("second")
    edit.set_edit_text("draft")
    edit.set_edit_pos(2)
    assert edit.keypress(edit.size, up) is None
    assert (edit.edit_text, edit.edit_pos) == ("second", 6)
    assert edit.keypress(edit.size, up) is None
    assert edit.edit_text == "first"
    assert edit.keypress(edit.size, up) == up  # the oldest
    assert edit.edit_text == "first"
    assert edit.keypress(edit.size, down) is None
    assert edit.edit_text == "second"
    assert edit.keypress(edit.size, down) is None
    assert (edit.edit_text, edit.edit_pos) == ("draft", 5)
    assert edit.keypress(edit.size, down) == down  # past the newest


def test_history_skips_empty_and_repeated_lines() -> None:
    shared = ["old"]
    edit = ReadlineEdit()
    edit.enable_history(shared)
    for text in ("", "new", "new", "old"):
        edit.add_history(text)
    assert shared == ["old", "new", "old"]


def test_history_waits_for_the_first_and_last_line() -> None:
    edit = ReadlineEdit(edit_text="one\ntwo", edit_pos=7, multiline=True)
    edit.add_history("before")
    edit.keypress(edit.size, "up")
    assert (edit.edit_text, edit.edit_pos) == ("one\ntwo", 3)
    edit.keypress(edit.size, "up")
    assert edit.edit_text == "before"


def test_undo_takes_back_a_recalled_line() -> None:
    edit = ReadlineEdit()
    edit.add_history("before")
    edit.set_edit_text("draft")
    edit.keypress(edit.size, "up")
    edit.keypress(edit.size, "ctrl _")
    assert edit.edit_text == "draft"


def vi(text: str, pos: int, keys: str) -> ReadlineEdit:
    """A vi mode edit of text, put in normal mode at pos, after keys
    (space separated; "␣" for a space)."""
    edit = ReadlineEdit(edit_text=text, edit_pos=pos)
    edit.enable_vi_mode()
    edit.keypress(edit.size, "esc")
    edit.set_edit_pos(pos)
    for key in keys.split():
        edit.keypress(edit.size, " " if key == "␣" else key)
    return edit


def test_vi_mode_is_off_by_default() -> None:
    edit = ReadlineEdit(edit_text="ab", edit_pos=2)
    assert edit.keypress(edit.size, "esc") == "esc"
    edit.keypress(edit.size, "x")
    assert edit.edit_text == "abx"
    assert not edit.vi_normal


def test_vi_esc_steps_back_and_letters_stop_typing() -> None:
    edit = ReadlineEdit(edit_text="ab", edit_pos=2)
    edit.enable_vi_mode()
    edit.keypress(edit.size, "esc")
    assert edit.vi_normal
    assert edit.edit_pos == 1
    edit.keypress(edit.size, "z")  # unbound: nothing happens
    assert edit.edit_text == "ab"
    edit.keypress(edit.size, "i")
    assert not edit.vi_normal
    edit.keypress(edit.size, "z")
    assert edit.edit_text == "azb"


@pytest.mark.parametrize(
    ("pos", "keys", "end_pos"),
    [
        (0, "w", 4),
        (0, "2 w", 7),
        (4, "w", 7),  # bar.baz: the . is a word of its own, as in vi
        (7, "w", 8),
        (0, "e", 2),
        (0, "e e", 6),
        (9, "b", 8),
        (8, "b", 7),
        (8, "b b", 4),
        (8, "0", 0),
        (8, "$", 14),  # the last character, as in vi
        (5, "h", 4),
        (5, "3 l", 8),
    ],
)
def test_vi_motions(pos: int, keys: str, end_pos: int) -> None:
    assert vi("foo bar.baz qux", pos, keys).edit_pos == end_pos


@pytest.mark.parametrize(
    ("pos", "keys", "end_pos"),
    [
        (0, "f ,", 1),
        (0, "2 f ,", 3),
        (0, "f , ;", 3),
        (0, "f , ; ,", 1),
        (0, "t ,", 0),
        (0, "t , ;", 2),  # ; skips the , that t stopped before
        (0, "t , ; ;", 4),
        (6, "F ,", 5),
        (6, "T ,", 6),
        (6, "T , ;", 4),
        (6, "2 F ,", 3),
        (0, "f z", 0),  # no z on the line: no move
        (0, "f , esc l", 2),  # esc cancels the f, l still moves
    ],
)
def test_vi_find_motions(pos: int, keys: str, end_pos: int) -> None:
    assert vi("a,b,c,d", pos, keys).edit_pos == end_pos


@pytest.mark.parametrize(
    ("pos", "keys", "end_text"),
    [
        (0, "d f c", ",d"),
        (0, "d t c", "c,d"),
        (0, "2 d f ,", "c,d"),
        (0, "d 2 f ,", "c,d"),
        (6, "d F b", "a,d"),
        (6, "d T b", "a,bd"),
        (0, "d f z", "a,b,c,d"),  # nothing to find: nothing deleted
        (0, "f , d ;", "ac,d"),
    ],
)
def test_vi_operators_take_find_motions(
    pos: int, keys: str, end_text: str
) -> None:
    assert vi("a,b,c,d", pos, keys).edit_text == end_text


def test_vi_change_to_a_char() -> None:
    edit = vi("a,b,c,d", 0, "c 2 f , X")
    assert (edit.edit_text, edit.vi_normal) == ("Xc,d", False)


def test_vi_caret_skips_the_indent() -> None:
    assert vi("   ab", 4, "^").edit_pos == 3


@pytest.mark.parametrize(
    ("text", "pos", "keys", "end_text", "end_pos"),
    [
        ("foo bar baz", 4, "d w", "foo baz", 4),
        ("foo bar baz", 4, "d 2 w", "foo ", 3),
        ("foo bar baz", 4, "2 d w", "foo ", 3),
        ("a b c d e", 0, "2 d 2 w", "e", 0),
        ("foo bar baz", 4, "d e", "foo  baz", 4),
        ("foo bar baz", 4, "d b", "bar baz", 0),
        ("foo bar baz", 4, "d $", "foo ", 3),
        ("foo bar baz", 4, "D", "foo ", 3),
        ("foo bar baz", 4, "d 0", "bar baz", 0),
        ("foo bar baz", 4, "d d", "", 0),
        ("foo bar baz", 4, "x", "foo ar baz", 4),
        ("foo bar baz", 4, "3 x", "foo  baz", 4),
        ("foo bar baz", 4, "X", "foobar baz", 3),
        ("foo bar baz", 4, "r z", "foo zar baz", 4),
    ],
)
def test_vi_deletes(
    text: str, pos: int, keys: str, end_text: str, end_pos: int
) -> None:
    edit = vi(text, pos, keys)
    assert (edit.edit_text, edit.edit_pos) == (end_text, end_pos)
    assert edit.vi_normal


@pytest.mark.parametrize(
    ("keys", "end_text"),
    [
        ("c w", "foo X baz"),
        ("c e", "foo X baz"),
        ("c $", "foo X"),
        ("C", "foo X"),
        ("s", "foo Xar baz"),
        ("S", "X"),
        ("c c", "X"),
        ("i", "foo Xbar baz"),
        ("a", "foo bXar baz"),
        ("I", "Xfoo bar baz"),
        ("A", "foo bar bazX"),
    ],
)
def test_vi_changes_and_inserts(keys: str, end_text: str) -> None:
    edit = vi("foo bar baz", 4, keys + " X")
    assert edit.edit_text == end_text
    assert not edit.vi_normal


def test_vi_cw_on_a_space_changes_the_space() -> None:
    assert vi("foo  bar", 3, "c w X").edit_text == "fooX bar"


def test_vi_yank_and_put() -> None:
    edit = vi("foo bar", 0, "y w $ p")
    assert edit.edit_text == "foo barfoo "
    edit = vi("foo bar", 4, "y e 0 P")
    assert (edit.edit_text, edit.edit_pos) == ("barfoo bar", 2)
    edit = vi("ab", 0, "x 3 p")
    assert edit.edit_text == "baaa"


def test_vi_undo_takes_back_a_command() -> None:
    edit = vi("foo bar", 4, "d w")
    edit.keypress(edit.size, "u")
    assert edit.edit_text == "foo bar"


def test_vi_j_and_k_walk_the_history() -> None:
    edit = ReadlineEdit()
    edit.enable_vi_mode()
    edit.add_history("first")
    edit.add_history("second")
    for key in ("esc", "k", "k"):
        edit.keypress(edit.size, key)
    assert edit.edit_text == "first"
    edit.keypress(edit.size, "j")
    assert edit.edit_text == "second"


def test_vi_normal_mode_passes_other_keys_on() -> None:
    edit = vi("foo", 2, "")
    assert edit.keypress(edit.size, "enter") == "enter"
    edit.keypress(edit.size, "ctrl a")
    assert edit.edit_pos == 0
    assert edit.vi_normal


def searcher(*history: str) -> ReadlineEdit:
    edit = ReadlineEdit(caption="> ", edit_text="draft", edit_pos=5)
    edit.enable_history(list(history))
    return edit


def press(edit: ReadlineEdit, *keys: str) -> None:
    for key in keys:
        edit.keypress(edit.size, key)


def test_ctrl_r_finds_the_newest_entry_with_the_text() -> None:
    edit = searcher("git status", "ls", "git push", "make")
    press(edit, "ctrl r", "g", "i")
    assert edit.searching
    assert (edit.edit_text, edit.edit_pos) == ("git push", 0)
    assert edit.caption == "(reverse-i-search)`gi': "
    press(edit, "ctrl r")
    assert edit.edit_text == "git status"


def test_ctrl_r_marks_a_failed_search_and_keeps_the_line() -> None:
    edit = searcher("git push", "make")
    press(edit, "ctrl r", "g", "z")
    assert edit.edit_text == "git push"
    assert edit.caption == "(failed reverse-i-search)`gz': "
    press(edit, "backspace")
    assert edit.caption == "(reverse-i-search)`g': "


def test_ctrl_g_goes_back_to_the_line() -> None:
    edit = searcher("git push")
    press(edit, "ctrl r", "g", "ctrl g")
    assert not edit.searching
    assert (edit.edit_text, edit.edit_pos, edit.caption) == (
        "draft",
        5,
        "> ",
    )


def test_another_key_takes_the_entry_and_does_its_command() -> None:
    edit = searcher("git push", "make")
    press(edit, "ctrl r", "p", "u", "ctrl e")
    assert not edit.searching
    assert (edit.edit_text, edit.edit_pos, edit.caption) == (
        "git push",
        8,
        "> ",
    )
    assert edit.keypress(edit.size, "enter") == "enter"


def test_history_goes_on_from_the_entry_found() -> None:
    edit = searcher("one", "two", "three")
    press(edit, "ctrl r", "t", "w", "right")
    press(edit, "up")
    assert edit.edit_text == "one"
    press(edit, "down", "down", "down")
    assert edit.edit_text == "draft"


def test_undo_takes_back_the_whole_search() -> None:
    edit = searcher("git push")
    press(edit, "ctrl r", "p", "u", "ctrl e", "ctrl _")
    assert edit.edit_text == "draft"


def test_ctrl_r_is_free_without_history() -> None:
    edit = ReadlineEdit()
    assert edit.keypress(edit.size, "ctrl r") == "ctrl r"
    assert not edit.searching


def test_ctrl_r_searches_from_vi_normal_mode() -> None:
    edit = searcher("git push")
    edit.enable_vi_mode()
    press(edit, "esc", "ctrl r", "p", "esc")
    assert edit.edit_text == "git push"
    assert edit.vi_normal


@needs_urwid("submit", "cancel")
def test_keys_it_leaves_go_to_urwid() -> None:
    edit = ReadlineEdit(edit_text="hi")
    sent: list[tuple[str, str]] = []
    for name in ("submit", "cancel"):
        urwid.connect_signal(
            edit, name, lambda _w, text, n=name: sent.append((n, text))
        )
    assert edit.keypress(edit.size, "enter") == "enter"
    assert edit.keypress(edit.size, "esc") == "esc"
    assert sent == [("submit", "hi"), ("cancel", "hi")]


@needs_urwid("max_length")
def test_max_length_refuses_a_key_and_cuts_a_paste() -> None:
    edit = ReadlineEdit(edit_text="ab", max_length=3)
    edit.keypress(edit.size, "c")
    assert edit.keypress(edit.size, "d") == "d"
    edit.keypress(edit.size, "ctrl u")
    edit.set_edit_text("x")
    edit.set_edit_pos(1)
    edit.keypress(edit.size, "ctrl y")
    assert edit.edit_text == "xab"


@needs_urwid("max_length")
def test_vi_put_stays_within_max_length() -> None:
    edit = ReadlineEdit(edit_text="ab", edit_pos=0, max_length=4)
    edit.enable_vi_mode()
    for key in ("esc", "y", "y", "3", "p"):
        edit.keypress(edit.size, key)
    assert edit.edit_text == "aabb"


@needs_urwid("overwrite", "allow_tab")
def test_overwrite_and_allow_tab_work_as_in_urwid() -> None:
    edit = ReadlineEdit(edit_text="abc", edit_pos=0, allow_tab=True)
    edit.overwrite = True
    edit.keypress(edit.size, "x")
    assert edit.edit_text == "xbc"
    edit.overwrite = False
    edit.keypress(edit.size, "tab")
    assert edit.edit_text.startswith("x ")


@needs_urwid("text_completer")
def test_text_completer_works_without_enable_autocomplete() -> None:
    edit = ReadlineEdit(
        edit_text="al", text_completer=lambda _t, _p: [("alpha", 5)]
    )
    assert edit.keypress(edit.size, "tab") is None
    assert edit.edit_text == "alpha"


def test_redo_makes_an_undone_change_again() -> None:
    edit = ReadlineEdit()
    for key in ("a", "b", " ", "ctrl w"):
        edit.keypress(edit.size, key)
    assert edit.undo()
    assert edit.edit_text == "ab "
    assert edit.redo()
    assert edit.edit_text == ""
    assert not edit.redo()


def test_a_new_change_drops_what_there_was_to_redo() -> None:
    edit = ReadlineEdit()
    for key in ("a", "ctrl _", "b"):
        edit.keypress(edit.size, key)
    assert not edit.redo()
    assert edit.edit_text == "b"


def test_kills_that_follow_one_another_join() -> None:
    edit = ReadlineEdit(edit_text="a b c d", edit_pos=5)
    for key in ("ctrl w", "ctrl w", "ctrl e", "meta b"):
        edit.keypress(edit.size, key)
    edit.keypress(edit.size, "ctrl k")  # after a move: a kill of its own
    assert edit._paste_buffer == ["b c", "d"]


@needs_urwid("kill_buffer")
def test_edits_can_share_urwid_kill_buffer(history_path: str) -> None:
    if history_path == "own":
        pytest.skip("only urwid's kill_buffer is shared")
    kills: list[str] = []
    first = ReadlineEdit(edit_text="one", kill_buffer=kills)
    second = ReadlineEdit(kill_buffer=kills)
    first.keypress(first.size, "ctrl u")
    second.keypress(second.size, "ctrl y")
    assert kills == ["one"]
    assert second.edit_text == "one"
