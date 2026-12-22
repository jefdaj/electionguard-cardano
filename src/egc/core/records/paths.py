from dataclasses import dataclass, asdict
from pathlib import PosixPath
from typing import Any

import electionguard as eg
import hashlib
import os
import random
import re
import shutil
import tempfile
import json
import traceback

from ..plutus import ipfs_cid_to_string
from ..plutus.types import record as r
from ..plutus.types import BallotId
from ..utils import make_log_call

from electionguard import ballot as egb
from electionguard import key_ceremony as egkc

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(LOG.debug)


# Record metadata can be encoded to or decoded from a unique relative path
# using PUBLIC_RECORD_TYPES below. The path can be used as a hashable key for
# sets and dicts.
# TODO remove .json?
type RecordMetadataRelPath = str


# TODO remove? not sure cast_at adds anything since you can't trust the sender
# named to avoid conflicting with the plutus CastNotice type
@dataclass
class EgcCastNotice:
    ballot_id: BallotId

    # timestamp, which should be in a window after ballot submitted
    # TODO remove, since it doesn't add much and could harm anonymity
    # cast_at: str

    def to_dict(self) -> dict:
        return asdict(self)

    # TODO need to/from_json too? to/from_raw?

@dataclass
class EgcSpoilNotice:
    ballot_id: BallotId

    def to_dict(self) -> dict:
        return asdict(self)


# TODO rewrite this
PRIVATE_RECORDS = {
    'election_key_pair': (
        egkc.ElectionKeyPair,
        '.',
        'election_key_pair'
    ),
    'plaintext_ballot': (
        egb.PlaintextBallot,
        'plaintext_ballots',
        '{ballot_id}'
    ),
}


# plutus metadata type : (decode to type, dir relname, basename fmtargs ptn, verify fn name)
# "decode to type" is usually an eg type, but there are a few exceptions
# TODO make dnames PosixPath here?
PUBLIC_RECORD_TYPES = {
    r.Manifest: (
        eg.Manifest,
        '1_config/1_announce',
        '1_manifest',
        'manifest',
    ),
    r.CeremonyDetails: (
        eg.CeremonyDetails,
        '1_config/1_announce',
        '2_ceremony',
        'ceremony_details',
    ),
    r.GuardianPubkey: (
        eg.ElectionPublicKey,
        '1_config/2_ceremony/1_pubkeys',
        'guardian_{guardian_number}',
        'guardian_pubkey',
    ),
    r.GuardianBackup: (
        eg.ElectionPartialKeyBackup,
        '1_config/2_ceremony/2_backups',
        'guardian_{guardian_number}_backup_{backup_order}',
        'guardian_backup',
    ),
    r.GuardianVerification: (
        eg.ElectionPartialKeyVerification,
        '1_config/2_ceremony/3_verifications',
        'guardian_{guardian_number}_backup_{backup_order}',
        'guardian_verification',
    ),
    r.JointKey: (
        eg.ElectionJointKey,
        '1_config/3_election',
        'joint_key',
        'joint_key',
    ),
    r.Constants: (
        eg.ElectionConstants,
        '1_config/3_election',
        'constants',
        'constants',
    ),
    r.Context: (
        eg.CiphertextElectionContext,
        '1_config/3_election',
        'context',
        'context',
    ),
    r.Device: (
        eg.EncryptionDevice,
        '1_config/4_devices',
        'device_{device_number}',
        'device',
    ),
    r.BallotSubmitted: (
        eg.CiphertextBallot, # TODO SubmittedBallot with state set to UNKNOWN?
        '2_ballots/1_submitted',
        '{ballot_id}',
        'ballot_submitted',
    ),
    r.CastNotice: (
        # TODO should this step be on chain only with no IPFS file?
        EgcCastNotice, # the one defined here
        '2_ballots/2_cast',
        '{ballot_id}',
        'cast_notice',
    ),
    r.SpoilNotice: (

        # This seems correct to me even though it doesn't match the
        # electionguard-python implementation: we *do* want to publish all
        # the nonces at this step, right? So people can decrypt immediately
        # rather than waiting for the guardians.
        # TODO are there other secrets besides the nonce? why isn't this normally used?
        # TODO replace with a new EgcSpoilNotice? or even on chain only with no IPFS file?
        # eg.CiphertextBallot,

        EgcSpoilNotice, # the one defined here
        '2_ballots/3_spoiled',
        '{ballot_id}',
        'spoil_notice',
    ),
    r.CiphertextTally: (
        eg.PublishedCiphertextTally, # TODO CiphertextTally? (the non-"published" version)
        '3_results',
        '1_tally',
        'ciphertext_tally', # TODO is this right?
    ),
    r.TallyShare: (
        eg.DecryptionShare,
        '3_results/2_decrypt/1_shares/1_tally',
        'tally_guardian_{guardian_number}',
        'tally_share',
    ),
    r.SpoiledShare: (
        eg.DecryptionShare,
        '3_results/2_decrypt/1_shares/2_spoiled',
        '{spoiled_id}_guardian_{guardian_number}',
        'spoiled_share',
    ),
    # TODO rename tally_result?
    r.PlaintextTally: (
        eg.PlaintextTally,
        '3_results/2_decrypt/2_combined',
        '1_tally',
        'plaintext_tally',
    ),
    r.SpoiledResult: (
        eg.PlaintextTally,
        '3_results/2_decrypt/2_combined/2_spoiled',
        '{ballot_id}',
        'spoiled_result',
    ),
    r.Summary: (
        dict,
        '4_verify',
        '{verifier_id}',
        'summary',
    ),
}


