import logging
from logging.handlers import RotatingFileHandler

import pytest

from kdeconnect_deck.log import setup_logging, tail


@pytest.fixture(autouse=True)
def _clean_logger():
    yield
    logger = logging.getLogger("kdeconnect_deck")
    for h in list(logger.handlers):
        if isinstance(h, RotatingFileHandler):
            logger.removeHandler(h)
            h.close()


def _ours(logger):
    return [h for h in logger.handlers if isinstance(h, RotatingFileHandler)]


def test_log_appends_across_setups(tmp_path):
    logger = setup_logging(tmp_path)
    assert logger.name == "kdeconnect_deck"
    logger.info("first")
    for h in _ours(logger):
        h.close()
        logger.removeHandler(h)
    logger = setup_logging(tmp_path)  # a plugin reload
    logger.warning("second")
    lines = (tmp_path / "plugin.log").read_text().splitlines()
    assert lines[0].endswith(" INFO first") and lines[1].endswith(" WARNING second")
    assert lines[0][:4].isdigit()  # timestamped


def test_setup_is_idempotent(tmp_path):
    logger = setup_logging(tmp_path)
    assert setup_logging(tmp_path) is logger
    assert len(_ours(logger)) == 1
    logger.info("once")
    assert (tmp_path / "plugin.log").read_text().count("once") == 1
    h = _ours(logger)[0]
    assert h.maxBytes == 1_000_000 and h.backupCount == 1


def test_setup_other_dir_replaces_handler(tmp_path):
    setup_logging(tmp_path / "a")
    logger = setup_logging(tmp_path / "b")
    assert len(_ours(logger)) == 1
    logger.info("x")
    assert (tmp_path / "b" / "plugin.log").read_text().strip().endswith("x")


def test_tail_last_lines(tmp_path):
    path = tmp_path / "plugin.log"
    path.write_text("".join("line %d\n" % i for i in range(500)))
    assert tail(path) == ["line %d" % i for i in range(300, 500)]
    assert tail(path, 3) == ["line 497", "line 498", "line 499"]
    assert tail(path, 0) == []
    assert tail(tmp_path / "missing.log") == []
