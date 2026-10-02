# Golden output from the original snaptrip

`fixture.json` is what the original 2008 Python 2 code (git revision `dd630f6`)
produces for the fixture export in `tests/fixtures/export`. The Python 3 port
is tested against it.

To regenerate it (needs Docker):

```bash
mkdir -p tests/golden/original
git archive dd630f6 main.py colors | tar -x -C tests/golden/original
docker run --rm -v "$PWD":/work -w /work python:2.7 bash -c \
  "pip install -q 'geopy<2' && python tests/golden/harness.py \
   tests/fixtures/export tests/fixtures/home_city.json 2014-01-01 tests/golden/fixture.json"
```

`tests/golden/original/` is ignored by git.

geopy 1.23 (the last version supporting Python 2) uses the same geodesic
distance as current geopy, so distances are compared exactly.

For a real export, write its home city to `data/home_city.json` and run the
same command with `data`, `data/home_city.json` and `data/golden/real.json`
(create `data/golden/` first). `tests/test_golden_real.py` uses it when present.