class RecordTypeKeyError(Exception):
    """Raised when looking up public records by metadata type, if not given one
    of the valid key types."""
    def __init__(self, key: Any):
        self.key = str(key)
        super().__init__(f"Not a valid public record metadata type: {self.key}")


# TODO rewrite
def record_basename(record_type:str, **fmtargs):
    'So far, only used to simplify verifier summary json keys'
    LOG_CALL()
    (_, _, fstr) = PUBLIC_RECORDS[record_type]
    fname = fstr.format(**fmtargs)
    return fname


def _lookup_public_record_metadata_type(metadata: r.PublicRecordMetadata):
    "Look up metadata decode class, dname, fstr in public record types dict."
    LOG_CALL()
    if isinstance(metadata, r.PublicRecord):
        LOG.warning(f'Passed PublicRecord rather than PublicRecordMetadata: {metadata}')
        metadata = metadata.metadata
    m_type = type(metadata)
    (decode_cls, dname, fstr, vname) = PUBLIC_RECORD_TYPES[m_type]
    return (decode_cls, dname, fstr, vname)


def metadata_to_decode_class(metadata: r.PublicRecordMetadata) -> Any:
    LOG_CALL()
    m_type = type(metadata)
    (decode_cls, _, _, _) = PUBLIC_RECORD_TYPES[m_type]
    return decode_cls


# TODO remove?
def metadata_class_to_decode_class(m_type) -> Any:
    LOG_CALL()
    (decode_cls, _, _, _) = PUBLIC_RECORD_TYPES[m_type]
    return decode_cls


def metadata_class_to_decode_class(m_class):
    LOG_CALL()
    for (m, (d, _, _, _)) in PUBLIC_RECORD_TYPES.items():
        if m == m_class:
            return d
    raise Exception(f'No decode class for metadata type {m_class}.')


def metadata_class_to_verify_target(m_type) -> str:
    LOG_CALL()
    (_, _, _, verify_target) = PUBLIC_RECORD_TYPES[m_type]
    return verify_target


def metadata_to_verify_target(metadata: r.PublicRecordMetadata) -> str:
    LOG_CALL()
    m_type = type(metadata)
    return metadata_class_to_verify_target(m_type)


def metadata_to_verify_info(metadata: r.PublicRecordMetadata) -> tuple[str, dict]:
    "Decode metadata to verify target + fmtargs for use in verifier."
    LOG_CALL()
    if isinstance(metadata, r.PublicRecord):
        LOG.warning(f'Passed PublicRecord rather than PublicRecordMetadata: {metadata}')
        metadata = metadata.metadata
    verify_target = metadata_to_verify_target(metadata)
    var_strs = {}
    for (k,v) in vars(metadata).items():
        if isinstance(v, bytes):
            v = v.decode('utf-8')
        var_strs[k] = v
    return (verify_target, var_strs)


