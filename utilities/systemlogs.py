from collections import deque
import logging
from pathlib import Path


LOG_FILE = Path(__file__).resolve().parents[1] / "system-events.log"

_logger = logging.getLogger("myecs.system")
_logger.setLevel(logging.INFO)
_logger.propagate = False

if not _logger.handlers:
    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    _logger.addHandler(handler)


def log_event(message: str, *, level: int = logging.INFO) -> None:
    _logger.log(level, message)


def get_recent_events(limit: int = 50) -> list[str]:
    if limit <= 0:
        return []

    try:
        with LOG_FILE.open(encoding="utf-8") as log_file:
            return [line.rstrip("\n") for line in deque(log_file, maxlen=limit)]
    except FileNotFoundError:
        return []
