# Marian

Interactive media filename matching and episode-guide renaming utilities.

## Install

Python 3.10+ is required. Install into an isolated environment (or use pipx):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

## Usage

From the series directory (whose basename is used as the series name):

```sh
episode-guide-rename
episode-guide-rename edit
episode-guide-rename seasonrename
```

Use the arrow keys and Enter to choose actions. Ctrl-C cancels the current
session without applying pending database changes; already committed edits
or completed file moves are not undone. Review the proposed filenames before
confirming a rename.

Marian now uses Questionary (with prompt_toolkit 3) rather than PyInquirer.
Existing SQLite episode guides are retained. Guide fetching still uses the
original legacy tv.com scraper; fetching fresh guides from a modern
provider is not part of this update.

## Development

```sh
python -m pip install -e '.[test]'
python -m pytest
```

The test suite includes scripted terminal input, so no real files or interactive
terminal are needed for prompt tests.
