import logging.config
from pathlib import Path


def setup_logging(
    log_file: Path | str = "cli.log",
    verbose: bool = False,
    debug_modules: tuple[str, ...] = (),
) -> None:
    log_file = Path(log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # dotted module names, e.g. "egc.core.node"
    module_loggers = {
        name: {"level": "DEBUG"}  # no handlers: propagates to root
        for name in debug_modules
    }

    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False, # TODO true?
        "formatters": {
            "default": {
                "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
            },
        },
        "handlers": {
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_file),
                "encoding": "utf-8",
                "maxBytes": 100_000_000, # TODO too big?
                "backupCount": 5,
                "formatter": "default",
            },
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "level": "DEBUG" if verbose else "WARNING",
            },
        },
        "root": {"level": "INFO", "handlers": ["file", "console"]},
        "loggers": module_loggers,
    })
