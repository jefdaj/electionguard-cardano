import asyncio
import click
from egc_app.cli.utils import RoleAwareGroup
from egc_app import schemas
from egc_app.client import Client
from egc_app.cli.utils import *

import logging
LOG = logging.getLogger(__name__)

@click.group(cls=RoleAwareGroup)
def channel() -> None:
    "Request, add, remove, or await channels."

@channel.command(roles=['admin'])
def add():
    "Add (mint) a subchannel."
    raise NotImplementedError

@channel.command(roles=['admin'])
def remove():
    "Remove (burn) a subchannel."
    raise NotImplementedError

@channel.command(name='await')
@click.option('--role', type=click.STRING, required=True)
@click.pass_context
def await_(ctx, role: str):
    """Wait for your channel to appear.

    This should normally be done by an observer. You can also use it once you
    have a role, but then it's more like an assert statement. The admin can
    also use this to wait for their channel from the funder.
    """
    ch_str = asyncio.run(Client(ctx.obj['port']).channel_await(role=role))
    click.echo(ch_str)

# @channel.command(roles=['observer']) # TODO why does this break?
@channel.command()
@click.option('--role', type=click.STRING, required=True)
@multi_save_arg("request", ["cam", "png", "txt", "json"])
@click.pass_context
def request(ctx, role: str, request: MultiIOArg):
    """Create a channel request.

    You can communicate it to the election admin
    through any channel: qr code, email, etc. Then use `egc channel await` to
    wait until the admin has created your channel.

    Requests are automatically for the currently subscribed election, so you
    need to subscribe to one before running this.
    """
    LOG.debug(f'locals: {locals()}')
    LOG.debug(f'ctx: {ctx}')
    LOG.debug(f'ctx dict: {ctx.__dict__}')
    data = asyncio.run(Client(ctx.obj['port']).channel_request(role=role))
    LOG.debug(f'data: {data}')
    multi_save(request, data, exist_ok=False)

@channel.command(roles=['admin'])
@multi_load_many("request", schemas.ChannelRequestOut, ["cam", "png", "txt", "json"])
@click.option('--subchannel-ada', type=click.INT, default=20)
@click.option('--done-onboarding', is_flag=True, default=False)
@click.pass_context
def create(ctx, request: list[MultiIOArg], subchannel_ada: int, done_onboarding: bool):
    LOG.debug(f'request list: {request}')
    # dedup request list in case same qrcode gets scanned twice
    # TODO also keep asking until the right number of them appear?
    requests_deduped = []
    for req in request:
        if not req in requests_deduped:
            requests_deduped.append(req)
    LOG.debug(f'requests_deduped: {requests_deduped}')
    asyncio.run(Client(ctx.obj['port']).channel_create(
        requests        = requests_deduped,
        subchannel_ada  = subchannel_ada,
        done_onboarding = done_onboarding,
    ))
