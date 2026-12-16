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


# TODO where should these live?
pk  = lambda sk: PaymentVerificationKey.from_signing_key(sk).payload
vkh = lambda sk: PaymentVerificationKey.from_primitive(pk(sk)).hash()


# TODO replace with a wallet?
@pytest.fixture(scope='function')
def auth_device_sk() -> PaymentSigningKey:
    device_sk = PaymentSigningKey.generate()
    LOG.debug(f'device_sk: {device_sk}\n')
    return device_sk


@pytest.fixture(scope='function')
def auth_device_sources(auth_device_sk: PaymentSigningKey) -> AuthSources:
    # who each station trusts as an issuer of its *input* token:
    # TODO these should be assembled from onchain channel publishers
    device_vkh_set = {vkh(auth_device_sk)} # vote-in-progress source
    device_sources = AuthSources(device_vkh_set)
    LOG.debug(f'device_sources: {device_sources.__dict__}\n')
    return device_sources
    

@pytest.fixture(scope='function')
def auth_device_station(
        auth_device_sk: PaymentSigningKey,
        auth_device_sources: AuthSources,
    ) -> DeviceStation:
    store = AuthNullifiers()
    device_station = DeviceStation(
        auth_device_sk,
        auth_device_sources,
        store,
    )
    LOG.debug(f'device_station: {device_station.__dict__}\n')
    return device_station
