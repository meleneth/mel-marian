"""Fetch numbered episode guides from the TVmaze public API."""
import datetime
import logging
import time

import requests
from bs4 import BeautifulSoup

from mel.marian.tables import ShowDB, Show, Season, Episode


class GuideFetchError(RuntimeError):
  """A guide could not be fetched or safely imported."""


class GuideFetcher(object):
  base_url = "https://api.tvmaze.com"
  timeout = (5, 20)
  max_attempts = 3

  def __init__(self):
    self.episodes = []
    self.source_url = None

  def fetch_json(self, path, params=None):
    url = self.base_url + path
    for attempt in range(self.max_attempts):
      try:
        response = requests.get(
          url, params=params, timeout=self.timeout,
          headers={"User-Agent": "mel-marian/0.0.3 (https://github.com/meleneth/mel-marian)"},
        )
        if response.status_code in (429, 500, 502, 503, 504) and attempt + 1 < self.max_attempts:
          delay = 2 ** attempt
          retry_after = response.headers.get("Retry-After")
          if retry_after:
            # Do not hammer a rate-limited service or wait indefinitely.
            if not retry_after.isdigit() or int(retry_after) > 10:
              response.raise_for_status()
            delay = max(delay, int(retry_after))
          time.sleep(delay)
          continue
        response.raise_for_status()
        return response.json()
      except (requests.RequestException, ValueError) as error:
        raise GuideFetchError(f"TVmaze request failed: {url}: {error}") from error

  def resolve_show(self, name, show_id=None):
    if show_id is not None:
      if not isinstance(show_id, int) or show_id <= 0:
        raise GuideFetchError("TVmaze show ID must be a positive integer.")
      return self.fetch_json(f"/shows/{show_id}")
    results = self.fetch_json("/search/shows", params={"q": name})
    if not results:
      raise GuideFetchError(f"No TVmaze matches for {name!r}.")
    shows = [result["show"] for result in results]
    exact = [show for show in shows if show["name"].casefold() == name.casefold()]
    candidates = exact or shows
    if len(candidates) == 1:
      return candidates[0]
    options = "; ".join(
      f'{show["name"]} ({(show.get("premiered") or "unknown")[:4]}, ID {show["id"]})'
      for show in candidates[:10]
    )
    raise GuideFetchError(f"Ambiguous TVmaze match for {name!r}: {options}. Use --show-id.")

  def find_guide(self, name, show_id=None):
    self.episodes = []
    self.source_url = None
    try:
      show = self.resolve_show(name, show_id)
      records = self.fetch_json(f'/shows/{show["id"]}/episodes')
      if not isinstance(records, list):
        raise GuideFetchError("TVmaze returned an invalid episode list.")
      episodes = []
      seen = set()
      for record in records:
        season_no = record["season"]
        episode_no = record["number"]
        # Unnumbered specials have no stable SxxExx filename.
        if episode_no is None:
          continue
        if type(season_no) is not int or type(episode_no) is not int or season_no < 1 or episode_no < 1:
          raise GuideFetchError("TVmaze returned an invalid season or episode number.")
        key = (season_no, episode_no)
        if key in seen:
          raise GuideFetchError(f"TVmaze returned duplicate episode S{season_no:02}E{episode_no:02}.")
        seen.add(key)
        title = record["name"]
        if not isinstance(title, str) or not title.strip():
          raise GuideFetchError("TVmaze returned an episode without a title.")
        air_date = record.get("airdate")
        date = datetime.date.fromisoformat(air_date) if air_date else None
        episodes.append({
          "show_name": show["name"],
          "season_no": season_no,
          "episode_no": episode_no,
          "name": title,
          "air_date": datetime.datetime.combine(date, datetime.time()) if date else None,
          "description": BeautifulSoup(record.get("summary") or "", "html.parser").get_text(" ", strip=True),
        })
      if not episodes:
        raise GuideFetchError(f"No numbered episodes found for {name!r}.")
    except (KeyError, TypeError, ValueError, AttributeError) as error:
      raise GuideFetchError(f"Invalid TVmaze guide data for {name!r}: {error}") from error
    self.episodes = sorted(episodes, key=lambda episode: (episode["season_no"], episode["episode_no"]))
    self.source_url = show.get("url") or f'https://www.tvmaze.com/shows/{show["id"]}'
    logging.info("Episode data from TVmaze: %s (CC BY-SA)", self.source_url)
    return self.episodes

  def save_guide_db(self, name):
    """Append missing numbered episodes transactionally, preserving local edits."""
    if not self.episodes:
      raise GuideFetchError("No fetched episode guide to save.")
    session = ShowDB.session
    added = 0
    try:
      show = Show.find(name=name)
      if show is None:
        show = Show(name=name)
        session.add(show)
        session.flush()
      seasons = {season.season_no: season for season in show.seasons}
      existing = {
        (season.season_no, episode.episode_no)
        for season in show.seasons for episode in season.episodes
      }
      for episode in self.episodes:
        season_no = episode["season_no"]
        key = (season_no, episode["episode_no"])
        if key in existing:
          continue
        if season_no not in seasons:
          seasons[season_no] = Season(show=show, season_no=season_no)
          session.add(seasons[season_no])
        session.add(Episode(
          season=seasons[season_no], episode_no=episode["episode_no"],
          name=episode["name"], air_date=episode["air_date"],
          description=episode["description"],
        ))
        existing.add(key)
        added += 1
      session.commit()
    except BaseException:
      session.rollback()
      raise
    return added
