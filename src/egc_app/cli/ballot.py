import click
from egc_app.cli.utils import *
from egc.core.utils import make_log_call
from egc import *
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


@click.group(cls=RoleAwareGroup)
def ballot() -> None:
    """Submit and finalize (cast/spoil) ballots. To list questions and answers,
    use `manifest show` instead."""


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
