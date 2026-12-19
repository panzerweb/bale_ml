"""CLI wrapper; install bale-ml editable before running this script."""

import sys

from bale_ml.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["generate", *sys.argv[1:]]))
