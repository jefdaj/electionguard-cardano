import pytest
import json
from pathlib import Path

from .generated import STATIC_PHASES
from .generated import STATIC_TRANSACTIONS
from ...lib import load_static_record_pairs

import logging
LOG = logging.getLogger(__name__)

from egc import *
from egc.core.utils import make_log_call


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


STATIC_FILES_DIR = Path(__file__).absolute().parent / 'files'


@pytest.fixture(scope='module')
def static_files_dir():
    LOG_CALL()
    return STATIC_FILES_DIR


# store to be used only for loading "verified" static records
# TODO remove and just use the regular env2_record_store?
# @pytest.fixture(scope='module')
# def static_store(static_files_dir):
#     LOG_CALL()
#     return RecordStore(
#         tempfile.mkdtemp(), # TODO fake path rather than new tmpdir?
#         tempfile.mkdtemp(), # TODO fake path rather than new tmpdir?
#         static_files_dir,
#         leave_existing_files = True,
#     )


@pytest.fixture(scope='module')
def static_phases():
    LOG_CALL()
    return STATIC_PHASES


@pytest.fixture(scope='module')
def static_transactions():
    LOG_CALL()
    return STATIC_TRANSACTIONS


@pytest.fixture(scope='module')
def subchannel_ids(static_transactions) -> list[ChannelId]:
    LOG_CALL()
    return sorted(static_transactions['admin'][2][0].channels) # should match aiken sort


@pytest.fixture(scope='module')
def subchannel_strs(subchannel_ids: list[ChannelId]) -> list[str]:
    LOG_CALL()
    return [channel_id_to_string(i) for i in subchannel_ids]


@pytest.fixture(scope='module')
def static_records_list(static_transactions) -> list[PublicRecord]:
    LOG_CALL()
    records = []
    for tx_dict in static_transactions.values():
        for (_, recs) in tx_dict.values():
            records += recs
    return records


# @global_fixture
# def static_record_pairs(static_records_list: list[PublicRecord], static_files_dir):
#     return load_static_record_pairs(static_records_list, static_files_dir)


@pytest.fixture(scope='module')
def published_static_records(env2_ipfs, static_records_list):
    LOG_CALL()
    pairs: list[tuple[dict, PublicRecordMetadata]] = \
        load_static_record_pairs(static_records_list, STATIC_FILES_DIR)
    LOG.debug(f'pairs: {pairs}')
    records = env2_ipfs.publish_and_make_records(pairs)
    LOG.debug(f'records: {records}')
    # TODO also require store here and fetch the verified versions from it?
    return records
