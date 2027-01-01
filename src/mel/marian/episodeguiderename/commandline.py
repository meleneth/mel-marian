#!/usr/bin/env python
import argparse
import logging
import sys
import os

from tabulate import tabulate
from questionary import unsafe_prompt as prompt

from mel.marian import GuideFetcher, EpisodeRenamer, SeriesInfo, EpisodeGuess
from mel.marian.tables import ShowDB, Show, Season, Episode
from mel.marian.GuideFetcher import GuideFetchError
from mel.marian.episodeguiderename.interactive_meta_edit import InteractiveMetaEdit
from mel.marian.episodeguiderename.interactive_season_rename import InteractiveSeasonRename

def ensure_guide(seriesname, show_id=None):
  show = Show.find(name=seriesname)
  if show is not None and any(season.episodes for season in show.seasons):
    logging.info("Found series info DB")
    return
  fetcher = GuideFetcher()
  fetcher.find_guide(seriesname, show_id=show_id)
  fetcher.save_guide_db(seriesname)


def entry_edit(args, seriesname):
  ensure_guide(seriesname, args.show_id)
  logger = logging.getLogger()
  interactive = InteractiveMetaEdit()
  interactive.set_seriesname(seriesname)
  interactive.go_display_choices()

  while(True):
    logger.info("Current state is: %s", interactive.current_state)
    answer = prompt(interactive.question)
    if answer['choice']:
      answer['choice']()

def entry_season_rename(args, seriesname):
  ensure_guide(seriesname, args.show_id)
  logger = logging.getLogger()
  interactive = InteractiveSeasonRename()
  interactive.set_seriesname(seriesname)
  interactive.go()

  while(True):
    #logger.info("Current state is: %s", interactive.current_state)
    answer = prompt(interactive.question)
    if answer['choice']:
      answer['choice']()

def entry_default(args, seriesname):
  logger = logging.getLogger()
  ensure_guide(seriesname, args.show_id)
  seriesinfo = SeriesInfo(seriesname).load_show()
  seriesinfo.interactive_db_audit_seriesdata()
  seriesinfo.load_episodes()
  renamer = EpisodeRenamer()
  renamer.load_media_files()
  renamer.guess_series(seriesinfo)
  renamer.display_guesses()
  if renamer.any_need_renaming():
    renamer.confirm_and_move_files()

def get_parser():
  parser = argparse.ArgumentParser(description='a program to do great things')
  parser.set_defaults(func=entry_default)
  parser.add_argument('--show-id', type=int, help='Select a specific TVmaze show ID when fetching a missing guide')
  subparsers = parser.add_subparsers(help='sub-command help')

  renamer_edit_parser = subparsers.add_parser('edit', help='')
  renamer_edit_parser.set_defaults(func=entry_edit)

  renamer_renameseason_parser = subparsers.add_parser('seasonrename', help='')
  renamer_renameseason_parser.set_defaults(func=entry_season_rename)

  return parser

def main():
  logging.basicConfig(
    format="%(asctime)s %(levelname)s: %(message)s",
    datefmt="%m/%d/%Y %I:%M:%S %p",
    level=logging.INFO,
    stream=sys.stdout
  )
  logger = logging.getLogger()

  cwd = os.getcwd()
  logger.info("Starting run in directory: %s" % (cwd))
  seriesname = os.path.basename(cwd)
  logger.info("Using '%s' as series name" % (seriesname))

  parser = get_parser()
  args = parser.parse_args()
  ShowDB.connect(seriesname)

  try:
    args.func(args, seriesname)
  except (KeyboardInterrupt, EOFError):
    ShowDB.session.rollback()
    logger.info("Cancelled.")
    return 130
  except GuideFetchError as error:
    ShowDB.session.rollback()
    logger.error("%s", error)
    return 1
