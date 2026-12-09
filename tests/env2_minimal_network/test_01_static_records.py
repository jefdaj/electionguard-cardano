import pytest
import time
from .lib import load_static_record_pairs
from .fixtures.static_records import STATIC_FILES_DIR
from egc import *

import time
import logging
from pathlib import Path
from typing import Tuple
from pprint import pprint


# TODO what's failing in here??
# TODO write test_load_* tests here for all the rewritten old_utils.load_* fns


# These are technically offline tests, but I put them in the 2_minimal_networks
# section because they're just verifying the static record handling that will
# be used in the happy_subchannels and happy_election tests.

LOG = logging.getLogger(__name__)

def test_load_static_phases(
        static_phases: dict[int, ElectionPhase],
    ):
    assert len(static_phases) == 8
    assert all(
        isinstance(k, int) and isinstance(v, ElectionPhase)
        for (k, v) in static_phases.items()
    )

def test_load_static_transactions(
        static_transactions: dict[str, dict[int, Tuple[ElectionAction, list[PublicRecord]]]],
    ):
    assert len(static_transactions) == 6
    for (channel_str, tx_dict) in static_transactions.items():
        assert isinstance(channel_str, str)
        for (seq, (act, recs)) in tx_dict.items():
            assert isinstance(seq, int)
            assert isinstance(act, ElectionAction)
            assert isinstance(recs, list)
            for rec in recs:
                assert isinstance(rec, PublicRecord)

def test_load_static_record_pairs(static_records_list):
    pairs = load_static_record_pairs(static_records_list, STATIC_FILES_DIR)
    assert len(static_records_list) == 79
    assert len(pairs) == 79
    cid_strs = set()
    for (rec, (obj, mdata)) in zip(static_records_list, pairs):
        cid_str = ipfs_cid_to_string(rec.ipfs_cid)
        cid_strs.add(cid_str)
        assert isinstance(mdata, PublicRecordMetadata)
        assert isinstance(rec, PublicRecord)
        # assert isinstance(obj, dict)
        # TODO assert decode_cls here?
        LOG.debug(f'loaded static {mdata} -> {type(obj).__name__}')
    # There are 79 records, but the 5 verifications all have the same
    # CID because they agree exactly.
    assert len(cid_strs) == 75

def test_roundtrip_static_records_to_str(
        static_records_list: list[PublicRecord],
    ):
    for rec in static_records_list:
        # PyCardano uses repr() for JSON, which is a little suprising in Python
        # but reasonable for comparing with cardano-cli etc. So we round-trip
        # to str instead.
        tmp  = str(rec)
        rec2 = eval(tmp)
        assert rec2 == rec

def test_publish_static_records(static_records_list, published_static_records):
    assert len(published_static_records) == len(static_records_list)
    for r in published_static_records:
        assert isinstance(r, PublicRecord)

# TODO rename fetch -> verify once it does that
def test_fetch_static_records(
        env2_ipfs, # TODO rearrange? this is required for the store to fetch
        env2_record_store,
        published_static_records
    ):
    for r in published_static_records:
        LOG.debug(f'adding + fetching as if seen on chain: {r}')
        env2_record_store.record_seen_on_chain(r)
        env2_ipfs.fetch_record_soon(r)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        n = env2_record_store.count_unverified_records()
        LOG.debug(f'unverified records: {n}')
        if n == 0:
            break
        time.sleep(1)
    paths = sorted(list(env2_record_store.records_verified_dir.rglob('*.json')))
    LOG.debug(f'verified json paths: {paths}')
    assert len(paths) == len(published_static_records)

