"""Configuração local de caminhos e execução."""

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml
from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@dataclass(frozen=True)
class Settings:
    bronze: Path
    silver: Path
    gold: Path
    geo: Path
    log_level: str

    def new_run_dir(self) -> Path:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        return self.gold / "runs" / stamp


def load_settings(project_root: Path = PROJECT_ROOT) -> Settings:
    """Resolve variáveis do processo, .env e YAML, nessa ordem."""
    project_root = project_root.resolve()
    overrides = dotenv_values(project_root / ".env", interpolate=False) | dict(os.environ)

    def resolve_path(value: str) -> Path:
        return (project_root / Path(value).expanduser()).resolve()

    config_file = resolve_path(overrides.get("TSE_CONFIG") or "configs/settings.yaml")
    try:
        config = yaml.safe_load(config_file.read_text(encoding="utf-8-sig"))
        paths = config["paths"]
        default_level = config["logging"]["level"]
        selected = {
            layer: overrides.get(variable) or paths[layer]
            for layer, variable in {
                "bronze": "TSE_RAW_DIR",
                "silver": "TSE_SILVER_DIR",
                "gold": "TSE_DATA_DIR",
                "geo": "TSE_GEO_DIR",
            }.items()
        }
        if any(not isinstance(value, str) or not value.strip() for value in selected.values()):
            raise ValueError("cada caminho deve ser um texto não vazio")
        level = overrides.get("TSE_LOG_LEVEL") or default_level
        if not isinstance(level, str) or level.upper() not in LOG_LEVELS:
            raise ValueError("nível de log inválido")
    except (KeyError, TypeError, ValueError, OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Configuração inválida em {config_file}: {exc}") from exc

    return Settings(
        **{layer: resolve_path(value) for layer, value in selected.items()}, log_level=level.upper()
    )
