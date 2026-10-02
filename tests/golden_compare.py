"""Load the golden output and normalise port output to the same shape."""
import json
from datetime import date
from pathlib import Path

GOLDEN = json.loads((Path(__file__).parent / "golden" / "fixture.json").read_text())


def normalise(obj):
    """Match the harness: string keys, ISO dates, trip dicts replaced by their id."""
    def walk(value):
        if isinstance(value, dict):
            if {"id", "start", "city"} <= value.keys():
                return {"trip": value["id"]}
            return {str(k): walk(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [walk(v) for v in value]
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        return value
    return json.loads(json.dumps(walk(obj)))
