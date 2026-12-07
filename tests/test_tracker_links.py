import argparse
import json

from wheelgap import cli, notes, pypi
from wheelgap.check import Row, Status
from wheelgap.sources import Package, Source
from wheelgap.targets import Target


def _row(name: str = "numpy", version: str = "2.0.0", registry: str | None = None) -> tuple[Row, Source]:
    pkg = Package(name=name, version=version, registry=registry)
    pkg.found_on_pypi = True
    src = Source(label="requirements.txt", kind="requirements", packages=[pkg], pypi_only=(registry is None))
    t = Target(major=3, minor=12, freethreaded=False, platform="linux-x86_64")
    row = Row(package=pkg, results={t: Status.SOURCE})
    return row, src


def test_tracker_url_for_pypi_package_in_text_json_and_markdown(monkeypatch) -> None:
    monkeypatch.setattr(notes.cache, "load_tracker_packages", lambda url: None)
    saved: list[list[str]] = []
    monkeypatch.setattr(notes.cache, "save_tracker_packages", lambda url, names: saved.append(names))
    monkeypatch.setattr(pypi, "fetch_json", lambda url, **kwargs: ["numpy", "scipy"])

    tracked = notes.load_packages()
    assert tracked == frozenset({"numpy", "scipy"})
    assert saved == [["numpy", "scipy"]]

    row, src = _row("numpy")
    url = notes.tracker_url(row.package, src, tracked)
    assert url == "https://wheelgap.github.io/tracker/p/numpy/"
    tracker_urls = {id(row.package): url}
    targets = list(row.results)

    table_lines = cli.render_table([row], targets, cli.Style(False), tracker_urls=tracker_urls)
    assert any(url in ln for ln in table_lines)

    explain_lines = cli.render_explain([row], targets, cli.Style(False), tracker_urls=tracker_urls)
    assert f"  tracker: {url}" in explain_lines

    doc = json.loads(cli.report_json([row], targets, ["requirements.txt"], [], [], False, tracker_urls=tracker_urls))
    assert doc["packages"][0]["tracker_url"] == url

    args = argparse.Namespace(all=False, explain=False, suggest=False)
    md_lines = cli.render_markdown(
        [row], targets, ["requirements.txt"], [], [], args, None, tracker_urls=tracker_urls
    )
    assert f"[numpy]({url})" in "\n".join(md_lines)


def test_tracker_url_omitted_for_private_and_unlisted_and_fetch_failure(monkeypatch) -> None:
    row_priv, src_priv = _row("corp-pkg", registry="https://private.example/simple")
    assert notes.tracker_url(row_priv.package, src_priv, frozenset({"corp-pkg"})) is None

    row_pypi, src_pypi = _row("unknown-pkg")
    assert notes.tracker_url(row_pypi.package, src_pypi, frozenset({"numpy"})) is None

    monkeypatch.setattr(notes.cache, "load_tracker_packages", lambda url: None)
    monkeypatch.setattr(pypi, "fetch_json", lambda url, **kwargs: (_ for _ in ()).throw(OSError("offline")))
    assert notes.load_packages() == frozenset()
