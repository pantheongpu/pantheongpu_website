"""A Pantest release (tag pantest-v*) in this repository must not change anything Pantheon shows or checks."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from website_utils import sync_version_strings
from website_utils.latest_release import latest_pantheon_version
from website_utils.update_release_page import build_page

ROOT = Path(__file__).resolve().parents[1]


def release(tag, name, date):
    return {"tag_name": tag, "name": name, "published_at": date, "body": "notes",
            "assets": [{"name": f"{name.split()[0].lower()}.zip", "size": 10}]}


PANTHEON = [release("v1.2.6", "Pantheon v1.2.6", "2026-12-14T00:00:00Z"),
            release("v1.2.5", "Pantheon v1.2.5", "2026-11-14T00:00:00Z")]
PANTEST = release("pantest-v0.1.7", "Pantest 0.1.7", "2027-01-05T00:00:00Z")   # newer than every Pantheon release


def test_release_page_ignores_a_newer_pantest_release(tmp_path):
    page = build_page(PANTHEON[0], tmp_path, "o/r", [PANTEST] + PANTHEON)

    assert page == build_page(PANTHEON[0], tmp_path, "o/r", PANTHEON)
    assert "pantest" not in page.lower()
    assert "## Pantheon v1.2.6 (Latest)" in page
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "release.md").write_text(page, encoding="utf-8")
    assert sync_version_strings.latest_release_version(tmp_path) == "1.2.6"


def test_release_page_is_not_generated_for_a_pantest_release(tmp_path):
    with pytest.raises(SystemExit):
        build_page(PANTEST, tmp_path, "o/r", [PANTEST] + PANTHEON)


def test_latest_pantheon_version_ignores_other_programs_drafts_and_prereleases():
    others = [PANTEST, {"tag_name": "v9.0.0", "draft": True}, {"tag_name": "v8.0.0", "prerelease": True},
              {"tag_name": "v1.2.10-rc1"}]

    assert latest_pantheon_version(others + PANTHEON) == "1.2.6"
    assert latest_pantheon_version(PANTHEON + [{"tag_name": "v1.2.10"}]) == "1.2.10"
    assert latest_pantheon_version([PANTEST]) is None


def test_latest_release_script_reads_the_api_list_from_stdin():
    script = ROOT / "website_utils" / "latest_release.py"
    done = subprocess.run([sys.executable, str(script)], input=json.dumps([PANTEST] + PANTHEON),
                          capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (0, "1.2.6\n")
    assert subprocess.run([sys.executable, str(script)], input=json.dumps([PANTEST]),
                          capture_output=True, text=True).returncode == 1


def test_nothing_points_at_the_repository_wide_latest_release():
    for path in ("overrides/main.html", "mkdocs.yml", "docs/index.md", "docs/getting-started.md", "README.md"):
        assert "pantheongpu_website/releases/latest" not in (ROOT / path).read_text(encoding="utf-8"), path


def test_pantest_pages_have_no_unfilled_placeholders():
    for page in sorted((ROOT / "docs" / "pantest").glob("*.md")):
        text = page.read_text(encoding="utf-8")
        for marker in ("PENDING", "PLACEHOLDER", "@SETUP@", "@ZIP@", "do not exist yet"):
            assert marker not in text, f"{page.name}: {marker}"
