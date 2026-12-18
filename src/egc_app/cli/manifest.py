import click
import asyncio
from egc_app.client import Client
from egc_app.cli.utils import RoleAwareGroup, multi_load
from egc import EgcManifest
import electionguard as eg
import logging


LOG = logging.getLogger(__name__)


@click.group(cls=RoleAwareGroup)
def manifest() -> None:
    "Build election manifest, or show the one for the current election."


@manifest.command() # available to anyone
def show():
    """Enumerate valid questions and answers for the current election. This
    gives indexes for use in the submit REPL (mainly as a backup in case the
    strings are long or hard to type).
    """
    LOG_CALL()

    # TODO error if no election subscribed

    data = asyncio.run(Client().manifest_show())
    LOG.debug(f'data: {data}')

    for contest in data.manifest.contests:
        LOG.debug(f'contest: {contest}')
        # TODO handle referendum questions too
        assert contest.type == EgcContestType('office'), \
                f'unsupported contest type: {contest.type}'
        print(contest.question)
        for (index, answer) in enumerate(contest.answers, start=1):
            print(f'{index}\t{answer}')


@manifest.command(roles=['admin'])
@multi_load('manifest', EgcManifest, ['json'])
def create(manifest: EgcManifest):
    '''Build a minimal valid manifest.
    For now it handles two types of contests:

    \b
        1. office with candidates
        2. referendum (yes/no)
    '''
    # click.echo(manifest)
    asyncio.run(Client().manifest_create(manifest=manifest))
