#!/usr/bin/env python3

# This file is for the DAG of verify_* functions. I found it helpful to
# separate them from the machinery for running them in verify.py

from .utils import *
from ..records import RecordStore, target_fmtargs_to_basename
from ..utils import make_log_call, build_election, CaptureLog

# TODO rewrite to remove these
# from ..old_utils import (
    # build_election,
    # list_submitted_ballot_fmtargs,
    # list_cast_ballot_fmtargs,
    # list_spoiled_ballot_fmtargs,
    # list_guardian_backup_fmtargs,
    # from_public_record,
    # to_public_record,
    # list_device_numbers,
    # record_basename,
    # init_log,
# )

import json
from copy import deepcopy

from electionguard.ballot import SubmittedBallot
from electionguard.ballot_box import (BallotBoxState, submit_ballot)
from electionguard.constants import ElectionConstants
from electionguard.election import CiphertextElectionContext
from electionguard.encrypt import EncryptionDevice
from electionguard.guardian import GuardianId
from electionguard.key_ceremony import (
    CeremonyDetails,
    ElectionJointKey,
    ElectionPublicKey,
    ElectionPartialKeyBackup,
    ElectionPartialKeyVerification,
)
from electionguard.manifest import Manifest, InternalManifest
from electionguard.tally import (CiphertextTally, PlaintextTally)
from electionguard_verify import *

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


### verify_{name} verifies the {name} node in the dependency graph ###


def verify_manifest(store: RecordStore, cache: ResultsCache, data: bytes) -> Union[Error, Blocked, Manifest]:
    LOG_CALL()
    return verify_public_record(store, cache, data, 'manifest')


def verify_ceremony_details(store: RecordStore, cache: ResultsCache, data: bytes) -> CeremonyDetails:
    LOG_CALL()
    return verify_public_record(store, cache, data, 'ceremony_details')


