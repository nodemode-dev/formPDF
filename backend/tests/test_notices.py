import importlib
import shutil
import sys
from pathlib import Path

import pytest

SETUP = Path(__file__).resolve().parents[2] / "setup"


@pytest.fixture(scope="module")
def notices():
    sys.path.insert(0, str(SETUP))
    try:
        yield importlib.import_module("notices")
    finally:
        sys.path.remove(str(SETUP))


def _copy(notices, tmp_path, monkeypatch, change):
    out = tmp_path / "THIRD-PARTY-NOTICES.txt"
    shutil.copy(notices.OUT, out)
    out.write_text(change(out.read_text(encoding="utf-8")), encoding="utf-8")
    monkeypatch.setattr(notices, "OUT", str(out))


def test_the_engine_serves_the_third_party_notices(client):
    res = client.get("/api/notices")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/plain")
    for line in ("runtime: python ", "runtime: pyinstaller ", "python: pypdf 5.9.0", "python: rapidocr 3.10.0", "data: liberation-fonts 2.1",
                 "npm: pdfjs-dist 6.3.289", "crate: tauri "):
        assert line in res.text


def test_missing_notices_are_reported_not_invented(client, tmp_path, monkeypatch):
    from app.core import config

    monkeypatch.setattr(config, "notices_path", lambda: tmp_path / "none.txt")
    assert client.get("/api/notices").status_code == 404


def test_the_notices_cover_everything_that_ships(notices):
    assert notices.check() == []


def test_a_pinned_package_left_out_is_named(notices, tmp_path, monkeypatch):
    _copy(notices, tmp_path, monkeypatch, lambda text: text.replace("python: pypdf 5.9.0", "python: pypdf 5.8.0"))
    problems = notices.check()
    assert "python pypdf 5.9.0 is pinned but the notices list 5.8.0" in problems


def test_a_window_package_that_changed_version_is_named_both_ways(notices, tmp_path, monkeypatch):
    _copy(notices, tmp_path, monkeypatch, lambda text: text.replace("npm: pdfjs-dist 6.3.289", "npm: pdfjs-dist 6.3.0"))
    problems = notices.check()
    assert "npm pdfjs-dist 6.3.289 ships but has no notice" in problems and "npm pdfjs-dist 6.3.0 has a notice but no longer ships" in problems


def test_a_font_licence_that_no_longer_matches_its_file_is_named(notices, tmp_path, monkeypatch):
    begin = "[[ begin file Liberation-OFL.txt ]]\n"
    _copy(notices, tmp_path, monkeypatch, lambda text: text.replace(begin, begin + "An extra line.\n"))
    assert "data liberation-fonts: the notice for backend/app/fonts/Liberation-OFL.txt differs from the file" in notices.check()


def test_a_missing_notices_file_fails_the_check(notices, tmp_path, monkeypatch):
    monkeypatch.setattr(notices, "OUT", str(tmp_path / "none.txt"))
    problems = notices.check()
    assert len(problems) == 1 and problems[0].endswith("none.txt is missing")


def test_written_sections_read_back_with_their_texts(notices):
    shared = "Permission is granted.\n"
    sections = [notices.Section("python", "a", "1.0", "MIT", "https://example.org/a", [("LICENSE", shared)]),
                notices.Section("crate", "b", "2.0", "MIT", "https://example.org/b", [("LICENSE-MIT", shared), ("NOTICE", "Own text.\n")]),
                notices.Section("data", "c", "3.0", "OFL-1.1", "https://example.org/c", [], "No file.")]
    back = {(s.kind, s.name): s for s in notices.parse(notices.render(sections))}
    assert back[("python", "a")].files == [("LICENSE", shared)]
    assert back[("crate", "b")].files == [("LICENSE-MIT", shared), ("NOTICE", "Own text.\n")]
    assert back[("data", "c")].note == "No file." and back[("data", "c")].licence == "OFL-1.1"


def test_a_package_that_ships_no_licence_file_carries_its_kept_text(notices):
    sigchld = next(s for s in notices._previous() if s.kind == "crate" and s.name == "sigchld")
    assert [name for name, _body in sigchld.files] == ["LICENSE", "SOURCE.txt"]
    assert "reconstructed from the SPDX MIT text" in sigchld.note


def test_a_kept_licence_text_left_out_of_the_notice_is_named(notices, tmp_path, monkeypatch):
    def strip(text):
        head = text.index("crate: sigchld 0.2.5\n")
        stop = text.index("\n\n", head)
        lines = text[head:stop].split("\n")[:3]
        return text[:head] + "\n".join(lines) + text[stop:]

    _copy(notices, tmp_path, monkeypatch, strip)
    assert "crate sigchld 0.2.5 has a kept licence text that the notice does not carry" in notices.check()
