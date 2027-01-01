import mel.marian
from mel.marian import EpisodeRenamer, SeriesInfo, EpisodeGuess

def test_SeriesInfo_season():
  info = SeriesInfo("Cowboy Bebop")

def test_EpisodeGuess_is_video_file():
  guess = EpisodeGuess("Serial_Experiments_Lain_01.mkv")
  assert guess.is_video_file()

  guess = EpisodeGuess("Serial_Experiments_Lain_01.json")
  assert not guess.is_video_file()

def test_EpisodeGuess_guesses_episodes():
  pass


def test_EpisodeRenamer_guess_file():
  renamer = EpisodeRenamer()

def test_EpisodeRenamer_guess_episodes():
  renamer = EpisodeRenamer()
