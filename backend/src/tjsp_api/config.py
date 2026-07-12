from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    cors_origins: tuple[str, ...]

    @classmethod
    def from_environment(cls) -> "Settings":
        origins = os.getenv("TJSP_CORS_ORIGINS", "http://localhost:5173")
        return cls(
            database_path=Path(os.getenv("TJSP_DB_PATH", "data/tjsp.duckdb")),
            cors_origins=tuple(value.strip() for value in origins.split(",") if value.strip()),
        )