def metadata_to_relpath(metadata: r.PublicRecordMetadata) -> RecordMetadataRelPath:
    "Encode record metdata as a relative path."
    LOG_CALL()
    (_egtype, dname, fstr, _vname) = _lookup_public_record_metadata_type(metadata)
    (_tname, var_strs) = metadata_to_verify_info(metadata)
    fname = fstr.format(**var_strs)
    relpath = str((PosixPath(dname) / fname).with_suffix('.json'))
    return relpath


def target_to_decode_cls(target: str):
    """Reverse lookup of decode class from target name.
    Note that this returns the type, not an instance of it.
    """
    # TODO use other type?
    LOG_CALL()
    for (d, _, _, t) in PUBLIC_RECORD_TYPES.values():
        if t == target:
            return d
    # raise Exception(f'No metadata type for target {target}.')
    raise RecordTypeKeyError(target)


def target_fmtargs_to_relpath(target: str, **fmtargs) -> RecordMetadataRelPath:
    LOG_CALL()
    LOG.debug(f'target: {target}')
    LOG.debug(f'fmtargs: {fmtargs}')
    # TODO remove this cast wart
    # if target == 'cast_notice':
    #      target = 'ballot_cast'
    for (_, dname, fstr, t) in PUBLIC_RECORD_TYPES.values():
        LOG.debug(f'dname: {dname}')
        LOG.debug(f'fstr: {fstr}')
        if t == target:
            fname = fstr.format(**fmtargs)
            LOG.debug(f'fname: {fname}')
            relpath = str((PosixPath(dname) / fname).with_suffix('.json'))
            LOG.debug(f'relpath: {relpath}')
            return relpath
    # raise Exception(f'No metadata type for target {target}.')
    raise RecordTypeKeyError(target)


# TODO rename basename -> stem? fname?
def target_fmtargs_to_basename(target: str, **fmtargs) -> str:
    LOG_CALL()
    relpath = target_fmtargs_to_relpath(target, **fmtargs)
    bname = PosixPath(relpath).with_suffix('').name
    return bname


def metadata_to_path(metadata: r.PublicRecordMetadata, rec_dir: PosixPath) -> PosixPath:
    "Find the full path of a record in a records dir by metadata."
    LOG_CALL()
    if not isinstance(rec_dir, PosixPath):
        rec_dir = PosixPath(rec_dir)
    relpath = metadata_to_relpath(metadata)
    path = (rec_dir / relpath).with_suffix('.json')
    return path


# TODO remove because verify fn name not encoded here
# def metadata_to_verify_args(metadata: r.PublicRecordMetadata) -> tuple[str, dict]:
#     "Find the verify fn name and kwargs by metadata."
#     LOG_CALL()
#     (_, dname, fstr, _) = _lookup_public_record_metadata_type(metadata)
#     var_strs = metadata_to_targetargs(metadata)


_FSTR_FIELD = re.compile(r'\{(\w+)\}')


# Optional: tighten groups only for intra-fstring disambiguation
# (multiple adjacent fields in one fstring). Not needed for uniqueness
# across types.
_FIELD_PATTERNS = {
    'ballot_id':       r'ballot-[0-9a-fA-F-]{36}',
    'spoiled_id':      r'ballot-[0-9a-fA-F-]{36}',
    'guardian_number': r'\d+',
    'backup_order':    r'\d+',
    'device_number':   r'\d+',
}


def _fstr_to_regex(fstr: str) -> re.Pattern:
    "Turn for example 'guardian_{guardian_number}' into a regex with named groups."
    LOG_CALL()
    parts, last = [], 0
    for m in _FSTR_FIELD.finditer(fstr):
        parts.append(re.escape(fstr[last:m.start()]))
        field = m.group(1)
        parts.append(f'(?P<{field}>{_FIELD_PATTERNS.get(field, ".+?")})')
        last = m.end()
    parts.append(re.escape(fstr[last:]))
    return re.compile('^' + ''.join(parts) + '$')


