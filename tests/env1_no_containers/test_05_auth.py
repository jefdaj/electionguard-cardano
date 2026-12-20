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
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = auth_device1_station.submit(ballot_id=bid1)
    LOG.debug(f'vip1: {vip1}')
    assert isinstance(vip1, AuthToken)
    assert vip1.kind == AuthKind.VOTE_IN_PROGRESS


def test_spoil(auth_device1_station: DeviceStation):
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = auth_device1_station.submit(ballot_id=bid1)
    LOG.debug(f'vip1: {vip1}')
    bid2 = auth_device1_station.authorize_challenge(
        vip_token = vip1,
    )
    assert bid1 == bid2
    vf1 = auth_device1_station.complete_challenge(
        vip_token = vip1,
        spoiled = True,
    )
    LOG.debug(f'vf1: {vf1}')
    assert isinstance(vf1, AuthToken)
    assert vf1.kind == AuthKind.VOTE_FINALIZED


def test_cast(auth_device1_station: DeviceStation):
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = auth_device1_station.submit(ballot_id=bid1)
    LOG.debug(f'vip1: {vip1}')
    bid2 = auth_device1_station.authorize_challenge(
        vip_token = vip1,
    )
    assert bid1 == bid2
    vf1 = auth_device1_station.complete_challenge(
        vip_token = vip1,
        spoiled = False,
    )
    LOG.debug(f'vf1: {vf1}')
    assert isinstance(vf1, AuthToken)
    assert vf1.kind == AuthKind.VOTE_FINALIZED


def test_duplicate_challenge(auth_device1_station: DeviceStation):
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = auth_device1_station.submit(ballot_id=bid1)
    LOG.debug(f'vip1: {vip1}')
    vf1 = auth_device1_station.complete_challenge(
        vip_token = vip1,
        spoiled = True,
    )
    with pytest.raises(PermissionError, match=r"token already spent"):
        bid2 = auth_device1_station.authorize_challenge(
            vip_token = vip1,
        )
    with pytest.raises(PermissionError, match=r"token already spent"):
        vf2 = auth_device1_station.complete_challenge(
            vip_token = vip1,
            spoiled = True,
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
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = other_station.submit(ballot_id=bid1) # issued by unknown station
    LOG.debug(f'vip1: {vip1}')
    with pytest.raises(PermissionError, match=r"issuer not in trust set"):
        vf1 = auth_device1_station.complete_challenge(
            vip_token = vip1,
            spoiled = True,
        )


def test_roundtrip_vip_to_qr_str(auth_device1_station: DeviceStation):
    bid1 = b'ballot-476d9db6-1d64-11f1-9625-768fd7ed4145'
    vip1 = auth_device1_station.submit(ballot_id=bid1)
    LOG.debug(f'vip1: {vip1}')
    vip1_str = vip1.to_qr_str()
    LOG.debug(f'vip1_str: {vip1_str}')
    vip1_rt = AuthToken.from_qr_str(vip1_str)
    LOG.debug(f'vip1_rt: {vip1_rt}')
    assert vip1 == vip1_rt


# TODO test_wrong_recipient
