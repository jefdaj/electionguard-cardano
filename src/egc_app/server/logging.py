import os
from pathlib import Path
import logging.config

def setup_logging(
    log_file: Path | str = None,
    info_modules:  tuple[str, ...] = (),
    debug_modules: tuple[str, ...] = (),
) -> None:

    if log_file is None:
        log_file = 'server.log'
    log_file = Path(log_file)

    module_loggers = {
        "uvicorn":        {"handlers": ["file"], "level": "INFO", "propagate": False},
        "uvicorn.error":  {"handlers": ["file"], "level": "INFO", "propagate": False},
        "uvicorn.access": {"handlers": ["file"], "level": "INFO", "propagate": False},
    }

    # dotted module names, e.g. "egc.core.node"
    module_loggers.update({
        name: {"level": "DEBUG"}  # no handlers: propagates to root
        for name in debug_modules
    })
    module_loggers.update({
        name: {"level": "INFO"}
        for name in info_modules
    })

    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"default": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
        "handlers": {
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_file),
                "maxBytes": 100_000_000, # TODO too big? it just rotates at this point, no info lost
                "backupCount": 5,
                "formatter": "default",
            }
        },
        "root": {"level": "INFO", "handlers": ["file"]},
        "loggers": module_loggers,
    })
