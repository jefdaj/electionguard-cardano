import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def spoiled() -> None:
    "Decrypt spoiled ballots."


@spoiled.command(roles=['guardian'])
@click.pass_context
def announce_shares(ctx):
    asyncio.run(Client(ctx.obj['port']).spoiled_shares())


@spoiled.command(roles=['admin'])
@click.pass_context
def combine_shares(ctx):
    asyncio.run(Client(ctx.obj['port']).spoiled_combine())


@spoiled.command(roles=['verifier', 'observer'])
@click.pass_context
def decrypt_by_nonce(ctx):
    raise NotImplementedError
