import os
import logging.config

def setup_logging(log_file=None):

    if log_file is None:
        log_file = 'server.log'

    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"default": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
        "handlers": {
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": log_file,
                "maxBytes": 100_000_000, # TODO too big? it just rotates at this point, no info lost
                "backupCount": 5,
                "formatter": "default",
            }
        },
        "root": {"level": "INFO", "handlers": ["file"]},
        "loggers": {
            "uvicorn":        {"handlers": ["file"], "level": "INFO", "propagate": False},
            "uvicorn.error":  {"handlers": ["file"], "level": "INFO", "propagate": False},
            "uvicorn.access": {"handlers": ["file"], "level": "INFO", "propagate": False},
        },
    })

    # TODO put all these in dictconfig above?

    # These are all probably worth looking at again if/when we have mysterious
    # issues. But the rest of the time they're pretty noisy.
    logging.getLogger('websockets').setLevel(logging.INFO)
    logging.getLogger('urllib3').setLevel(logging.INFO)
    logging.getLogger('ogmios').setLevel(logging.INFO)
    logging.getLogger('asyncio').setLevel(logging.INFO)
    logging.getLogger('aiohttp').setLevel(logging.INFO)
    logging.getLogger('pycardano').handlers.clear()
    logging.getLogger('pycardano').setLevel(logging.INFO)

    # Same with some of our code.
    logging.getLogger('egc.core').setLevel(logging.INFO)
    logging.getLogger('egc.nodes').setLevel(logging.INFO)
    logging.getLogger('egc_app.server').setLevel(logging.INFO)

    # Turn up the logging on sections we're actively debugging though.
    logging.getLogger('egc.core.records.paths').setLevel(logging.DEBUG)
    logging.getLogger('egc.nodes.device').setLevel(logging.DEBUG)
    logging.getLogger('egc_app.server.routers.api.ballot').setLevel(logging.DEBUG)
    logging.getLogger('egc_app.server.routers.api.ballot').setLevel(logging.DEBUG)
