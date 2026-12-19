"""Prepare an input ZIP using package code; no model training or unsafe extraction."""

import sys
from bale_ml.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["prepare", *sys.argv[1:]]))
