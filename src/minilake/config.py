"""Runtime settings and filesystem layout."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    home: Path

    @classmethod
    def load(cls, home: Path | None = None) -> Settings:
        configured = home or Path(os.getenv("MINILAKE_HOME", "minilake-data"))
        return cls(home=configured.expanduser().resolve())

    @property
    def bronze(self) -> Path:
        return self.home / "bronze"

    @property
    def silver(self) -> Path:
        return self.home / "silver"

    @property
    def gold(self) -> Path:
        return self.home / "gold"

    @property
    def quarantine(self) -> Path:
        return self.home / "quarantine"

    @property
    def catalog(self) -> Path:
        return self.home / "catalog" / "minilake.db"

    @property
    def logs(self) -> Path:
        return self.home / "logs"

    def initialize(self) -> None:
        for directory in (
            self.bronze,
            self.silver,
            self.gold,
            self.quarantine,
            self.catalog.parent,
            self.logs,
        ):
            directory.mkdir(parents=True, exist_ok=True)