def verify_gather_announce(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    # TODO remove in favor of verify_phase_config_announce?
    LOG_CALL()
    LOG.info('Verifying announcement:')
    deps = require_deps(
        # manifest = require(store, cache, 'manifest'), # TODO move later
        ceremony_details = require(store, cache, 'ceremony_details'),
    )
    return True


def verify_guardian_pubkey(store: RecordStore, cache, data, guardian_number: int) -> ElectionPublicKey:
    LOG_CALL()
    res =  verify_public_record(
        store, cache, data, 'guardian_pubkey',
        guardian_number=guardian_number
    )
    return res


def verify_guardian_backup(store: RecordStore, cache, data, guardian_number: int, backup_order: int) -> ElectionPartialKeyBackup:
    LOG_CALL()
    # TODO verify the backup corresponds to the key
    deps = require_deps(
        guardian_pubkey = require(store, cache, 'guardian_pubkey', guardian_number=guardian_number),
    )
    return verify_public_record(
        store, cache, data, 'guardian_backup',
        guardian_number=guardian_number, backup_order=backup_order
    )


def verify_guardian_verification(store: RecordStore, cache, data, guardian_number, backup_order) -> ElectionPartialKeyVerification:
    LOG_CALL()
    # TODO verify the verification corresponds to the backup
    deps = require_deps(
        guardian_pubkey = require(
            store, cache, 'guardian_pubkey',
            guardian_number=guardian_number
        ),
        guardian_backup = require(
            store, cache, 'guardian_backup',
            guardian_number=guardian_number, backup_order=backup_order
        ),
    )
    return verify_public_record(
        store, cache, data, 'guardian_verification',
        guardian_number=guardian_number, backup_order=backup_order
    )


def verify_joint_key(store: RecordStore, cache: ResultsCache, data: bytes) -> ElectionJointKey:
    LOG_CALL()
    # TODO add verification that joint_key derives from the pubkeys!
    deps = require_deps(
        all_guardian_pubkeys = verify(store, cache, 'all_guardian_pubkeys', None),
    )
    return verify_public_record(store, cache, data, 'joint_key')


# TODO use longer IDs rather than sequential small numbers?
def verify_device(store: RecordStore, cache, data, device_number) -> EncryptionDevice:
    LOG_CALL()
    return verify_public_record(
        store, cache, data, 'device',
        device_number=device_number
    )


def verify_all_devices(store: RecordStore, cache: ResultsCache, data: bytes) -> list[EncryptionDevice]:
    LOG_CALL()
    fmtargs_list = store.list_device_fmtargs()
    LOG.info(f'\nVerifying {len(fmtargs_list)} encryption devices:')
    devices = [
        require(store, cache, 'device', **fmtargs)
        for fmtargs in fmtargs_list
    ]
    LOG.debug(f'devices: {devices}')
    return devices


def verify_ballot_submitted(store: RecordStore, cache, data, ballot_id) -> SubmittedBallot:
    LOG_CALL()
    ballot = verify_public_record(
        store, cache, data, 'ballot_submitted',
        ballot_id=ballot_id
    )
    # We store the "submitted" ballots on chain as CiphertextBallot instead for now,
    # so they need to be marked submitted here after deserialization.
    # TODO store them as submitted instead?
    ballot_submitted = submit_ballot(ballot, BallotBoxState.UNKNOWN)
    return ballot_submitted


def verify_ballot_cast(store: RecordStore, cache, data, ballot_id) -> SubmittedBallot:
    LOG_CALL()
    deps = require_deps(
        ballot_submitted = require(store, cache, 'ballot_submitted', ballot_id=ballot_id),
        cast_notice = verify_public_record(store, cache, data, 'cast_notice', ballot_id=ballot_id), # TODO error here?
    )
    assert deps['cast_notice'].ballot_id == deps['ballot_submitted'].object_id
    # TODO post the actual cast ballots rather than copying submitted here?
    ballot_cast = deepcopy(deps['ballot_submitted'])
    ballot_cast.state = BallotBoxState.CAST # TODO submitted instead?

    return ballot_cast


def verify_ballot_spoiled(store: RecordStore, cache, data, ballot_id) -> SubmittedBallot:
    LOG_CALL()
    deps = require_deps(
        ballot_submitted = require(store, cache, 'ballot_submitted', ballot_id=ballot_id),
        spoil_notice = verify_public_record(store, cache, data, 'spoil_notice', ballot_id=ballot_id), # TODO error here?
    )

    # ballot_spoiled = verify_public_record(store, cache, data, 'ballot_spoiled', ballot_id=ballot_id)
    # We store the spoiled ballot as CiphertextBallot rather than
    # SubmittedBallot, because we want to publish the nonces. But that means we
    # need to officially "spoil" it here afer deserializing.
    # TODO is this actually needed for anything? spoiled ballots don't really need to be tallied
    # assert ballot_spoiled.object_id == deps['ballot_submitted'].object_id
    # ballot_submitted_v2 = submit_ballot(ballot_spoiled, BallotBoxState.SPOILED)
    # TODO verify they're identical except submitted has: all nonces set to null, state set to 999
    # TODO later, verify that the nonces decrypt to the expected votes (separate voter-side verifier)
    # return ballot_submitted_v2

    assert deps['spoil_notice'].ballot_id == deps['ballot_submitted'].object_id
    ballot_spoiled = deepcopy(deps['ballot_submitted'])
    ballot_spoiled.state = BallotBoxState.SPOILED

    return ballot_spoiled


def verify_tally_share(store: RecordStore, cache, data, guardian_number) -> bool:
    LOG_CALL()
    return verify_public_record(
        store, cache, data, 'tally_share',
        guardian_number=guardian_number
    )


def verify_ciphertext_tally(store: RecordStore, cache: ResultsCache, data: bytes):
    LOG_CALL()
    return verify_public_record(
        store, cache, data, 'ciphertext_tally',
        msg='ciphertext_tally format is valid'
    )


def verify_tally_aggregation(store: RecordStore, cache: ResultsCache, data: bytes):
    LOG_CALL()

    deps = require_deps(
        manifest = require(store, cache, 'manifest'),
        context = require(store, cache, 'context'),
        all_ballots_cast = verify(store, cache, 'all_ballots_cast', None),
        ciphertext_tally = require(store, cache, 'ciphertext_tally'),
    )

    n_cast = len(deps['all_ballots_cast'])

    def verify_closure():
        new_tally = CiphertextTally(
            "verify-tally",
            InternalManifest(deps['manifest']),
            deps['context']
        )
        for ballot in deps['all_ballots_cast']:
            assert(new_tally.append(ballot, should_validate=True))
        assert new_tally.contests == deps['ciphertext_tally'].contests

    with_checkmark_message(
        f'ciphertext_tally is the correct aggregation of the {n_cast} cast ballots',
        verify_closure,
    )

    return True


def verify_gather_tally(store: RecordStore, cache: ResultsCache, data: bytes):
    LOG_CALL()
    LOG.info('\nVerifying final tally:')
    deps = require_deps(
        ciphertext_tally = require(store, cache, 'ciphertext_tally'),
        tally_aggregation = require(store, cache, 'tally_aggregation'),
        plaintext_tally = require(store, cache, 'plaintext_tally'),
        tally_decryption = require(store, cache, 'tally_decryption'),
    )
    return True


def verify_plaintext_tally(store: RecordStore, cache: ResultsCache, data: bytes):
    LOG_CALL()
    return verify_public_record(
        store, cache, data, 'plaintext_tally',
        msg='plaintext_tally format is valid'
    )


def verify_tally_decryption(store: RecordStore, cache: ResultsCache, data: bytes) -> PlaintextTally:
    # TODO also verify that the shares == their corresponding public record files
    # TODO and that the published shares match the ciphertext_tally? is that possible?
    LOG_CALL()
    deps = require_deps(
        plaintext_tally = require(store, cache, 'plaintext_tally'),
        all_guardian_pubkeys = verify(store, cache, 'all_guardian_pubkeys', None),
        context = require(store, cache, 'context'),
    )
    verify_decryption_with_checkmark_message(
        'plaintext_tally guardian decryption shares are valid',
        **deps
    )
    return deps['plaintext_tally']


def verify_spoiled_share(store: RecordStore, cache, data, spoiled_id, guardian_number) -> bool:
    # TODO need corresponding spoiled_ballot too?
    LOG_CALL()
    return verify_public_record(
        store, cache, data, 'spoiled_share',
        spoiled_id=spoiled_id, guardian_number=guardian_number
    )


def verify_spoiled_result(store: RecordStore, cache, data, ballot_id) -> PlaintextTally:
    # TODO spoiled_share here?
    LOG_CALL()
    deps = require_deps(
        all_guardian_pubkeys = verify(store, cache, 'all_guardian_pubkeys', None),
        context = require(store, cache, 'context'),
    )
    LOG.debug(f'deps: {deps}')
    LOG.debug('now calling spoiled_result stuff')
    spoiled_result = verify_public_record(
        store, cache, data, 'spoiled_result',
        ballot_id=ballot_id
    )
    LOG.debug(f'spoiled_result: {spoiled_result}')
    # ballot_spoiled = from_public_record(data, 'ballot_spoiled', **fmtargs),
    fmtargs = {'ballot_id': ballot_id}
    verify_decryption_with_checkmark_message(
        f'spoiled_result {fmtargs}',
        plaintext_tally=spoiled_result,
        # all_guardian_pubkeys=deps['all_guardian_pubkeys'],
        # context=deps['context'],
        **deps
    )
    return spoiled_result


def verify_all_guardian_pubkeys(store: RecordStore, cache: ResultsCache, data: bytes) -> dict[GuardianId, ElectionPublicKey]:
    LOG_CALL()
    assert data is None, "expect no data for all_guardian_pubkeys"
    deps1 = require_deps(
        ceremony_details = require(store, cache, 'ceremony_details'),
    )
    LOG.debug(f'deps1: {deps1}')
    n_guardians = deps1['ceremony_details'].number_of_guardians
    deps2 = require_deps(**{
        f'guardian_{n}': require(store, cache, 'guardian_pubkey', guardian_number=n)
        for n in range(1, n_guardians+1)
    })
    LOG.debug(f'deps2: {deps2}')
    return deps2


def verify_all_ballots_submitted(store: RecordStore, cache: ResultsCache, data: bytes) -> list[SubmittedBallot]:
    LOG_CALL()
    fmtargs_list = list_submitted_ballot_fmtargs(data) # TODO update
    LOG.info(f'\nVerifying {len(fmtargs_list)} submitted ballots:')
    deps = require_deps(**{
        fmtargs['ballot_id']: require(store, cache, 'ballot_submitted', **fmtargs)
        for fmtargs in fmtargs_list
    })
    return deps.values()

def verify_all_ballots_spoiled(store: RecordStore, cache: ResultsCache, data: bytes) -> list[SubmittedBallot]:
    LOG_CALL()
    fmtargs_list = list_spoiled_ballot_fmtargs(data) # TODO update
    LOG.info(f'\nVerifying {len(fmtargs_list)} spoiled ballots:')
    deps = require_deps(**{
        fmtargs['ballot_id']: require(store, cache, 'ballot_spoiled', **fmtargs)
        for fmtargs in fmtargs_list
    })
    return deps.values()

def verify_all_ballots_cast(store: RecordStore, cache: ResultsCache, data: bytes) -> list[SubmittedBallot]:
    LOG_CALL()
    fmtargs_list = list_cast_ballot_fmtargs(data) # TODO update
    LOG.info(f'\nVerifying {len(fmtargs_list)} cast ballots:')
    deps = require_deps(**{
        fmtargs['ballot_id']: require(store, cache, 'cast_notice', **fmtargs)
        for fmtargs in fmtargs_list
    })
    return deps.values()

def verify_all_spoiled_results(store: RecordStore, cache: ResultsCache, data: bytes) -> list[PlaintextTally]:
    LOG_CALL()
    fmtargs_list = list_spoiled_ballot_fmtargs(data) # TODO update
    LOG.info(f'\nVerifying {len(fmtargs_list)} spoiled ballot decyptions:')
    deps = require_deps(**{
        fmtargs['ballot_id']: require(store, cache, 'spoiled_result', **fmtargs)
        for fmtargs in fmtargs_list
    })
    return deps.values()


def verify_build_election(store: RecordStore, cache: ResultsCache, data: bytes) -> \
    tuple[
        ElectionConstants,
        InternalManifest,
        CiphertextElectionContext
    ]:
    LOG_CALL()
    deps = require_deps(
        ceremony_details = require(store, cache, 'ceremony_details'),
        manifest = require(store, cache, 'manifest'),
        joint_key = require(store, cache, 'joint_key'),
    )
    return build_election(
        deps['ceremony_details'],
        deps['manifest'],
        deps['joint_key'],
    )


def verify_constants(store: RecordStore, cache: ResultsCache, data: bytes) -> ElectionConstants:
    LOG_CALL()
    deps = require_deps(
        build_election = verify(store, cache, 'build_election', None),
    )
    constants = with_checkmark_message(
        'constants',
        lambda: deps['build_election'][0],
    )
    return constants


def verify_internal_manifest(store: RecordStore, cache: ResultsCache, data: bytes) -> InternalManifest:
    LOG_CALL()
    deps = require_deps(
        build_election = verify(store, cache, 'build_election', None),
    )
    # (_, internal_manifest, _) = deps['build_election']
    internal_manifest = with_checkmark_message(
        'internal_manifest',
        lambda: deps['build_election'][1],
    )
    return internal_manifest


# TODO this is never called, because the context cid never arrives?
def verify_context(store: RecordStore, cache: ResultsCache, data: bytes) -> CiphertextElectionContext:
    LOG_CALL()
    deps = require_deps(
        build_election = verify(store, cache, 'build_election', None),
    )
    LOG.debug(f'context deps: {deps}')
    context = with_checkmark_message(
        'context',
        lambda: deps['build_election'][2],
    )
    return context


def verify_all_guardian_backups(store: RecordStore, cache: ResultsCache, data: bytes) -> list[ElectionPartialKeyBackup]:
    LOG_CALL()
    assert data is None, "expect no data for all_guardian_backups"
    deps1 = require_deps(
        ceremony_details = require(store, cache, 'ceremony_details'),
    )
    # n_guardians = deps1['ceremony_details'].number_of_guardians
    fmtargs_list = store.list_guardian_backup_fmtargs()
    deps2 = require_deps(**{
        target_fmtargs_to_basename('guardian_backup', **fmtargs):
            require(store, cache, 'guardian_backup', **fmtargs)
        for fmtargs in fmtargs_list
    })
    return deps2.values()


def verify_all_guardian_verifications(store: RecordStore, cache: ResultsCache, data: bytes):
    LOG_CALL()
    assert data is None, "expect no data for all_guardian_verifications"
    deps1 = require_deps(
        ceremony_details = require(store, cache, 'ceremony_details'),
    )
    fmtargs_list = store.list_guardian_verification_fmtargs()
    verifications = [
        require(store, cache, 'guardian_verification', **fmtargs)
        for fmtargs in fmtargs_list
    ]
    return verifications


def verify_gather_ceremony(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    LOG.info('\nVerifying key ceremony:')
    deps = require_deps(
        ceremony_details = require(store, cache, 'ceremony_details'),
        all_guardian_pubkeys = verify(store, cache, 'all_guardian_pubkeys', None),
        all_guardian_backups = verify(store, cache, 'all_guardian_backups', None),
        all_guardian_verifications = verify(store, cache, 'all_guardian_verifications', None),

        # this is sometimes called part of the ceremony,
        # but i prefer putting it in 3_constants because admin does it
        # joint_key = require(store, cache, 'joint_key'),
    )
    return True


# TODO verify_gather_ceremony?


# TODO figure out a less confusing name for this... final details? specifics?
# TODO then rename to match in other scripts too
def verify_gather_constants(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    LOG.info('\nVerifying election constants:')
    deps = require_deps(
        joint_key = require(store, cache, 'joint_key'),
        constants = require(store, cache, 'constants'),
        internal_manifest = verify(store, cache, 'internal_manifest'),
        context = require(store, cache, 'context'),
    )
    return True


def verify_gather_config(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        gather_announce = verify(store, cache, 'gather_announce', None),
        manifest        = require(store, cache, 'manifest'),
        gather_ceremony = verify(store, cache, 'gather_ceremony', None),
        gather_constants = verify(store, cache, 'gather_constants', None),
        all_devices = verify(store, cache, 'all_devices', None),
    )
    return True


def verify_n_spoiled_decrypted(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        all_ballots_spoiled = verify(store, cache, 'all_ballots_spoiled', None),
        all_spoiled_results = verify(store, cache, 'all_spoiled_results', None),
    )
    n_spoiled = len(deps['all_ballots_spoiled'])
    n_result  = len(deps['all_spoiled_results'])
    return verify_assertion(
        f'{n_spoiled} ballots spoiled = {n_result} ballots decrypted',
        n_spoiled == n_result,
    )


def verify_n_cast_spoiled_submitted(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        all_ballots_cast      = verify(store, cache, 'all_ballots_cast', None),
        all_ballots_spoiled   = verify(store, cache, 'all_ballots_spoiled', None),
        all_ballots_submitted = verify(store, cache, 'all_ballots_submitted', None),
    )
    n_cast      = len(deps['all_ballots_cast'])
    n_spoiled   = len(deps['all_ballots_spoiled'])
    n_submitted = len(deps['all_ballots_submitted'])
    return verify_assertion(
        f'{n_cast} ballots cast + {n_spoiled} ballots spoiled = {n_submitted} ballots submitted',
        n_cast + n_spoiled == n_submitted,
    )


def verify_set_spoiled_decrypted(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        all_ballots_spoiled = verify(store, cache, 'all_ballots_spoiled', None),
        all_spoiled_results = verify(store, cache, 'all_spoiled_results', None),
    )
    spoiled_ids = set(b.object_id for b in deps['all_ballots_spoiled'])
    result_ids  = set(b.object_id for b in deps['all_spoiled_results'])
    return verify_assertion(
        'set(spoiled ballot IDs) = set(decrypted ballot IDs)',
        spoiled_ids == result_ids,
    )


def verify_set_cast_spoiled_submitted(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        all_ballots_cast      = verify(store, cache, 'all_ballots_cast', None),
        all_ballots_spoiled   = verify(store, cache, 'all_ballots_spoiled', None),
        all_ballots_submitted = verify(store, cache, 'all_ballots_submitted', None),
    )
    cast_ids      = set(b.object_id for b in deps['all_ballots_cast'])
    spoiled_ids   = set(b.object_id for b in deps['all_ballots_spoiled'])
    submitted_ids = set(b.object_id for b in deps['all_ballots_submitted'])

    missing_ids = submitted_ids.difference(cast_ids).difference(spoiled_ids)
    if len(missing_ids) > 0:
        LOG.error(f'missing cast/spoil notices: {missing_ids}')

    return verify_assertion(
        'set(cast ballot IDs) + set(spoiled ballot IDs) = set(submitted ballot IDs)',
        cast_ids.union(spoiled_ids) == submitted_ids,
    )


def verify_ballot_sets(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    "Make sure the various sets of ballot IDs match up (nothing missing or extra)"
    LOG_CALL()
    LOG.info('\nVerifying ballot ID sets:')
    deps = require_deps(
        n_spoiled_decrypted        = require(store, cache, 'n_spoiled_decrypted'),
        n_cast_spoiled_submitted   = require(store, cache, 'n_cast_spoiled_submitted'),
        set_spoiled_decrypted      = require(store, cache, 'set_spoiled_decrypted'),
        set_cast_spoiled_submitted = require(store, cache, 'set_cast_spoiled_submitted'),
    )
    return True


def verify_gather_decryptions(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        plaintext_tally = require(store, cache, 'plaintext_tally'),
        all_spoiled_results = verify(store, cache, 'all_spoiled_results', None),
    )
    return True


def verify_gather_election(store: RecordStore, cache: ResultsCache, data: bytes) -> bool:
    LOG_CALL()
    deps = require_deps(
        gather_config = require(store, cache, 'gather_config'),
        ballot_sets = require(store, cache, 'ballot_sets'),
        gather_decryptions = require(store, cache, 'gather_decryptions'),
    )
    return True


# This is a special one because it's a verification of a verification.  I'm not
# 100% sure how the protocol should handle that, but doing a separate one-off
# seems reasonable for now.
# TODO should id be ChannelId instead?
def verify_summary(store: RecordStore, cache: ResultsCache, data: bytes, verifier_id: str) -> dict:
    LOG_CALL()
    txt = data.decode('utf-8')
    summary = json.loads(txt)
    # TODO also verify some of the standard fields
    return summary


### phony target per phase, called from subscriber ###

# TODO any need for not indexed or not deployed?


def _guard_phony(data: None):
    assert data is None, f'phony target called with data: {data}'


def verify_phase_config_announce(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO use verify_gather_announcement instead here? they're the same so far
    deps = require_deps(
        # manifest         = require(store, cache, 'manifest'), # TODO move later
        ceremony_details = require(store, cache, 'ceremony_details'),
    )
    return True


def verify_phase_config_onboarding(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    deps = require_deps(
        phase_config_announce = verify(store, cache, 'phase_config_announce'),
      # TODO anything important here? devices can be announced during key ceremony
    )
    return True


def verify_phase_config_ceremony_round1(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    deps = require_deps(
        phase_config_onboarding = verify(store, cache, 'phase_config_onboarding'),
    )
    return True


def verify_phase_config_ceremony_round2(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    deps = require_deps(
      phase_config_ceremony_round1 = verify(store, cache, 'phase_config_ceremony_round1'),
      guardian_backups = require(store, cache, 'guardian_backups'),
    )
    return True


def verify_phase_config_ceremony_round3(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    deps = require_deps(
      phase_config_ceremony_round2 = verify(store, cache, 'phase_config_ceremony_round2'),
      guardian_verifications = require(store, cache, 'guardian_verifications'),
    )
    return True


def verify_phase_config_ceremony_done(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO use verify_gather_ceremony instead here?
    deps = require_deps(
        phase_config_ceremony_round3 = verify(store, cache, 'phase_config_ceremony_round3'),
        # TODO anything more to do here?
    )
    return True


def verify_phase_config_finalize(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    deps = require_deps(
        gather_config = verify(store, cache, 'gather_config'),
    )
    return True


def verify_phase_voting(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO write this
    deps = require_deps()
    return True


def verify_phase_results_tally(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO write this
    deps = require_deps()
    return True


def verify_phase_results_decrypt(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO write this
    deps = require_deps()
    return True


def verify_phase_verify(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO anything to verify here?
    LOG.info('No verification of verify phase for now')
    return True


def verify_phase_finalize(store: RecordStore, cache: ResultsCache, data: None):
    LOG_CALL()
    _guard_phony(data)
    # TODO anything to verify here?
    LOG.info('No verification of finalize phase for now')
    return True


### main machinery ###


# TODO remove? seems like verify() with data=None would work fine?
def require(
    store: RecordStore,
    cache: ResultsCache,
    target: TargetName,
    **fmtargs
) -> Union[
    Error,
    Blocked,
    Verified
]:
    "Like verify() below, except the target has to have been verified already."
    # TODO remove? rename verify_dep or similar?
    LOG_CALL()

    kwargs_frozen = freeze_kwargs(fmtargs)
    LOG.debug(f'kwargs_frozen: {kwargs_frozen}')

    try:
        key = target_fmtargs_to_relpath(target, **fmtargs)
    except RecordTypeKeyError:
        # probably a phony target
        # TODO is there a more elegant way?
        key = target
    LOG.debug(f'key: {key}')

    if not target in cache or kwargs_frozen not in cache[target]:
        blocked = Blocked(set([key]))
        LOG.debug(f'blocked: {blocked}')
        return blocked

    return cache[target][kwargs_frozen]


# TODO is it possible to move this without circular import errors?
def verify(
    store: RecordStore,
    cache: ResultsCache,
    target: TargetName,
    data: bytes | None = None, # data not needed for phony targets
    **kwargs
) -> Union[
    Error, # TODO rename Rejected?
    Blocked,
    Verified # can be any type
]:
    """
    Main verify function that calls the others with caching etc
    `cache` is the main verification state
    `target` is the name of the target to verify, implying the verify_{target} fn
    `kwargs` are normally equivalent to "fmtargs" or the args in the record metadata
    """

    LOG_CALL()
    kwargs_frozen = freeze_kwargs(kwargs)
    LOG.debug(f'kwargs_frozen: {kwargs_frozen}')

    # Memoize
    # This could sort of be done using functools.cache,
    # except that wouldn't also accumulate errors.
    if target in cache:
        if kwargs_frozen in cache[target]:
            result = cache[target][kwargs_frozen]
            return result

    # Find and call the verify_ function, capturing logs + errors.
    fn_name = f'verify_{target}'
    LOG.debug(f'fn_name: {fn_name}')
    verify_fn = globals().get(fn_name, None)
    if verify_fn is None:
        raise ValueError(f"Verify fn not found for target: {target}")
    with CaptureLog(level=logging.DEBUG) as log2:
        try:
            result = verify_fn(store, cache, data, **kwargs)
        except BlockedBy as b:
            return Blocked(b.keys)
        except Exception as e:
            tb = traceback.format_exc()
            msgs = [str(e), tb]
            msgs.append(log2.getvalue().strip())
            result = Error(' '.join(msgs).strip())
            # print(f'err during {verify_fn.__name__}: "{result}"')

    # Cache result
    # This is skipped when blocked.
    if not target in cache:
        cache[target] = {}
    cache[target][kwargs_frozen] = result

    return result
