import logging
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOGGER_NAME = "support_tickets"
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def setup_logging() -> logging.Logger:
    """Configure the application logger once; log file defaults to logs/application.log."""
    logger = logging.getLogger(LOGGER_NAME)
    if getattr(logger, "_configured", False):
        return logger

    log_file = Path(os.getenv("LOG_FILE", BASE_DIR / "logs" / "application.log"))
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(LOG_FORMAT)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger._configured = True
    return logger
