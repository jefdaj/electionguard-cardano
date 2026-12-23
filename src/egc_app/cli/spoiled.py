import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def spoiled() -> None:
    "Decrypt spoiled ballots."


@spoiled.command(roles=['guardian'])
def announce_shares():
    asyncio.run(Client().spoiled_shares())


@spoiled.command(roles=['admin'])
def combine_shares():
    asyncio.run(Client().spoiled_combine())


@spoiled.command(roles=['verifier', 'observer'])
def decrypt_by_nonce():
    raise NotImplementedError
