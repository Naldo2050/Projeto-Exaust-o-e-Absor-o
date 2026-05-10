from __future__ import annotations

import logging
import uuid

import pytest


@pytest.fixture()
def logger_factory(tmp_path, monkeypatch):
    import utils.logger as module

    monkeypatch.setattr(module, "LOGS_DIR", str(tmp_path))
    created = []

    def make_logger(prefix: str = "test") -> logging.Logger:
        logger = module.setup_logger(f"{prefix}_{uuid.uuid4().hex}")
        created.append(logger)
        return logger

    yield make_logger

    for logger in created:
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)


class TestLogger:
    def test_returns_logger_instance(self, logger_factory):
        logger = logger_factory()
        assert isinstance(logger, logging.Logger)

    def test_logger_uses_requested_name(self, logger_factory):
        logger = logger_factory("custom")
        assert logger.name.startswith("custom_")

    def test_logger_has_file_and_console_handlers(self, logger_factory):
        logger = logger_factory()
        assert len(logger.handlers) >= 2
        assert any(isinstance(handler, logging.FileHandler) for handler in logger.handlers)
        assert any(isinstance(handler, logging.StreamHandler) for handler in logger.handlers)

    def test_repeated_setup_reuses_existing_logger(self, tmp_path, monkeypatch):
        import utils.logger as module

        monkeypatch.setattr(module, "LOGS_DIR", str(tmp_path))
        name = f"repeat_{uuid.uuid4().hex}"
        first = module.setup_logger(name)
        second = module.setup_logger(name)

        try:
            assert first is second
            assert len(second.handlers) == len(first.handlers)
        finally:
            for handler in list(first.handlers):
                handler.close()
                first.removeHandler(handler)
