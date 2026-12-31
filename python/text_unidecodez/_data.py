"""Lazy, read-only package data. All inputs are generated at development time."""

from functools import cache


@cache
def load(name):
    import gzip
    import json
    from importlib.resources import files

    data = files(__package__).joinpath("data", name + ".json.gz").read_bytes()
    return json.loads(gzip.decompress(data))
