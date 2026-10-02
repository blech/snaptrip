# snaptrip

snaptrip shows your Dopplr trips alongside the Flickr photos you took on
them. It started in 2008 as a Google App Engine app built on the Dopplr API;
Dopplr closed in 2010, so it now builds a static site from a Dopplr data export.

## Try it

```bash
uv sync
cp snaptrip.example.toml snaptrip.toml   # points at a sample export
uv run flask --app snaptrip run --debug  # http://127.0.0.1:5000/
```

## Use your own export

1. Put your Dopplr export (the folder with `full_data.json` and `trips.ics`)
   somewhere, e.g. `data/`. It is ignored by git.
2. Edit `snaptrip.toml`: `export_dir`, your name, your home city (or dated
   homes, if you moved), and your Flickr username or NSID.
3. Get a Flickr API key at <https://www.flickr.com/services/apps/create/> and
   fetch photos (public photos only):

   Put the key in a `.env` file in the project root (ignored by git), which
   Flask reads automatically:

   ```
   FLICKR_API_KEY=your-key-here
   ```

   ```bash
   uv run flask --app snaptrip fetch-photos            # skips trips already fetched
   uv run flask --app snaptrip fetch-photos --refresh  # re-fetch everything
   uv run flask --app snaptrip fetch-photos --trip 4765
   ```

4. Preview with `flask --app snaptrip run --debug`, then build:

   ```bash
   uv run flask --app snaptrip freeze   # writes build/
   ```

   `build/` uses relative links, so it can be hosted anywhere, including a
   sub-path. `freeze` never deletes files it didn't write, and `build_dir`
   may not be (or contain) the project, export or cache directory.

## Development

```bash
uv run pytest
```

The stats code is a port of the original; `tests/golden/` explains how it is
checked against the original Python 2 code.

Map data: © OpenStreetMap contributors. Country outlines: Natural Earth.
