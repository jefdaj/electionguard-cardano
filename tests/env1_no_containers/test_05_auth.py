import pytest
from egc import *
from pycardano import PaymentSigningKey
import logging


LOG = logging.getLogger(__name__)


def test_device1_sk(auth_device1_sk: PaymentSigningKey):
    assert isinstance(auth_device1_sk, PaymentSigningKey)


def test_device1_sources(auth_device1_sources: AuthSources):
    assert isinstance(auth_device1_sources, AuthSources)


def test_device1_station(auth_device1_station: DeviceStation):
    assert isinstance(auth_device1_station, DeviceStation)


def test_submit(auth_device1_station: DeviceStation):
    bid1 = b"ballot-xxxx1"
    cid1 = b"bafk...submit1"
    vip1 = auth_device1_station.submit(ballot_id=bid1, ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    assert isinstance(vip1, AuthToken)
    assert vip1.kind == AuthKind.VOTE_IN_PROGRESS


def test_spoil(auth_device1_station: DeviceStation):
    bid1 = b"ballot-xxxx1"
    cid1 = b"bafk...submit1"
    vip1 = auth_device1_station.submit(ballot_id=bid1, ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    bid2 = b"ballot-xxxx2"
    cid2 = b"bafk...spoil1"
    vf1 = auth_device1_station.challenge(
        vip_token = vip1,
        spoiled = True,
        final_bid = bid2,
        final_cid = cid2,
    )
    LOG.debug(f'vf1: {vf1}')
    assert isinstance(vf1, AuthToken)
    assert vf1.kind == AuthKind.VOTE_FINALIZED


def test_cast(auth_device1_station: DeviceStation):
    bid1 = b"ballot-xxxx1"
    cid1 = b"bafk...submit1"
    vip1 = auth_device1_station.submit(ballot_id=bid1, ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    bid2 = b"ballot-xxxx2"
    cid2 = b"bafk...cast1"
    vf1 = auth_device1_station.challenge(
        vip_token = vip1,
        spoiled = False,
        final_bid = bid2,
        final_cid = cid2,
    )
    LOG.debug(f'vf1: {vf1}')
    assert isinstance(vf1, AuthToken)
    assert vf1.kind == AuthKind.VOTE_FINALIZED


def test_duplicate_challenge(auth_device1_station: DeviceStation):
    bid1 = b"ballot-xxxx1"
    cid1 = b"bafk...submit1"
    vip1 = auth_device1_station.submit(ballot_id=bid1, ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    bid2 = b"ballot-xxxx2"
    cid2 = b"bafk...spoil1"
    vf1 = auth_device1_station.challenge(
        vip_token = vip1,
        spoiled = True,
        final_bid = bid2,
        final_cid = cid2,
    )
    with pytest.raises(PermissionError, match=r"token already spent"):
        vf2 = auth_device1_station.challenge(
            vip_token = vip1,
            spoiled = True,
            final_bid = bid2,
            final_cid = cid2,
        )


def test_wrong_issuer(auth_device1_station: DeviceStation):
    other_sk = PaymentSigningKey.generate()
    other_sources = AuthSources(set())
    other_station = DeviceStation(
        other_sk,
        other_sources,
        AuthNullifiers(),
        coerce_channel_id('device1'),
        coerce_channel_id('device1'),
    )
    bid1 = b"ballot-xxxx1"
    cid1 = b"bafk...submit1"
    vip1 = other_station.submit(ballot_id=bid1, ballot_cid=cid1) # issued by unknown station
    LOG.debug(f'vip1: {vip1}')
    bid2 = b"ballot-xxxx2"
    cid2 = b"bafk...spoil1"
    with pytest.raises(PermissionError, match=r"issuer not in trust set"):
        vf1 = auth_device1_station.challenge(
            vip_token = vip1,
            spoiled = True,
            final_bid = bid2,
            final_cid = cid2,
        )


def test_roundtrip_vip_to_qr_str(auth_device1_station: DeviceStation):
    cid1 = b"bafk...submit1"
    bid1 = b"ballot-xxxx1"
    vip1 = auth_device1_station.submit(ballot_id=bid1, ballot_cid=cid1)
    LOG.debug(f'vip1: {vip1}')
    vip1_str = vip1.to_qr_str()
    LOG.debug(f'vip1_str: {vip1_str}')
    vip1_rt = AuthToken.from_qr_str(vip1_str)
    LOG.debug(f'vip1_rt: {vip1_rt}')
    assert vip1 == vip1_rt


# TODO test_wrong_recipient
