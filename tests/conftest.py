"""Pytest bootstrap — mock DB/settings before app imports."""

import sys
from unittest.mock import MagicMock

# Third-party deps that may be missing in a minimal test env
for mod in (
    "prometheus_client",
    "redis",
    "aiomysql",
    "pymysql",
    "pythonjsonlogger",
    "pythonjsonlogger.jsonlogger",
    "loguru",
):
    sys.modules.setdefault(mod, MagicMock())

# Settings required by app.core.database
_mock_settings = MagicMock()
_mock_settings.db_username = "test"
_mock_settings.db_password = "test"
_mock_settings.db_host = "localhost"
_mock_settings.db_port = 3306
_mock_settings.db_database = "test"
_mock_settings.db_pool_size = 1
_mock_settings.db_pool_max_overflow = 0
_mock_settings.db_pool_timeout_seconds = 5
_mock_settings.db_pool_recycle_seconds = 1800
_mock_settings.log_level = "INFO"

_settings_mod = MagicMock()
_settings_mod.settings = _mock_settings
sys.modules["app.config.settings"] = _settings_mod

# Prevent real MySQL engine creation
_db_mod = MagicMock()
_db_mod.engine = MagicMock()
_db_mod.get_db_session = MagicMock()
sys.modules["app.core.database"] = _db_mod

# Lightweight logger
_log_mod = MagicMock()
_log_mod.logger = MagicMock()
sys.modules["app.config.logging_config"] = _log_mod
