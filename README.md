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
   sub-path (set `relative_urls = false` for links from the site root).
   `freeze` never deletes files it didn't write, and `build_dir` may not be
   (or contain) the project, export or cache directory.

## Deploying to App Engine

`deploy/app.yaml` serves the frozen site as static files (no application
code), including the 2008-era URLs such as `/trip/4765` and
`/overview/year/2008`. Build into `deploy/www` and deploy:

```bash
# snaptrip.toml: build_dir = "deploy/www" and relative_urls = false
uv run flask --app snaptrip freeze
gcloud app deploy deploy/app.yaml --project YOUR-PROJECT
```

The old URLs sit at other depths than the pages they serve, so relative links
would break on them; hence `relative_urls = false`.

`tests/test_deploy.py` checks that every frozen page, and the old URLs, are
served by the handlers in `app.yaml`, and that links on the old URLs work.

## Development

```bash
uv run pytest
```

The stats code is a port of the original; `tests/golden/` explains how it is
checked against the original Python 2 code.

Map data: © OpenStreetMap contributors. Country outlines: Natural Earth.
