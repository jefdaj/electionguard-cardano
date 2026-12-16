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


