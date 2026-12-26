import click
import asyncio
import json
import uvicorn
from egc_app.client import Client
from egc_app.cli.utils import RoleAwareGroup
from egc_app.server.run import run as run_server

@click.group(cls=RoleAwareGroup)
def node() -> None:
    "Start, stop, await, check status of your node."

@node.command()
@click.option("--host", default="127.0.0.1") # TODO EGC_SERVER_HOST on root cli group? 0.0.0.0?
@click.option("--dev-mode", is_flag=True, default=False)
@click.option("--private-dir", type=click.STRING, required=True) # TODO click.PATH?
@click.pass_context
def run(ctx, host, dev_mode, private_dir):
    "Run the EGC node (API server)."
    kwargs = locals()
    kwargs['port'] = ctx.obj['port']
    del kwargs['ctx']
    run_server(**kwargs)

# TODO pick: egc node config (here)? or egc config node?
# @node.command()
# def config():
#     "Get the current node config."
#     resp = asyncio.run(Client(ctx.obj['port']).config())
#     click.echo(json.dumps(resp, indent=2))

@node.command()
@click.pass_context
def status(ctx):
    "Is the node OK?"
    # TODO add Kubo + Ogmios status too
    resp = asyncio.run(Client(ctx.obj['port']).node_status())
    click.echo(resp)

@node.command(name="await")
@click.pass_context
def await_(ctx):
    """Wait until the node is stable.

    Only waits for the IPFS (Kubo) node so far.
    """
    # TODO add Ogmios too
    asyncio.run(Client(ctx.obj['port']).node_await())
    # click.echo(resp)

@node.command()
@click.pass_context
def stop(ctx):
    "Stop the node gracefully."
    resp = asyncio.run(Client(ctx.obj['port']).node_stop())
    click.echo(resp['message'])
