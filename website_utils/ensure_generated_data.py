"""Make sure the files generate_web_data.py writes exist and are not older than what they are built from.

docs/assets/web_data.json, gpu_history.json, unsupported_workloads.json and fault_ledger.json are build output: they are not committed.
CI, the deploy workflow and the release mirror generate them before they test or build. Anyone running pytest or
mkdocs by hand needs them too, so the test suite calls ensure_generated_data() when it starts and regenerates
only what is missing or stale. ``python website_utils/ensure_generated_data.py`` does the same from a shell.

It does not touch docs/methodology.md: the toolkit-coverage block in that page is generated in place and committed, so
rewriting it as a side effect of running the tests would dirty the working tree. generate_web_data.py updates it.
"""

import contextlib
import io
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "docs" / "assets"
GENERATED_FILES = (
    ASSETS_DIR / "web_data.json",
    ASSETS_DIR / "gpu_history.json",
    ASSETS_DIR / "unsupported_workloads.json",
    ASSETS_DIR / "fault_ledger.json",
)


def newest_input_mtime(root=ROOT_DIR):
    """The latest modification time among everything the generated files are built from."""
    root = Path(root)
    newest = 0.0
    for pattern in ("database/**/*.json", "faults/**/*.json", "website_utils/*.py", "website_utils/*.json"):
        for path in root.glob(pattern):
            try:
                newest = max(newest, path.stat().st_mtime)
            except OSError:
                continue
    return newest


def stale_outputs(root=ROOT_DIR, outputs=GENERATED_FILES):
    """The generated files that are missing, or older than the newest report or generator source."""
    newest = newest_input_mtime(root)
    stale = []
    for path in outputs:
        try:
            if path.stat().st_mtime < newest:
                stale.append(path)
        except OSError:
            stale.append(path)
    return stale


def ensure_generated_data(root=ROOT_DIR, outputs=GENERATED_FILES, generate=None):
    """Regenerate the assets when any is missing or stale. Returns True when it ran the generator."""
    if not stale_outputs(root, outputs):
        return False
    if generate is None:
        from website_utils.generate_web_data import main as generate_web_data
        generate = generate_web_data
    # The generator prints one line per card and workload, thousands of them; a test run does not need that.
    with contextlib.redirect_stdout(io.StringIO()):
        generate()
    return True


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT_DIR))
    print("[Generate] Regenerated the assets." if ensure_generated_data() else "[Generate] The assets are current.")
