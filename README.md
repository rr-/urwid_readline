urwid_readline
----

Text input widget for [urwid](https://github.com/urwid/urwid) that supports
readline shortcuts.

### Installation

`pip install urwid-readline`

Example how to use the program can be found in the
[examples](https://github.com/rr-/urwid_readline/blob/main/example/)
directory.

### Development

See [CONTRIBUTING.md](CONTRIBUTING.md).

### Features

Supported operations:

| Command                                               | Key Combination                               |
| ----------------------------------------------------- | --------------------------------------------- |
| Jump to the Beginning of line                         | <kbd>Ctrl</kbd> + <kbd>A</kbd>                |
| Jump backward one character                           | <kbd>Ctrl</kbd> + <kbd>B</kbd> / <kbd>←</kbd> |
| Jump backward one word                                | <kbd>Meta</kbd> + <kbd>B</kbd>                |
| Delete one character                                  | <kbd>Ctrl</kbd> + <kbd>D</kbd>                |
| Delete one word                                       | <kbd>Meta</kbd> + <kbd>D</kbd>                |
| Jump to the end of line                               | <kbd>Ctrl</kbd> + <kbd>E</kbd>                |
| Jump forward one character                            | <kbd>Ctrl</kbd> + <kbd>F</kbd> / <kbd>→</kbd> |
| Jump forward one word                                 | <kbd>Meta</kbd> + <kbd>F</kbd>                |
| Delete previous character                             | <kbd>Ctrl</kbd> + <kbd>H</kbd>                |
| Transpose characters                                  | <kbd>Ctrl</kbd> + <kbd>T</kbd>                |
| Kill (cut) forwards to the end of the line            | <kbd>Ctrl</kbd> + <kbd>K</kbd>                |
| Kill (cut) backwards to the start of the line         | <kbd>Ctrl</kbd> + <kbd>U</kbd>                |
| Kill (cut) forwards to the end of the current word    | <kbd>Meta</kbd> + <kbd>D</kbd>                |
| Kill (cut) backwards to the start of the current word | <kbd>Ctrl</kbd> + <kbd>W</kbd>                |
| Paste last kill                                       | <kbd>Ctrl</kbd> + <kbd>Y</kbd>                |
| Undo last action                                      | <kbd>Ctrl</kbd> + <kbd>_</kbd>                |
| Jump to previous line                                 | <kbd>Ctrl</kbd> + <kbd>P</kbd> / <kbd>↑</kbd> |
| Jump to next line                                     | <kbd>Ctrl</kbd> + <kbd>N</kbd> / <kbd>↓</kbd> |
| Clear screen                                          | <kbd>Ctrl</kbd> + <kbd>L</kbd>                |
| Autocomplete                                          | <kbd>Tab</kbd> / <kbd>Shift</kbd> + <kbd>Tab</kbd> |

### Autocomplete

`enable_autocomplete` takes a completer in the style of Python's `readline`
module: a function of the text to complete and an index, which returns the
completion at that index, or `None` past the last one. <kbd>Tab</kbd> steps
forward through the completions, <kbd>Shift</kbd> + <kbd>Tab</kbd> back, and
stepping past either end brings back the text as typed.

```python
def complete(text, state):
    names = [n for n in ("start", "stop", "next") if n.startswith(text)]
    return names[state] if -len(names) <= state < len(names) else None


edit = ReadlineEdit()
edit.enable_autocomplete(complete)  # or (complete, key=..., key_reverse=...)
```

The text to complete runs from the last delimiter before the cursor: a space,
tab, newline or `;` by default, and `set_completer_delims` changes them. To
complete text that holds spaces, such as full names, set no delimiters: the
completer then gets everything before the cursor and returns it with the
completion in place.

```python
people = ("Jane Doe", "John Roe")


def complete_name(text, state):
    head, at, typed = text.rpartition("@")
    names = [f"{head}{at}{p}" for p in people if at and p.startswith(typed)]
    return names[state] if -len(names) <= state < len(names) else None


edit.enable_autocomplete(complete_name)
edit.set_completer_delims("")  # "hi @Jane D" completes to "hi @Jane Doe"
```

### History

History is off until `enable_history` or the first `add_history`. Then
<kbd>↑</kbd> / <kbd>Ctrl</kbd> + <kbd>P</kbd> on the first line recalls the
previous entry, and <kbd>↓</kbd> / <kbd>Ctrl</kbd> + <kbd>N</kbd> on the last
line the next one, then the line being typed. The application adds each line
the user enters; empty lines and repeats of the last entry are left out.

```python
edit = ReadlineEdit()
# Optional: start from, and keep adding to, a list of earlier lines.
edit.enable_history(saved_lines)


def entered(text):
    edit.add_history(text)
    edit.set_edit_text("")
```
