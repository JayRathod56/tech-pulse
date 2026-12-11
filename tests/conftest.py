import os
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_html():
    def _load(name: str) -> str:
        return (FIXTURES / name).read_text(encoding="utf-8")
    return _load


def pytest_collection_modifyitems(config, items):
    if os.environ.get("TECH_PULSE_OFFLINE") == "1":
        skip = pytest.mark.skip(reason="TECH_PULSE_OFFLINE=1 set; skipping live network tests")
        for item in items:
            if "network" in item.keywords:
                item.add_marker(skip)
