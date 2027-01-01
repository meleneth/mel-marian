"""Exercise real Questionary prompts using scripted terminal input."""
from unittest.mock import Mock
from importlib import import_module

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from questionary import unsafe_prompt

from mel.marian.EpisodeRenamer import EpisodeRenamer
from mel.marian.episodeguiderename import commandline
from mel.marian.episodeguiderename.interactive_meta_edit import InteractiveMetaEdit
from mel.marian.episodeguiderename.interactive_season_rename import InteractiveSeasonRename


def answer(questions, keys):
  with create_pipe_input() as pipe:
    pipe.send_text(keys)
    return unsafe_prompt(questions, input=pipe, output=DummyOutput())


@pytest.mark.parametrize("machine", [InteractiveMetaEdit, InteractiveSeasonRename])
def test_menu_returns_original_callable(machine):
  interactive = machine()
  callback = Mock()
  interactive.q("Choose action", [
    {"name": "First", "value": Mock()},
    {"name": "Second", "value": callback},
  ])
  selected = answer(interactive.question, "\x1b[B\r")
  assert selected["choice"] is callback
  selected["choice"]()
  callback.assert_called_once_with()


def test_text_prompt_preserves_default():
  assert answer([{
    "type": "text", "name": "episode_name", "message": "Name",
    "default": "Pilot",
  }], "\r") == {"episode_name": "Pilot"}


def test_rename_defaults_to_no(monkeypatch):
  renamer = EpisodeRenamer()
  mover = Mock()
  monkeypatch.setattr(renamer, "safely_move_files", mover)
  monkeypatch.setattr(import_module("mel.marian.EpisodeRenamer"), "prompt", lambda questions: answer(questions, "\r"))
  renamer.confirm_and_move_files()
  mover.assert_not_called()


def test_ctrl_c_propagates_without_selecting():
  with pytest.raises(KeyboardInterrupt):
    answer([{
      "type": "select", "name": "choice", "message": "Choose",
      "choices": ["No", "Yes"],
    }], "\x03")


def test_cli_cancellation_rolls_back(monkeypatch, tmp_path):
  monkeypatch.chdir(tmp_path)
  session = Mock()
  monkeypatch.setattr(commandline.ShowDB, "session", session)
  monkeypatch.setattr(commandline.ShowDB, "connect", Mock())
  monkeypatch.setattr(commandline, "entry_default", Mock(side_effect=KeyboardInterrupt))
  monkeypatch.setattr("sys.argv", ["episode-guide-rename"])
  assert commandline.main() == 130
  session.rollback.assert_called_once_with()


def test_help_does_not_create_database(monkeypatch, tmp_path):
  monkeypatch.chdir(tmp_path)
  monkeypatch.setattr("sys.argv", ["episode-guide-rename", "--help"])
  with pytest.raises(SystemExit) as exit:
    commandline.main()
  assert exit.value.code == 0
  assert list(tmp_path.iterdir()) == []


def test_metadata_menu_drives_fsm(monkeypatch, tmp_path):
  from mel.marian.tables import ShowDB, Show
  monkeypatch.chdir(tmp_path)
  ShowDB.connect("Example")
  try:
    show = Show.find_or_create(name="Example")
    show.season_find_or_create(season_no=1)
    interactive = InteractiveMetaEdit()
    interactive.set_seriesname("Example")
    interactive.go_display_choices()
    answer(interactive.question, "\r")["choice"]()
    assert interactive.current_state == interactive.season_select
    answer(interactive.question, "\r")["choice"]()
    assert interactive.current_state == interactive.season_operation_select
  finally:
    ShowDB.session.close()


def test_existing_destination_is_not_overwritten(tmp_path):
  from mel.marian.EpisodeGuess import EpisodeGuess
  source = tmp_path / "source.mkv"
  target = tmp_path / "target.mkv"
  source.write_bytes(b"original")
  target.write_bytes(b"existing")
  guess = EpisodeGuess(str(source))
  guess.destination_filename = str(target)
  renamer = EpisodeRenamer()
  renamer.guesses = [guess]
  renamer.safely_move_files()
  assert source.read_bytes() == b"original"
  assert target.read_bytes() == b"existing"