def _relpath_to_metadata_key(dname: str, fstr: str) -> str:
    "Unique lookup key: folder + literal filename prefix up to '{'."
    LOG_CALL()
    s = f'{dname}/{fstr.split("{", 1)[0]}'
    return s


# Build once. Map unique (folder + literal prefix) -> (type, regex).
# Sort by key length descending so longer, more-specific prefixes win
# when one prefix is a substring-prefix of another sharing the folder.
# TODO simplify since current layout has no duplicates
_RELPATH_TO_METADATA = sorted(
    (
        (_relpath_to_metadata_key(dname, fstr), m_type, _fstr_to_regex(fstr))
        for m_type, (_dtype, dname, fstr, _) in PUBLIC_RECORD_TYPES.items()
    ),
    key=lambda t: len(t[0]),
    reverse=True,
)
LOG.debug(f'_RELPATH_TO_METADATA: {_RELPATH_TO_METADATA}')


def path_to_metadata(path: PosixPath, rec_dir: PosixPath) -> r.PublicRecordMetadata:
    "Wrapper for when you want metadata from a path that includes the records dir."
    LOG_CALL()
    relpath = PosixPath(path).relative_to(PosixPath(rec_dir))# .with_suffix('.json')
    return relpath_to_metdata(relpath)


def relpath_to_metadata(relpath: RecordMetadataRelPath) -> r.PublicRecordMetadata:
    "Inverse of metadata_to_relpath: decode a relative json file path back to metadata."
    LOG_CALL()
    if not isinstance(relpath, PosixPath):
        relpath = PosixPath(relpath)
    relpath = relpath.with_suffix('')
    rel_str = relpath.as_posix()
    fname = relpath.name  # filename only, folder stripped
    LOG.debug(f'relpath: {relpath}')
    LOG.debug(f'rel_str: {rel_str}')
    LOG.debug(f'fname: {fname}')

    for key, m_type, rx in _RELPATH_TO_METADATA:
        if not rel_str.startswith(key):
            continue
        m = rx.match(fname)
        if bool(m):
            LOG.debug(f'{fname} matches {rx} for type {m_type}')
        else:
            LOG.debug(f'{fname} does not match {rx} for type {m_type}')
        if not m:
            raise ValueError(
                f'PosixPath matches {key!r} but not filename pattern: {relpath}'
            )
        return m_type(**m.groupdict())  # mixin coerces/validates
    raise ValueError(f'No record type matches path: {relpath}')


# TODO start a utils module for this?
# TODO version that starts from the metadata instance?
def decode_record_data(decode_cls, data: bytes):
    # TODO unify with the static record round-trip tests?
    LOG_CALL()
    # decode_cls = metadata_to_decode_class(metadata)
    cls_str = decode_cls.__name__
    LOG.debug(f'decode_cls: {cls_str}')
    txt = data.decode('utf-8')
    try:
        data = eg.serialize.from_raw(decode_cls, txt)
        LOG.debug('decoded with electionguard.serialize')
    except Exception as e:
        tb = traceback.format_exc()
        LOG.error(f'error decoding {cls_str} via from_raw: {tb}') # TODO util fn for this?
        if hasattr(decode_cls, "from_json"):
            data = decode_cls.from_json(txt)
            LOG.debug(f'decoded with {cls_str}.from_json')
        else:
            # LOG.debug(f'data without regular serialization:\n\n{txt}\n')
            data = json.loads(txt)
            if decode_cls != dict:
                try:
                    data = decode_cls(**data)
                    LOG.debug(f'decoded using {cls_str} kwargs')
                except:
                    LOG.debug(f'decoded {cls_str} with json.loads only')
            else:
                LOG.debug(f'decoded {cls_str} with json.loads only')

    LOG.debug(f'decoded {cls_str} data as {type(data)}: {data}')
    assert type(data) == decode_cls
    return data


