import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest


@pytest.fixture(scope="session")
def kodi():
    import kodi as k

    k.use_skin("skin.swift.fusion")
    yield k
    if os.environ.get("FUSION_RESTORE") == "1":
        k.use_skin("skin.estuary")
