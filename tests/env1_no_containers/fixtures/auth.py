import pytest
from egc import *
# from ..lib import per_election_fixture
from pathlib import Path
import os
# import tempfile
# import shutil
import logging
# from ..lib.json_utils import assert_json_roundtrip

LOG = logging.getLogger(__name__)


# TODO to/from dict
# TODO to/from qr str
# TODO test nullifier store, trust registry


# TODO where should these live?
pk  = lambda sk: PaymentVerificationKey.from_signing_key(sk).payload
vkh = lambda sk: PaymentVerificationKey.from_primitive(pk(sk)).hash()


@pytest.fixture(scope='function')
def auth_nullifiers() -> AuthNullifiers:
    store = AuthNullifiers()
    LOG.debug(f'nullifier store: {store}\n')
    return store


# TODO replace with a wallet?
@pytest.fixture(scope='function')
def auth_submit_sk() -> PaymentSigningKey:
    submit_sk = PaymentSigningKey.generate()
    LOG.debug(f'submit_sk: {submit_sk}\n')
    return submit_sk


@pytest.fixture(scope='function')
def auth_submit_sources(auth_submit_sk: PaymentSigningKey) -> AuthSources:
    # who each station trusts as an issuer of its *input* token:
    # TODO these should be assembled from onchain channel publishers
    submit_vkh_set  = {vkh(auth_submit_sk)} # vote-in-progress source
    submit_sources = AuthSources(submit_vkh_set)
    LOG.debug(f'submit_sources: {submit_sources.__dict__}\n')
    return submit_sources
    

@pytest.fixture(scope='function')
def auth_submit_station(
        auth_submit_sk: PaymentSigningKey,
        auth_nullifiers: AuthNullifiers, # TODO separate per station? or fn scope ok?
        auth_submit_sources: AuthSources,
    ) -> SubmitStation:
    submit_station = SubmitStation(
        auth_submit_sk,
        auth_submit_sources,
        auth_nullifiers
    )
    LOG.debug(f'submit_station: {submit_station.__dict__}\n')
    return submit_station
