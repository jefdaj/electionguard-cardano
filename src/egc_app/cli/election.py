import click
import time
import cloup
from cloup.constraints import RequireExactly
import asyncio
from egc import ElectionConfig, scan_qrcode, print_qrcode # TODO relative?
from egc_app.client import Client
from egc_app import schemas
from egc_app.cli.utils import *
from egc import *
import logging

LOG = logging.getLogger(__name__)

@click.group(cls=RoleAwareGroup)
def election() -> None:
    "Create, share, stream, or end an election."

@election.command()
@multi_load("election", ElectionConfig, ["cam", "png", "txt", "json"])
@click.pass_context
def subscribe(ctx, election: ElectionConfig):
    "Set which election the node is following."
    # TODO should this reset a non-observer node back to observer?
    asyncio.run(Client(ctx.obj['port']).election_subscribe(election_cfg=election))

@election.command()
@multi_save_arg("election", ["cam", "png", "txt", "json"])
@click.pass_context
def share(ctx, election: MultiIOArg):
    "Share info needed to subscribe to the election."
    LOG.debug(f'ctx: {ctx}')
    # TODO what should the error be if no election config yet?
    LOG.debug(f'ctx root: {ctx.find_root()}')
    LOG.debug(f'ctx default_map: {ctx.find_root().default_map}')

    # TODO why does this sometimes fail?
    try:
        election_dict = ctx.find_root().default_map.get("election")
        LOG.debug(f'election_dict: {election_dict}')
        assert election_dict
    except AssertionError:
        time.sleep(3)
        election_dict = ctx.find_root().default_map.get("election")
        LOG.debug(f'election_dict (2nd attempt): {election_dict}')

    election_config = ElectionConfig.from_dict(election_dict)
    multi_save(election, election_config, exist_ok=False)

# TODO error if ogmios unreachable? or separate status endpoint expected for that?
# TODO elaborate filter to take structured queries?
@election.command()
@cloup.option('--filter', type=click.STRING, required=False)
@click.pass_context
def events(ctx, filter: str|None = None):
    """Stream election events to the terminal."""
    # TODO we also want errors to come through on this channel, so should they be events?
    async def _run():
        async for e in Client(ctx.obj['port']).election_events(filter):
            msg = f'{e.slot_no} {e.channel} {e.event_desc}'
            click.echo(msg)
    asyncio.run(_run())

# The reason this is for an observer is that you don't want to run it while
# having an official role in another election. And you start as an observer.
@election.command(roles=['observer'])
@click.option('--admin-ada', type=click.INT, default=100)
@multi_load("funder", Wallet, ["json"])
@click.pass_context
def create(ctx, funder: Wallet, admin_ada: int):
    """Create an election by minting an admin channel token.

    There are two main ways you might want to do this. Note that
    only method 1a is implemented in the demo/mvp version, because
    it makes it easier to test with a single dev wallet:

    1. If you're the admin and also the funder, you should generate your
    admin wallet first. Then you can either:

    \b
    a. pass a separate funder wallet (sk path) here
    b. fund the admin wallet from the faucet before continuing

    Either way, you'll become the admin. Example:

    \b
      egc wallet create --description admin
      egc election create --funder-load-json ./wallets/funder.sk
      egc channel await --role admin

    2. If you're the funder but not the admin, load your wallet and then run
    this, passing a separate admin addr. You'll become an observer.
    Example:

    \b
      egc wallet load --wallet-load-json ./wallets/funder.sk
      egc election create --admin-load-json ./wallets/admin.addr
      egc election events

    Either way, this command will clear any previous election state and
    subscribe to the new election.
    """
    # get admin_vkh from server
    wallet_resp = asyncio.run(Client(ctx.obj['port']).wallet_show())
    try:
        admin_vkh = VerificationKeyHash.from_primitive(wallet_resp['vkh'])
    except KeyError:
        raise Exception('Load or create a wallet first.')
    # create election, and subscribe to it
    asyncio.run(Client(ctx.obj['port']).election_create(
        funder_sk = funder.sk,
        admin_vkh = admin_vkh,
        admin_ada = admin_ada,
    ))


# TODO rename?
@election.command(roles=['admin'])
@click.pass_context
def start(ctx):
    "Post final election constants and advance to voting phase."
    # TODO should the two be separate?
    asyncio.run(Client(ctx.obj['port']).election_start())


@election.command(roles=['admin'])
def end():
    "End the election by burning the admin channel token."
    raise NotImplementedError

@election.command()
@click.pass_context
def burntesttokens(ctx):
    """!REMOVE BEFORE PRODUCTION USE!

    Burns all tokens, ending the election suddenly.
    Anyone can call this, not just the admin or funder.
    It helps clean up after broken tests.
    """
    asyncio.run(Client(ctx.obj['port']).election_burntesttokens())
