"""deploy/app.yaml must serve every frozen page, and the 2008-era URLs, from deploy/www."""
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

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
    # As deployed: old URLs sit at other depths than the pages they serve.
    config.write_text("relative_urls = false\n" + config.read_text())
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


OLD_URLS = [
    ("/trip/101", "www/trip/101/index.html"),
    ("/trip/101/by/date", "www/trip/101/index.html"),
    ("/trip/101/by/tag/2", "www/trip/101/index.html"),
    ("/overview/year/2008", "www/overview/year/2008/index.html"),
    ("/overview", "www/overview/index.html"),
    ("/overview/tester", "www/overview/index.html"),
    ("/overview/tester/year/2008", "www/overview/year/2008/index.html"),
    ("/where/tester", "www/index.html"),
    ("/where/", "www/index.html"),
]


@pytest.mark.parametrize("old_url, page", OLD_URLS)
def test_2008_urls_reach_the_right_page(frozen, handlers, old_url, page):
    assert resolve(handlers, old_url) == page
    assert (frozen / page).is_file()


@pytest.mark.parametrize("old_url, page", OLD_URLS)
def test_links_on_2008_urls_resolve(frozen, handlers, old_url, page):
    html = (frozen / page).read_text()
    links = [urljoin(old_url, link) for link in re.findall(r'(?:href|src)="([^"#][^"]*)"', html)]
    internal = [urlsplit(link).path for link in links if not urlsplit(link).netloc]
    assert "/static/style/core.css" in internal
    for link in internal:
        served = resolve(handlers, link)
        assert served and (frozen / served).is_file(), f"{old_url} links to {link}, not served"


def test_unknown_paths_are_not_served(frozen, handlers):
    served = resolve(handlers, "/no/such/page/")
    assert served is None or not (frozen / served).exists()
