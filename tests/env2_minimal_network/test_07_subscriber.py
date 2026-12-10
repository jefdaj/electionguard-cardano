import pytest
from egc import *
import logging
import time

LOG = logging.getLogger(__name__)

# This is a little weird because there are also 2 other subscribers implicit in
# starting an election: funder and admin. I think it's still worth explicitly
# testing a 3rd. Most of the more detailed tests do have to be interleaved with
# their election steps in other test modules though.


def _make_debug_callback(callback_name: str):
    "Make a simple debug callback for use in tests."
    def fn(event) -> None:
        LOG.debug(f'\n{callback_name} called with:\n{pformat(event)}')
    return fn


@pytest.fixture(scope='module')
def subscriber(
        election_ctx: ElectionContext,
        env2_record_store: RecordStore,
        env2_verifier: Verifier
    ):
    sub = ElectionSubscriber(
        election_ctx, env2_record_store, env2_verifier,
        on_event = _make_debug_callback('on_event'),
        on_error = _make_debug_callback('on_error'),
        on_channel_event = _make_debug_callback('on_channel_event'),
    )
    sub.start()
    yield sub
    sub.stop()

def test_init_subscriber(subscriber: ElectionSubscriber):
    assert isinstance(subscriber, ElectionSubscriber)
    # assert subscriber.channel_ids() == [ADMIN_CHANNEL_ID]
    # admin_history = subscriber.channel_history(ADMIN_CHANNEL_ID)
    # assert len(admin_history) == 1
    # assert 0 in admin_history # TODO is it a dict tho?

def test_rollback(subscriber: ElectionSubscriber):

    # This just simulates a single block rollback in a low effort way;
    # for production testing we probably need a local testnet?
    # TODO do a couple slightly better versions with multiple events?

    # Wait until there are at least 2 blocks to test the more complicated rollback path.
    while len(subscriber._checkpoints) < 2:
        time.sleep(5)

    before = subscriber.all_history()

    # This triggers a rollback, which includes re-fetching matches,
    # and then sends the new matches through the normal process.
    subscriber._handle_matches( subscriber._handle_rollback() )

    time.sleep(5) # TODO how long is actually required?
    after = subscriber.all_history()

    # There presumably wasn't a real rollback during this period,
    # so the new history should come out exactly the same.
    assert before == after

def test_admin_address(init_tx: Transaction, admin: AdminNode, funder: ObserverNode):
    actual_addr = admin.publisher.wallet.addr

    # TODO decide where the wait should actually go
    n_tries = 0
    while n_tries < 5:
        admin_found_addr : Optional[Address] = admin.subscriber.admin_address()
        if isinstance(admin_found_addr, Address):
            break
        else:
            n_tries += 1
            time.sleep(1)

    funder_found_addr: Optional[Address] = funder.subscriber.admin_address()
    assert isinstance(funder_found_addr, Address)
    assert funder_found_addr == actual_addr
    assert admin_found_addr == actual_addr
