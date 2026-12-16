import pytest
from egc import *
from pycardano import PaymentSigningKey
import logging


LOG = logging.getLogger(__name__)


def test_device_sk(auth_device_sk: PaymentSigningKey):
    assert isinstance(auth_device_sk, PaymentSigningKey)


def test_device_sources(auth_device_sources: AuthSources):
    assert isinstance(auth_device_sources, AuthSources)


def test_device_station(auth_device_station: DeviceStation):
    assert isinstance(auth_device_station, DeviceStation)


# TODO to/from dict
# TODO to/from qr str
# TODO test nullifier store, trust registry


def test_submit(auth_device_station: DeviceStation):
    cid1 = b"bafk...submit1"
    vip1 = auth_device_station.submit(ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    assert isinstance(vip1, AuthToken)
    assert vip1.kind == AuthKind.VOTE_IN_PROGRESS


def test_spoil(auth_device_station: DeviceStation):
    cid1 = b"bafk...submit1"
    vip1 = auth_device_station.submit(ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    cid2 = b"bafk...spoil1"
    iv1 = auth_device_station.challenge(
        vip_token = vip1,
        spoiled = True,
        final_cid = cid2,
    )
    LOG.debug(f'iv1: {iv1}')
    assert isinstance(iv1, AuthToken)
    assert iv1.kind == AuthKind.I_VOTED


def test_cast(auth_device_station: DeviceStation):
    cid1 = b"bafk...submit1"
    vip1 = auth_device_station.submit(ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    cid2 = b"bafk...cast1"
    iv1 = auth_device_station.challenge(
        vip_token = vip1,
        spoiled = False,
        final_cid = cid2,
    )
    LOG.debug(f'iv1: {iv1}')
    assert isinstance(iv1, AuthToken)
    assert iv1.kind == AuthKind.I_VOTED
