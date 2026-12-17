# Contributing

## Setup

The project is managed with [uv](https://docs.astral.sh/uv/).
`uv run pytest` runs the tests.

The checks run through [prek](https://prek.j178.dev), configured in
`prek.toml`:

```
uv run prek install
```

This installs both the pre-commit hooks and the commit-msg hook.
`uv run prek run -a` runs the checks on every file.

## Commits

- Subject: `module: imperative description`, at most 50 characters, no
  period at the end. The module is the file or folder that the change
  touches most, spelled as its name: `readline_edit`, `tests`,
  `example`, `workflows`, `readme`, `pyproject`. Two modules equally:
  `readline_edit+tests`. Never a change type (`feat`, `fix`, `chore`,
  `ci`, `docs`, ...).
- A blank line, then a body wrapped at 72 characters that says what
  changed and why, without repeating the subject.
- No trailers (`Co-Authored-By`, `Signed-off-by`).
- One commit does one thing. Split a commit that does several.
- Every commit stands on its own: the checks pass and the tests are
  green.

The commit-msg hook (`tools/check_commit_msg.py`) enforces the subject,
wrapping and trailer rules. CI checks every commit of a pull request
the same way.
