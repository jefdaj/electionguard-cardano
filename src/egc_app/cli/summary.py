import json
import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client


# TODO rename summary -> verify/verification?


@click.group(cls=RoleAwareGroup)
def summary() -> None:
    "Show a summary of the election so far as JSON or post it on chain."


@summary.command(roles=['admin', 'device', 'guardian', 'verifier'])
def show():
    """Print your current summary as JSON.
    Use jq to access fields if needed.
    Examples:

    \b
        MY_PORT=$(egc config show | jq -r '.node.port')
        MY_PRIV_DIR="$(egc config show | jq -r '.node.private_dir')"
    """
    summary = asyncio.run(Client().summary_show())
    click.echo(json.dumps(summary))


@summary.command(roles=['admin', 'device', 'guardian', 'verifier'])
def post():
    "Create and post your current summary on chain."
    asyncio.run(Client().summary_post())
