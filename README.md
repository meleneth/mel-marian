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
Existing SQLite episode guides are retained. If a local guide is missing
or empty, Marian fetches the numbered episodes from the [TVmaze API](https://www.tvmaze.com/api).
No API key is needed.

To fetch or extend a guide explicitly (without renaming any files):

```sh
fetch-episode-guide "The Big Bang Theory"
```

If multiple shows match, Marian lists their IDs. Pass the intended ID (for
example, 66 for The Big Bang Theory), keeping the local name the same as the
series directory:

```sh
fetch-episode-guide "The Big Bang Theory" --show-id 66
# Or, when starting a rename with no cached guide:
episode-guide-rename --show-id 66
```

The import only adds missing numbered episodes, preserving existing
episode names and other metadata. Unnumbered specials are excluded.
TVmaze episode data is licensed under [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/);
Marian credits TVmaze and prints the source show URL when fetching.
Redistributed TVmaze-derived data must retain attribution and comply with
the ShareAlike terms.

## Development

```sh
python -m pip install -e '.[test]'
python -m pytest
```

The test suite includes scripted terminal input, so no real files or interactive
terminal are needed for prompt tests.
