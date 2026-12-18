import asyncio
import click
from egc_app.cli.utils import *
from egc.core.utils import make_log_call
from egc import *
from egc_app.cli.utils import *
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


@click.group(cls=RoleAwareGroup)
def ballot() -> None:
    """Submit and finalize (cast/spoil) ballots. To list questions and answers,
    use `manifest show` instead."""


# TODO @multi_save_arg("status", ["cam", "png", "txt", "json"]) # TODO status-token?
@ballot.command(roles=['device'])
@multi_load('ballot', EgcBallot, ['json']) # TODO repl option here
@multi_save_arg("vip", ["cam", "png", "txt", "json"]) # TODO vip-token?
def submit(ballot: EgcBallot, vip: MultiIOArg):
    """The VIP (vote-in-progress) token can be saved immediately, but the ballot
    isn't on chain until the device does an `egc records post`."""

    LOG_CALL()
    LOG.debug(f'ballot: {ballot}')
    LOG.debug(f'vip: {vip}')

    resp_data = asyncio.run(Client().ballot_submit(ballot=ballot))
    LOG.debug(f'resp_data: {resp_data}')

    # TODO how to decode? if not automatic, try sending qr_str
    vip_data = resp_data.vip_token
    LOG.debug(f'vip_data: {vip_data}')
    # TODO status_data

    multi_save(vip, vip_data, exist_ok=False)
    # TODO multi_save(status, status_data, exist_ok=False)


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
