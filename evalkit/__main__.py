"""Allow `python3 -m evalkit` from the repository root."""

from evalkit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
