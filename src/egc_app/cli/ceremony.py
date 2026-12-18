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
def create(
    ceremony: eg.CeremonyDetails,
):
    """Announce key ceremony details.
    This is provisional based on the electionguard_gui key_ceremony_service.py.
    I'm not sure whether it's the right approach yet.
    The json input is mainly for scripted testing; later there should be
    explicit inline options for each part of the config.
    """
    asyncio.run(Client().ceremony_create(ceremony=ceremony))

@ceremony.command()
def show():
    """Print your current ceremony details as JSON.
    Use jq to access fields if needed.
    For example:
    MY_N_GUARDIANS=$(egc ceremony show | jq -r '.number_of_guardians')
    """
    # TODO encode/decode schema?
    ceremony = asyncio.run(Client().ceremony())
    click.echo(json.dumps(ceremony))

@ceremony.command(roles=['guardian'])
def round1():
    "Ceremony round 1: generate a guardian keypair and post the pubkey."
    asyncio.run(Client().ceremony_round1())

@ceremony.command(roles=['guardian'])
def round2():
    "Ceremony round 2: secret share private key."
    asyncio.run(Client().ceremony_round2())

@ceremony.command(roles=['guardian'])
def round3():
    "Ceremony round 3: confirm backups."
    asyncio.run(Client().ceremony_round3())

@ceremony.command(roles=['admin'])
def finalize():
    "Finalize ceremony: publish joint key."
    asyncio.run(Client().ceremony_finalize())
