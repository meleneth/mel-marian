from setuptools import setup, find_packages

setup(name='mel-marian',
  version='0.0.2',
  description='Utilities to help rename media files according to their tv.com entries',
  author='Meleneth',
  author_email='meleneth@gmail.com',
  license='GPL',
  packages=find_packages('src'),
  package_dir={'': 'src'},
  python_requires='>=3.10',
  install_requires=[
    'requests', 'beautifulsoup4', 'questionary>=2.1,<3', 'tabulate',
    'python-statemachine>=2.6,<3', 'pymediainfo', 'SQLAlchemy>=2,<3'
  ],
  extras_require={'test': ['pytest', 'pytest-cov', 'flexmock']},
  entry_points = {
    'console_scripts': [
      'fetch-episode-guide=mel.marian.fetchepisodeguide.commandline:main',
      'episode-guide-rename=mel.marian.episodeguiderename.commandline:main'
    ]
  },
  zip_safe=False
)
