import click
from egc_app.cli.utils import RoleAwareGroup
from pathlib import Path
from egc_app.cli.utils import *
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def device() -> None:
    "Ballot encryption device commands. Only 'announce' (create + post) for now."


@device.command(roles=['device'])
@click.pass_context
def announce(ctx):
    """Announce encryption device details. As far as I can tell there aren't
    any relevant details to decide yet, so there's no need for a schema.
    """
    asyncio.run(Client(ctx.obj['port']).device_announce())
