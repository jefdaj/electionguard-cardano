import click
from egc_app.cli.utils import *
from egc.core.utils import make_log_call
from egc import *
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


@click.group(cls=RoleAwareGroup)
def ballot() -> None:
    "Create, submit, and cast/spoil ballots."


@ballot.command(name='list')
def list_():
    """Enumerate valid questions and answers for the current election. This
    gives indexes for use in the submit command (mainly as a backup in case the
    strings are hard to type).
    """
    LOG_CALL()
    # TODO handle multiple contests
    data = asyncio.run(Client().ballot_list()) # TODO write this
    LOG.debug(f'data: {data}')
    print(data.question)
    # print()
    # print('index\tanswer')
    for (index, answer) in enumerate(data.answers, start=1):
        print(f'{index}\t{answer}')


# TODO i guess this also needs a schema to transfer -> server?
@ballot.command(roles=['device'])
@multi_load('ballot', EgcBallot, ['json'])
@multi_save_arg("token", ["cam", "png", "txt", "json"])
def submit(ballot: EgcBallot, token: MultiIOArg):
    "Note that this only saves the file. You need to `egc records post` to post a batch."
    LOG_CALL()
    raise NotImplementedError


# TODO make a token type and put in same module as ballot config for now?
# TODO i guess this also needs a schema to transfer -> server?
# TODO and this one will need to/from qr str eventually; might as well be now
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
