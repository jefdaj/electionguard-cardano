import click
import asyncio
from egc import *
from egc_app.cli.utils import RoleAwareGroup
from egc_app.client import Client
import logging


LOG = logging.getLogger(__name__)


@click.group(cls=RoleAwareGroup)
def phase() -> None:
    "Get, await or advance to an election phase."

# TODO `egc phase post` instead?
@phase.command(roles=['admin'])
@click.option('--phase', type=click.STRING, required=True)
@click.pass_context
def advance(ctx, phase: str):
    old = asyncio.run(Client(ctx.obj['port']).phase_get())
    new = EgcPhase[phase.upper()] # TODO anything more we should do to parse?
    guard_phase_transition(
        resolve_onchain_phase(old),
        resolve_onchain_phase(new)
    )
    asyncio.run(Client(ctx.obj['port']).phase_advance(new_phase=new))

@phase.command()
@click.pass_context
def get(ctx):
    phase_ = asyncio.run(Client(ctx.obj['port']).phase_get())
    LOG.debug(f'phase_: {phase_}')
    click.echo(phase_.name.lower())

@phase.command(name='await')
@click.option('--phase', type=click.STRING, required=True)
@click.pass_context
def await_(ctx, phase: str):
    phase_ = EgcPhase[phase.upper()]
    asyncio.run(Client(ctx.obj['port']).phase_await(phase=phase_))
