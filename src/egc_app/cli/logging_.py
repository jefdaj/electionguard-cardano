import logging.config
from pathlib import Path


def _default_log_path():
    # TODO how to pass this in properly?
    container_log_path = Path('/data/private/cli.log')
    if container_log_path.parent.exists():
        return container_log_path
    else:
        return Path('cli.log')


def setup_logging(
    log_file: Path | str = _default_log_path(),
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
                "maxBytes": 900_000_000, # TODO too big? it just rotates at this point, no info lost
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
