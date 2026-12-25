import click
from egc_app.cli.utils import RoleAwareGroup
from pathlib import Path
from egc_app.cli.utils import *
from electionguard import CeremonyDetails
import electionguard as eg
from egc_app.client import Client


# TODO do we need a ceremony show/save option to get the settings from the server?

@click.group(cls=RoleAwareGroup)
def ceremony() -> None:
    "Perform the guardian key ceremony."

@ceremony.command(roles=['admin'])
@multi_load('ceremony', eg.CeremonyDetails, ['json'])
@click.pass_context
def create(
    ctx,
    ceremony: eg.CeremonyDetails,
):
    """Announce key ceremony details.
    This is provisional based on the electionguard_gui key_ceremony_service.py.
    I'm not sure whether it's the right approach yet.
    The json input is mainly for scripted testing; later there should be
    explicit inline options for each part of the config.
    """
    asyncio.run(Client(port=ctx.obj['port']).ceremony_create(ceremony=ceremony))

@ceremony.command()
@click.pass_context
def show(ctx):
    """Print your current ceremony details as JSON.
    Use jq to access fields if needed.
    For example:
    MY_N_GUARDIANS=$(egc ceremony show | jq -r '.number_of_guardians')
    """
    # TODO encode/decode schema?
    ceremony = asyncio.run(Client(port=ctx.obj['port']).ceremony())
    click.echo(json.dumps(ceremony))

@ceremony.command(roles=['guardian'])
@click.pass_context
def round1(ctx):
    "Ceremony round 1: generate a guardian keypair and post the pubkey."
    asyncio.run(Client(port=ctx.obj['port']).ceremony_round1())

@ceremony.command(roles=['guardian'])
@click.pass_context
def round2(ctx):
    "Ceremony round 2: secret share private key."
    asyncio.run(Client(port=ctx.obj['port']).ceremony_round2())

@ceremony.command(roles=['guardian'])
@click.pass_context
def round3(ctx):
    "Ceremony round 3: confirm backups."
    asyncio.run(Client(port=ctx.obj['port']).ceremony_round3())

@ceremony.command(roles=['admin'])
@click.pass_context
def finalize(ctx):
    "Finalize ceremony: publish joint key."
    asyncio.run(Client(port=ctx.obj['port']).ceremony_finalize())
