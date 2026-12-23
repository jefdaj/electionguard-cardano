import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def tally() -> None:
    "Decrypt the final election tally."


@tally.command(roles=['admin'])
def create():
    asyncio.run(Client().tally_create())


@tally.command(roles=['guardian'])
def announce_share():
    asyncio.run(Client().tally_share())


@tally.command(roles=['admin'])
def combine_shares():
    asyncio.run(Client().tally_combine())


# TODO what was this for?
# @tally.command(roles=['admin'])
# def announce():
#     raise NotImplementedError
