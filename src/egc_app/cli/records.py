import asyncio
import click
from .utils import RoleAwareGroup, indexes_arg
from egc import *
from egc_app.client import Client


@click.group(cls=RoleAwareGroup)
def records() -> None:
    """Post batches of records.

    Posting only one record to the blockchain at a time is inefficient--and bad
    for privacy! So any command that creates a record adds it to the current
    batch instead. Then you use the commands here to list, drop, or post them
    as a group.

    In general you can batch anything that should be posted by the same node
    during the same phase of the election; edge cases TBD.
    """


@records.command(name='list', roles=['admin', 'guardian', 'device'])
@click.pass_context
def list_(ctx):
    """Enumerate current records.
    This gives indexes for use in the post and drop commands.
    """
    # TODO and estimates how many will fit in a tx?
    data = asyncio.run(Client(ctx.obj['port']).records_list())
    print('index\tmetadata')
    for (index, metadata) in enumerate(data.records, start=1):
        print(f'{index}\t{metadata}')


@records.command(roles=['admin', 'guardian', 'device'])
@click.option('--min-size', help='Min batch size for privacy.' , type=click.INT, default=1)
@click.option('--max-size', help='Max batch size for valid TX.', type=click.INT, default=10)
@click.option("--all", "all_", help="Post batches until all records are on chain.", is_flag=True, default=False)
@click.option('--advance-phase', help='Admin only: also advance the election phase.', type=click.STRING, required=False)
@indexes_arg(required=False)
@click.pass_context
def post(ctx, indexes: list[int], min_size: int, max_size: int, all_: bool, advance_phase: str):
    """Post current records.
    You can optionally specify indexes/ranges.
    By default it posts as many as fit in a single transaction, starting from index 1.
    The advance phase option is only applied if you're the admin and all records fit.

    Min size is a minimal placeholder for privacy settings; future versions
    should have more robust options to allow tuning batches based on number of
    voters expected to use a machine, number of variations in the ballot, how
    long voters are prepared to wait to challenge their submitted ballots, etc.

    Max size is a minimal placeholder too; future versions should
    calculate/simulate to determine how many records will actually fit in a TX.
    """
    if advance_phase:
        advance_phase = EgcPhase[advance_phase.upper()]
    asyncio.run(Client(ctx.obj['port']).records_post(
        indexes,
        min_size = min_size,
        max_size = max_size,
        all_ = all_,
        new_phase = advance_phase,
    ))


@records.command(roles=['admin', 'guardian', 'device'])
@indexes_arg(required=True)
@click.pass_context
def drop(ctx, indexes: list[int]):
    """Delete current records without posting.
    Mainly for testing.
    Requires explicit indexes/ranges.
    """
    asyncio.run(Client(ctx.obj['port']).records_drop(indexes))


@records.command(name='await')
@click.option('--timeout', type=click.INT, default=900)
@click.pass_context
def await_(ctx, timeout: int):
    "Wait until all posted records (so far) have been fetched."
    asyncio.run(Client(ctx.obj['port']).records_await(timeout=timeout))
