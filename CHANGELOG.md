# 0.16.0 (2026-12-17)

- Added a wheel to the releases (#26)
- Added the license to the source distribution (#19)
- Added line history: `enable_history()` and `add_history()`, recalled
  with up and down on the first and the last line (#14)
- Added reverse history search with ctrl r (#14)
- Added type annotations, with a `py.typed` marker
- Added vi mode: `enable_vi_mode()`, with the normal mode motions,
  operators, counts, put and undo (#21)
- Changed `undo()` to return whether it changed the text, as urwid's
  own `Edit.undo()` does
- Dropped support for Python 3.10 and older
- Fixed `meta x` joining the wrong entries of the paste buffer when it
  held older kills, so `ctrl y` pasted back only part of the line
- Fixed `|` counting as a word character for every `word_chars`
- Fixed the cursor commands raising `TypeError` when urwid has no
  cursor position
- Stopped shipping the tests inside the package
- Stopped calling the completer with `None` as the state once the cycle
  goes past either end of the completions
