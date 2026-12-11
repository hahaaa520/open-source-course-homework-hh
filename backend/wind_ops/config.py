"""配置加载：密钥只从环境变量读取，配置文件不保存秘密。"""

from dataclasses import dataclass
from pathlib import Path
import os
import yaml


@dataclass(frozen=True)
class Settings:
    """保存服务配置；实例化后可传入测试数据库和模型替身。"""

    app_name: str
    environment: str
    database_url: str
    cors_origins: tuple[str, ...]
    model_enabled: bool
    model_base_url: str
    model_name: str
    model_api_key: str
    model_timeout_seconds: float


def load_settings(config_path: Path | None = None) -> Settings:
    """读取 YAML 与非敏感环境变量；环境变量只覆盖本次进程，不改写仓库配置。"""

    path = config_path or Path(__file__).resolve().parents[1] / "config.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    key_name = raw["model"]["api_key_env"]
    enabled_value = os.getenv("WIND_OPS_MODEL_ENABLED")
    return Settings(
        app_name=raw["app"]["name"],
        environment=raw["app"]["environment"],
        database_url=os.getenv("WIND_OPS_DATABASE_URL", raw["database"]["url"]),
        cors_origins=tuple(raw["cors"]["origins"]),
        model_enabled=raw["model"]["enabled"] if enabled_value is None else enabled_value.strip().lower() in {"1", "true", "yes", "on"},
        model_base_url=os.getenv("WIND_OPS_MODEL_BASE_URL", raw["model"]["base_url"]).rstrip("/"),
        model_name=os.getenv("WIND_OPS_MODEL_NAME", raw["model"]["model"]),
        model_api_key=os.getenv(key_name, ""),
        model_timeout_seconds=float(os.getenv("WIND_OPS_MODEL_TIMEOUT_SECONDS", raw["model"]["timeout_seconds"])),
    )
