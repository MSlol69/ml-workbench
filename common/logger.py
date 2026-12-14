import logging

LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | "
    "%(name)s | %(message)s"
)


def configure_logging(level: int = logging.INFO) -> None:
    """Set up the application's default log format and severity threshold.

    Args:
        level: Minimum severity for the root logger.
    """
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
    )


def get_logger(name: str) -> logging.Logger:
    """Get the named logger for a module or component.

    Args:
        name: Logger name, typically the module's qualified name.

    Returns:
        The shared logger registered under that name.
    """
    return logging.getLogger(name)