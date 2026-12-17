# 0.17.0 (2026-12-17)

- Added `redo()`, which makes a change `undo()` took back again
- Changed undo to take back a run of typed characters at once, as
  urwid 5 does
- Changed kills that follow one another, such as `ctrl w` twice, to
  join into one, as in readline, so `ctrl y` pastes them back together
- Changed ReadlineEdit to use urwid 5's undo history and `kill_buffer`
  where urwid has them, so `undo_limit` works and edits can share their
  kills; on older urwid it keeps its own, which behave the same
- Fixed enter and esc not sending urwid's `submit` and `cancel`
  signals: keys no readline command takes now go to urwid's `Edit`,
  so `overwrite`, `allow_tab` and `text_completer` work too
- Fixed typing or pasting past urwid's `max_length` raising
  `ValueError`: a key that does not fit is returned, and a paste is cut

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
