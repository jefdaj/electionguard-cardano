import uvicorn
from egc_app.server.app     import create_app
from egc_app.server.logging import setup_logging
from copy import deepcopy
from pathlib import Path

# TODO how long does this really take?
SHUTDOWN_TIMEOUT_SEC = 60

def run(dev_mode: bool, private_dir: str, **uvicorn_kwargs):
    # uvicorn's reload=True seems more trouble than it's worth...
    # if dev_mode:
        # uvicorn.run(
        #     "egc_app.server.app:create_app",
        #     factory=True,
        #     reload=True,
        #     workers=1,
        #     log_level="debug",
        # )
    # else:
    app_cfg = {}
    node_cfg = deepcopy(uvicorn_kwargs)
    node_cfg['dev_mode'] = dev_mode
    node_cfg['private_dir'] = Path(private_dir).absolute()
    setup_logging(
        log_file = node_cfg['private_dir'] / 'server.log',
        info_modules = (

            # These are all probably worth looking at again if/when we have mysterious
            # issues. But the rest of the time they're pretty noisy.
            'websockets',
            'urllib3',
            'ogmios',
            'asyncio',
            'aiohttp',
            'pycardano',
            'pycardano',

            # Same with some of our code.
            # 'egc.core',
            # 'egc.nodes',
            'egc_app.server',

        ),
        debug_modules = (

            # Turn up the logging on sections we're actively debugging though.
            'egc', # TODO how to target specific node types?
            'egc.core.records',
            # 'egc.nodes.device',
            'egc_app.server.routers.api.ballot',
            'egc_app.server.routers.api.spoiled',
            'egc_app.server.routers.api.tally',

        ),
    )
    app_cfg['node'] = node_cfg
    app = create_app(app_cfg)
    # None prevents uvicorn from overriding my log settings
    cfg = uvicorn.Config(
        app,
        log_config=None,
        timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SEC,
        **uvicorn_kwargs
    )
    server = uvicorn.Server(cfg)
    server.run()

if __name__ == "__main__":
    run()
