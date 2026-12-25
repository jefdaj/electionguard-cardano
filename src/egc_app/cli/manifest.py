import click
import asyncio
from egc_app.client import Client
from egc_app.cli.utils import RoleAwareGroup, multi_load
from egc import *
from egc.core.utils import make_log_call
import electionguard as eg
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


@click.group(cls=RoleAwareGroup)
def manifest() -> None:
    "Build election manifest, or show the one for the current election."


# TODO add to earlier test
@manifest.command() # available to anyone
@click.pass_context
def show(ctx):
    """Enumerate valid questions and answers for the current election. This
    gives indexes for use in the submit REPL.
    """
    LOG_CALL()

    # TODO error if no election subscribed

    data = asyncio.run(Client(ctx.obj['port']).manifest_show())
    LOG.debug(f'data: {data}')

    for contest in data.manifest.contests:
        LOG.debug(f'contest: {contest}')
        # TODO handle referendum questions too
        assert contest.type == EgcContestType('office'), \
                f'unsupported contest type: {contest.type}'
        print()
        print(contest.question)
        for (index, answer) in enumerate(contest.answers, start=1):
            print(f'{index}\t{answer}')
    print()


@manifest.command(roles=['admin'])
@multi_load('manifest', EgcManifest, ['json'])
@click.pass_context
def create(ctx, manifest: EgcManifest):
    '''Build a minimal valid manifest.
    For now it handles two types of contests:

    \b
        1. office with candidates
        2. referendum (yes/no)
    '''
    # click.echo(manifest)
    asyncio.run(Client(ctx.obj['port']).manifest_create(manifest=manifest))
