import datetime
from unittest.mock import Mock

import pytest
import requests

from mel.marian.GuideFetcher import GuideFetcher, GuideFetchError
from mel.marian.tables import ShowDB, Show, Episode
from mel.marian.fetchepisodeguide import commandline as fetch_cli
from mel.marian.episodeguiderename import commandline as rename_cli


SHOW = {"id": 7, "name": "Example", "premiered": "2001-01-01", "url": "https://www.tvmaze.com/shows/7/example"}
OTHER = {"id": 8, "name": "Example", "premiered": "2020-01-01"}
EPISODES = [
  {"season": 2, "number": 1, "name": "Return", "airdate": None, "summary": None},
  {"season": 1, "number": 1, "name": "Pilot", "airdate": "2001-01-01", "summary": "<p>Hello &amp; welcome.</p>"},
  {"season": 1, "number": None, "name": "Special", "airdate": None, "summary": None},
]


def response(payload=None, status=200, headers=None):
  result = Mock(status_code=status, headers=headers or {})
  result.json.return_value = payload
  if status >= 400:
    result.raise_for_status.side_effect = requests.HTTPError(str(status))
  return result


@pytest.fixture
def database(monkeypatch, tmp_path):
  monkeypatch.chdir(tmp_path)
  ShowDB.connect("Example")
  yield ShowDB.session
  ShowDB.session.close()


def test_fetch_guide_normalizes_and_sorts(monkeypatch):
  get = Mock(side_effect=[response([{"show": SHOW}]), response(EPISODES)])
  monkeypatch.setattr(requests, "get", get)
  fetcher = GuideFetcher()
  episodes = fetcher.find_guide("Example")
  assert get.call_args_list[0].args == ("https://api.tvmaze.com/search/shows",)
  assert get.call_args_list[0].kwargs["params"] == {"q": "Example"}
  assert get.call_args_list[0].kwargs["timeout"] == (5, 20)
  assert get.call_args_list[1].args == ("https://api.tvmaze.com/shows/7/episodes",)
  assert [(e["season_no"], e["episode_no"]) for e in episodes] == [(1, 1), (2, 1)]
  assert episodes[0]["air_date"] == datetime.datetime(2001, 1, 1)
  assert episodes[0]["description"] == "Hello & welcome."
  assert episodes[1]["air_date"] is None
  assert episodes[1]["description"] == ""
  assert fetcher.source_url == SHOW["url"]


def test_ambiguous_lookup_requires_id(monkeypatch):
  get = Mock(return_value=response([{"show": SHOW}, {"show": OTHER}]))
  monkeypatch.setattr(requests, "get", get)
  with pytest.raises(GuideFetchError, match=r"ID 7.*ID 8.*--show-id"):
    GuideFetcher().find_guide("Example")
  assert get.call_count == 1


def test_exact_title_wins_over_fuzzy_match(monkeypatch):
  fuzzy = dict(OTHER, name="Example Returns")
  monkeypatch.setattr(requests, "get", Mock(return_value=response([{"show": fuzzy}, {"show": SHOW}])))
  assert GuideFetcher().resolve_show("example") == SHOW


def test_explicit_id_bypasses_search(monkeypatch):
  get = Mock(side_effect=[response(SHOW), response(EPISODES)])
  monkeypatch.setattr(requests, "get", get)
  GuideFetcher().find_guide("Example", show_id=7)
  assert get.call_args_list[0].args == ("https://api.tvmaze.com/shows/7",)


@pytest.mark.parametrize("records", [[], [EPISODES[0], EPISODES[0]], [{"season": 1, "number": 1}], {"wrong": "shape"}])
def test_invalid_guides_do_not_leave_partial_results(monkeypatch, records):
  fetcher = GuideFetcher()
  fetcher.episodes = [{"old": True}]
  monkeypatch.setattr(requests, "get", Mock(side_effect=[response(SHOW), response(records)]))
  with pytest.raises(GuideFetchError):
    fetcher.find_guide("Example", show_id=7)
  assert fetcher.episodes == []


def test_rate_limit_retry(monkeypatch):
  import importlib
  module = importlib.import_module("mel.marian.GuideFetcher")
  sleep = Mock()
  monkeypatch.setattr(module.time, "sleep", sleep)
  get = Mock(side_effect=[response(status=429, headers={"Retry-After": "3"}), response(SHOW)])
  monkeypatch.setattr(requests, "get", get)
  assert GuideFetcher().resolve_show("Example", show_id=7) == SHOW
  sleep.assert_called_once_with(3)
  assert get.call_count == 2


def test_timeout_is_reported(monkeypatch):
  monkeypatch.setattr(requests, "get", Mock(side_effect=requests.Timeout("timeout")))
  with pytest.raises(GuideFetchError, match="request failed"):
    GuideFetcher().resolve_show("Example")


def test_import_is_idempotent_and_preserves_edits(monkeypatch, database):
  fetcher = GuideFetcher()
  monkeypatch.setattr(requests, "get", Mock(side_effect=[response(SHOW), response(EPISODES)]))
  fetcher.find_guide("Example", show_id=7)
  assert fetcher.save_guide_db("Example") == 2
  episode = database.query(Episode).filter_by(name="Pilot").one()
  episode.name = "My corrected title"
  database.commit()
  assert fetcher.save_guide_db("Example") == 0
  assert database.query(Episode).count() == 2
  assert database.query(Episode).filter_by(name="My corrected title").one().air_date == datetime.datetime(2001, 1, 1)
  assert Show.find(name="Example").seasons[0].season_no == 1


def test_import_rolls_back_on_failure(monkeypatch, database):
  fetcher = GuideFetcher()
  monkeypatch.setattr(requests, "get", Mock(side_effect=[response(SHOW), response(EPISODES)]))
  fetcher.find_guide("Example", show_id=7)
  fetcher.episodes[1]["name"] = object()
  from sqlalchemy.exc import StatementError
  with pytest.raises(StatementError):
    fetcher.save_guide_db("Example")
  assert database.query(Show).count() == 0
  assert database.query(Episode).count() == 0


def test_fetch_cli_creates_database(monkeypatch, tmp_path):
  monkeypatch.chdir(tmp_path)
  monkeypatch.setattr(requests, "get", Mock(side_effect=[response(SHOW), response(EPISODES)]))
  monkeypatch.setattr("sys.argv", ["fetch-episode-guide", "Example", "--show-id", "7"])
  assert fetch_cli.main() is None
  assert (tmp_path / "Example.sqlite").is_file()
  assert ShowDB.session.query(Episode).count() == 2
  ShowDB.session.close()


def test_failed_fetch_cli_does_not_create_database(monkeypatch, tmp_path):
  monkeypatch.chdir(tmp_path)
  monkeypatch.setattr(requests, "get", Mock(return_value=response([])))
  monkeypatch.setattr("sys.argv", ["fetch-episode-guide", "Example"])
  assert fetch_cli.main() == 1
  assert list(tmp_path.iterdir()) == []


def test_rename_recovers_empty_guide_then_reuses_it(monkeypatch, database):
  get = Mock(side_effect=[response(SHOW), response(EPISODES)])
  monkeypatch.setattr(requests, "get", get)
  rename_cli.ensure_guide("Example", show_id=7)
  assert database.query(Episode).count() == 2
  rename_cli.ensure_guide("Example")
  assert get.call_count == 2
