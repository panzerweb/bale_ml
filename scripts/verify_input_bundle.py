"""Validate input ZIP schema/hashes without extracting, training or loading models."""

import sys

from bale_ml.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["verify-input", *sys.argv[1:]]))
