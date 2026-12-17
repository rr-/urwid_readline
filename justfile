# Try the widget with its features switched on and off
playground:
    uv run example/playground.py

# The smallest program that uses the widget
example:
    uv run example/example.py

test *args:
    uv run --locked pytest {{args}}

check:
    uv run --locked prek run -a

# Build and check the release files; upload them with `uv publish`
release:
    rm -rf dist
    uv build
    uvx twine check dist/*
