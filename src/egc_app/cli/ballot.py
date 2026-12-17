import click
from egc_app.cli.utils import *
from egc.core.utils import make_log_call
from egc import *
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


@click.group(cls=RoleAwareGroup)
def ballot() -> None:
    "List, submit, and finalize (cast/spoil) ballots."


@ballot.command(name='list')
def list_():
    """Enumerate valid questions and answers for the current election. This
    gives indexes for use in the submit REPL (mainly as a backup in case the
    strings are long or hard to type).
    """
    LOG_CALL()
    # TODO handle multiple contests
    data = asyncio.run(Client().ballot_list())
    LOG.debug(f'data: {data}')
    print(data.question)
    # print()
    # print('index\tanswer')
    for (index, answer) in enumerate(data.answers, start=1):
        print(f'{index}\t{answer}')


@ballot.command(roles=['device'])
@multi_load('ballot', EgcBallot, ['json'])
@multi_save_arg("vip", ["cam", "png", "txt", "json"])
def submit(ballot: EgcBallot, vip: MultiIOArg):
    "Note that this only saves the file. You need to `egc records post` to post a batch."
    LOG_CALL()
    raise NotImplementedError


@ballot.command(roles=['device'])
@multi_load("vip", AuthToken, ["cam", "png", "txt", "json"])
def cast(vip: AuthToken):
    LOG_CALL()
    raise NotImplementedError


@ballot.command(roles=['device'])
@multi_load("vip", AuthToken, ["cam", "png", "txt", "json"])
def spoil(vip: AuthToken):
    LOG_CALL()
    raise NotImplementedError
