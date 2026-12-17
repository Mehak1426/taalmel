import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from analysis_fixtures import load  # noqa: E402


@pytest.fixture(scope="session")
def manifest():
    return load("manifest.json")


@pytest.fixture(scope="session")
def reference():
    return load("reference.pose.json")


@pytest.fixture(scope="session")
def timing(manifest):
    return dict(manifest["timing"])


@pytest.fixture(scope="session")
def library():
    from taalmel_analysis.library import load_library

    return load_library(ROOT / "library" / "moves")


@pytest.fixture(scope="session")
def results(reference, timing):
    """Run the real engine once per rehearsal fixture (shared across tests)."""
    from taalmel_analysis.compare import analyze

    names = ["rehearsal_correct", "rehearsal_late", "rehearsal_wrong_arm", "rehearsal_mirrored",
             "rehearsal_low_visibility"]
    return {n: analyze(reference, load(f"{n}.pose.json"), timing) for n in names}
