from pathlib import Path

import pytest

from minilake.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    value = Settings.load(tmp_path / "lake")
    value.initialize()
    return value
