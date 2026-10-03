"""deploy/app.yaml must serve every frozen page, and the 2008-era URLs, from deploy/www."""
import re
from pathlib import Path

import pytest
import yaml

APP_YAML = Path(__file__).parent.parent / "deploy" / "app.yaml"


def resolve(handlers, url):
    """Mimic App Engine static handlers: first full regex match wins.

    Returns the file path (relative to app.yaml's directory) that would be
    served, or None. A file is only served if it also matches `upload`.
    """
    for handler in handlers:
        match = re.fullmatch(handler["url"], url)
        if not match:
            continue
        path = match.expand(handler["static_files"]) if "static_files" in handler else None
        if path is None:
            return None
        return path if re.fullmatch(handler["upload"], path) else None
    return None


@pytest.fixture
def frozen(tmp_path):
    from helpers import TODAY, write_config
    from snaptrip import create_app
    config = write_config(tmp_path)
    app = create_app(config, today=TODAY)
    assert app.test_cli_runner().invoke(args=["freeze"]).exit_code == 0
    # Lay the build out as it is deployed: app.yaml beside www/.
    deploy = tmp_path / "deploy"
    deploy.mkdir()
    (deploy / "www").symlink_to(tmp_path / "build")
    return deploy


@pytest.fixture
def handlers():
    config = yaml.safe_load(APP_YAML.read_text())
    assert config["runtime"].startswith("python3")
    return config["handlers"]


def page_urls(deploy):
    www = deploy / "www"
    for path in www.rglob("*"):
        if path.is_file():
            relative = path.relative_to(www).as_posix()
            yield "/" + relative
            if relative.endswith("index.html"):
                yield "/" + relative[: -len("index.html")]


def test_every_frozen_file_and_folder_is_served(frozen, handlers):
    urls = list(page_urls(frozen))
    assert "/" in urls and "/trip/101/" in urls and "/static/style/core.css" in urls
    for url in urls:
        served = resolve(handlers, url)
        assert served is not None, f"{url} is not served"
        assert (frozen / served).is_file(), f"{url} -> {served} does not exist"


@pytest.mark.parametrize("old_url, page", [
    ("/trip/101", "www/trip/101/index.html"),
    ("/trip/101/by/date", "www/trip/101/index.html"),
    ("/trip/101/by/tag/2", "www/trip/101/index.html"),
    ("/overview/year/2008", "www/overview/year/2008/index.html"),
    ("/overview/tester", "www/overview/index.html"),
    ("/overview/tester/year/2008", "www/overview/year/2008/index.html"),
    ("/where/tester", "www/index.html"),
])
def test_2008_urls_reach_the_right_page(frozen, handlers, old_url, page):
    assert resolve(handlers, old_url) == page
    assert (frozen / page).is_file()


def test_unknown_paths_are_not_served(frozen, handlers):
    served = resolve(handlers, "/no/such/page/")
    assert served is None or not (frozen / served).exists()
