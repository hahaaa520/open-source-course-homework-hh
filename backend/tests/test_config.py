"""配置覆盖测试：确保真实模型只在当前进程显式启用，不把秘密写入 YAML。"""

from wind_ops.config import load_settings


def test_model_environment_overrides(monkeypatch, tmp_path):
    """用临时 YAML 验证模型开关、地址、名称和数据库都能按进程覆盖。"""

    config = tmp_path / "config.yaml"
    config.write_text(
        """app: {name: 测试, environment: test}
cors: {origins: []}
database: {url: sqlite:///./default.db}
model:
  enabled: false
  base_url: http://127.0.0.1:11434/v1
  model: default-model
  api_key_env: WIND_OPS_MODEL_API_KEY
  timeout_seconds: 20
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("WIND_OPS_MODEL_ENABLED", "true")
    monkeypatch.setenv("WIND_OPS_MODEL_BASE_URL", "http://localhost:11434/v1/")
    monkeypatch.setenv("WIND_OPS_MODEL_NAME", "test-model")
    monkeypatch.setenv("WIND_OPS_MODEL_TIMEOUT_SECONDS", "90")
    monkeypatch.setenv("WIND_OPS_DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("WIND_OPS_MODEL_API_KEY", "not-written-to-yaml")
    settings = load_settings(config)
    assert settings.model_enabled is True
    assert settings.model_base_url == "http://localhost:11434/v1"
    assert settings.model_name == "test-model"
    assert settings.model_timeout_seconds == 90
    assert settings.database_url == "sqlite:///:memory:"
    assert "not-written-to-yaml" not in config.read_text(encoding="utf-8")


def test_model_disabled_by_default_without_override(monkeypatch, tmp_path):
    """未显式覆盖时沿用 YAML 的安全默认值，避免启动即依赖外部模型。"""

    config = tmp_path / "config.yaml"
    config.write_text(
        """app: {name: 测试, environment: test}
cors: {origins: []}
database: {url: sqlite:///./default.db}
model:
  enabled: false
  base_url: http://127.0.0.1:11434/v1
  model: default-model
  api_key_env: WIND_OPS_MODEL_API_KEY
  timeout_seconds: 20
""",
        encoding="utf-8",
    )
    monkeypatch.delenv("WIND_OPS_MODEL_ENABLED", raising=False)
    assert load_settings(config).model_enabled is False
