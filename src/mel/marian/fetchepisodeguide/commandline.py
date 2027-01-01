#!/usr/bin/env python
import argparse
import logging

from mel.marian import GuideFetcher
from mel.marian.GuideFetcher import GuideFetchError
from mel.marian.tables import ShowDB


def get_parser():
  parser = argparse.ArgumentParser(description="Fetch or extend a local episode guide from TVmaze.")
  parser.add_argument("series", nargs="+", help="Series name (also the local database name)")
  parser.add_argument("--show-id", type=int, help="Select a specific TVmaze show ID")
  return parser


def main():
  logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
  args = get_parser().parse_args()
  seriesname = " ".join(args.series)
  fetcher = GuideFetcher()
  try:
    # Do not create a database if the lookup or HTTP request fails.
    fetcher.find_guide(seriesname, show_id=args.show_id)
    ShowDB.connect(seriesname)
    added = fetcher.save_guide_db(seriesname)
    logging.info("Imported %s new episodes for %s.", added, seriesname)
  except GuideFetchError as error:
    logging.error("%s", error)
    return 1
  except (KeyboardInterrupt, EOFError):
    logging.info("Cancelled.")
    return 130
