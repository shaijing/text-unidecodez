"""Command line entry point."""

from ._native import unidecode


def main() -> None:
    import sys

    if len(sys.argv) > 1:
        print(unidecode(" ".join(sys.argv[1:])))
    else:
        for line in sys.stdin:
            sys.stdout.write(unidecode(line))
