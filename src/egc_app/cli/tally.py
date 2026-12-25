import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def tally() -> None:
    "Decrypt the final election tally."


@tally.command(roles=['admin'])
@click.pass_context
def create(ctx):
    asyncio.run(Client(ctx.obj['port']).tally_create())


@tally.command(roles=['guardian'])
@click.pass_context
def announce_share(ctx):
    asyncio.run(Client(ctx.obj['port']).tally_share())


@tally.command(roles=['admin'])
@click.pass_context
def combine_shares(ctx):
    asyncio.run(Client(ctx.obj['port']).tally_combine())


# TODO what was this for?
# @tally.command(roles=['admin'])
# def announce():
#     raise NotImplementedError
