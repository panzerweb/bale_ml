"""Run a chronological experiment through the installed package CLI."""

import sys
from bale_ml.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["train", *sys.argv[1:]]))
