import pytest
from egc import *
from pycardano import PaymentSigningKey
import logging


LOG = logging.getLogger(__name__)


def test_nullifiers(auth_nullifiers: AuthNullifiers):
    assert isinstance(auth_nullifiers, AuthNullifiers)


def test_submit_sk(auth_submit_sk: PaymentSigningKey):
    assert isinstance(auth_submit_sk, PaymentSigningKey)


def test_submit_sources(auth_submit_sources: AuthSources):
    assert isinstance(auth_submit_sources, AuthSources)


def test_submit_station(auth_submit_station: SubmitStation):
    assert isinstance(auth_submit_station, SubmitStation)


# TODO to/from dict
# TODO to/from qr str
# TODO test nullifier store, trust registry

def test_issue_vote_in_progress(auth_submit_station: SubmitStation):
    cid1 = b"bafk...submit1"
    vip1 = auth_submit_station.submit(ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    assert isinstance(vip1, AuthToken)
    assert vip1.kind == AuthKind.VOTE_IN_PROGRESS
