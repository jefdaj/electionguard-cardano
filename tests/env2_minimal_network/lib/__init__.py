from egc import *
from egc.core.utils import make_log_call
from pathlib import PosixPath
import tempfile

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def load_static_record_pair(
        record: PublicRecord,
        pubdir: PosixPath,
    ) -> tuple[dict, PublicRecordMetadata]:
    "Low level load fn that does NOT publish the record to IPFS."
    # TODO specialize to STATIC_FILES_DIR?
    LOG_CALL()
    mdata = record.metadata
    LOG.debug(f'mdata: {mdata}')
    path = metadata_to_path(record, pubdir)
    LOG.debug(f'path: {path}')
    with open(path, 'r') as f:
        obj = json.load(f) # TODO use different loader?
    LOG.debug(f'obj: {obj}')
    return (obj, mdata)


def load_static_record_pairs(
        records: list[PublicRecord],
        pubdir: PosixPath,
    ) -> list[tuple[dict, PublicRecordMetadata]]:
    LOG_CALL()
    pairs = []
    for rec in records:
        LOG.debug(f'rec: {rec}')
        pair = load_static_record_pair(rec, pubdir)
        LOG.debug(f'pair: {pair}')
        pairs.append(pair)
    return pairs


def fixture_private_dir(root, req):
    "For giving each fixture and individual private_dir for ipfs etc."
    return root / req.node.path.stem / req.fixturename
