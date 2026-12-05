# Old utils.py from M1 + M2 code.
# Everything in here should be rewritten or at least rearranged to match current conventions.
# TODO especially to match core.records to/from files, metadata, etc

# TODO remove unused imports
from electionguard import serialize
from electionguard.ballot import (PlaintextBallot,PlaintextBallotSelection,PlaintextBallotContest,SubmittedBallot,CiphertextBallot)
from electionguard.ballot_box import (BallotBoxState)
from electionguard.constants import ElectionConstants, get_constants
from electionguard.data_store import DataStore
from electionguard.decryption import (compute_decryption_share,compute_decryption_share_for_ballot)
from electionguard.decryption_share import DecryptionShare
from electionguard.election import CiphertextElectionContext
from electionguard.encrypt import EncryptionDevice, EncryptionMediator, contest_from, generate_device_uuid
from electionguard.key_ceremony import (CeremonyDetails, ElectionJointKey,ElectionKeyPair,ElectionPublicKey,ElectionPartialKeyBackup,ElectionPartialKeyVerification,combine_election_public_keys, generate_election_key_pair,generate_election_partial_key_backup,verify_election_partial_key_backup)
from electionguard.manifest import Manifest, InternalManifest, Language
from electionguard.tally import (CiphertextTally,PublishedCiphertextTally,PlaintextTally)
from electionguard.type import GuardianId, BallotId
from electionguard.utils import get_optional
from electionguard_tools.helpers.election_builder import ElectionBuilder
from os import makedirs, listdir
from os.path import join, splitext
from pprint import pprint
from typing import Dict, List, Tuple, Optional
import json
import uuid
from dataclasses import dataclass, field


# hide INFO dumps of crypto from elgamal.py
# TODO option to log them somewhere else instead?
import logging
logging.getLogger('electionguard').setLevel(logging.WARNING)


### list all expected fmtargs for artifacts of a given type ###

def list_device_numbers(public_dir: str):
    # TODO list the IDs instead?
    device_dir = join(public_dir, PUBLIC_RECORDS['device'][1])
    # TODO can this fail? there should always be at least one device
    names = [splitext(n)[0].split('_')[-1] for n in listdir(device_dir)]
    numbers = [int(name) for name in names]
    return sorted(numbers)

def list_ballot_ids(id_list_dir):
    # TODO catch FileNotFoundError here? may not always want to swallow it
    return [
        splitext(n)[0]
        for n in listdir(id_list_dir)
        if n.startswith('ballot-') # TODO remove? may only be relevant for vim swapfiles
    ]

def list_submitted_ballot_fmtargs(public_dir):
    submitted_dir = join(public_dir, PUBLIC_RECORDS['ballot_submitted'][1])
    try:
        ids = list_ballot_ids(submitted_dir)
    except FileNotFoundError:
        # probably there were no ballots at all
        ids = []
    return [{'ballot_id': i} for i in ids]

def list_cast_ballot_fmtargs(public_dir):
    cast_dir = join(public_dir, PUBLIC_RECORDS['cast_notice'][1])
    try:
        ids = list_ballot_ids(cast_dir)
    except FileNotFoundError:
        # probably there were no cast ballots
        ids = []
    return [{'ballot_id': i} for i in ids]

def list_spoiled_ballot_fmtargs(public_dir):
    spoiled_dir = join(public_dir, PUBLIC_RECORDS['ballot_spoiled'][1])
    try:
        ids = list_ballot_ids(spoiled_dir)
    except FileNotFoundError:
        # probably there were no spoiled ballots
        ids = []
    return [{'ballot_id': i} for i in ids]

def list_guardian_pubkey_fmtargs(public_dir, n_guardians):
    fmtargs_list = []
    for n in range(1, n_guardians+1):
        fmtargs_list.append({'guardian_id': f'guardian_{n}'})
    return fmtargs_list

def list_guardian_backup_fmtargs(public_dir, n_guardians):
    fmtargs_list = []
    for n in range(1, n_guardians+1):
        guardian_id = f'guardian_{n}'
        for backup_order in range(1, n_guardians+1):
            if backup_order == n:
                continue
            fmtargs_list.append({
                'guardian_id': guardian_id,
                'backup_order': backup_order
            })
    return fmtargs_list

def list_guardian_verification_fmtargs(public_dir, n_guardians):
    return list_guardian_backup_fmtargs(public_dir, n_guardians)


### load sets of files ###

# you probably want the cast or spoiled versions below
def load_ballots(
        public_dir: str,
        id_list_dir: str,
        state: Optional[BallotBoxState]
        ) -> List[SubmittedBallot]:
    ballot_ids = list_ballot_ids(id_list_dir)
    ballots = [
        from_public_record(public_dir, 'ballot_submitted', ballot_id=bid)
        for bid in ballot_ids
    ]
    # TODO is this right? seems too simple and hacky
    if state is not None:
        for b in ballots:
            b.state = state
    return ballots

# mainly for checking that the cast + spoiled ones add up to the total
def load_submitted_ballots(public_dir: str) -> List[SubmittedBallot]:
    submitted_dir = join(public_dir, PUBLIC_RECORDS['ballot_submitted'][1])
    try:
        return load_ballots(public_dir, submitted_dir, None)
    except FileNotFoundError:
        # probably no submitted ballots
        return []

def load_cast_ballots(public_dir: str) -> List[SubmittedBallot]:
    cast_dir = join(public_dir, PUBLIC_RECORDS['cast_notice'][1])
    try:
        return load_ballots(public_dir, cast_dir, BallotBoxState.CAST)
    except FileNotFoundError:
        # no cast ballots
        return []

def load_spoiled_ballots(public_dir: str) -> List[SubmittedBallot]:
    spoiled_dir = join(public_dir, PUBLIC_RECORDS['ballot_spoiled'][1])
    try:
        return load_ballots(public_dir, spoiled_dir, BallotBoxState.SPOILED)
    except FileNotFoundError:
        # no spoiled ballots
        return []

def load_spoiled_results(public_dir: str) -> List[PlaintextTally]:
    spoiled_dir = join(public_dir, PUBLIC_RECORDS['spoiled_result'][1])
    try:
        spoiled_ids = [
            splitext(n)[0]
            for n in listdir(spoiled_dir)
            if n.startswith('ballot-')
        ]
    except FileNotFoundError:
        spoiled_ids = []
    spoiled_results = [
        from_public_record(public_dir, 'spoiled_result', ballot_id=i)
        for i in spoiled_ids
    ]
    return spoiled_results

def load_guardian_pubkeys(public_dir: str) -> List[ElectionPublicKey]:
    # for now, we just assume they're named sequentially
    # TODO come up with a cleaner way
    guardian_pubkeys: List[ElectionPublicKey] = []
    guardian_number = 0
    while True:
        guardian_number += 1
        try:
            pubkey = from_public_record(
                public_dir, 'guardian_pubkey',
                guardian_id=f'guardian_{guardian_number}'
            )
            guardian_pubkeys.append(pubkey)
        except FileNotFoundError:
            break
    assert len(guardian_pubkeys) > 0
    return guardian_pubkeys

def load_guardian_pubkeys_dict(public_dir: str) -> Dict[GuardianId, ElectionPublicKey]:
    pubkeys_list = load_guardian_pubkeys(public_dir)
    pubkeys_dict = {key.owner_id: key for key in pubkeys_list}
    return pubkeys_dict

def load_designated_backups(
        public_dir: str,
        guardian_id: GuardianId) -> Dict[str, ElectionPartialKeyBackup]:
    # same as above: assume they're named sequentially
    designated_backups: Dict[str, ElectionPartialKeyBackup] = {}
    guardian_number = int(guardian_id.split('_')[-1])
    backup_order = 0
    while True:
        backup_order += 1
        if backup_order == guardian_number:
            continue # skip self
        try:
            backup = from_public_record(
                public_dir, 'guardian_backup',
                guardian_id=f'guardian_{backup_order}',
                backup_order=guardian_number
            )
            designated_backups[backup.owner_id] = backup
        except FileNotFoundError:
            break
    assert len(designated_backups) > 0
    return designated_backups

# you probably want the tally or spoiled ballot specific versions below
def load_decryption_shares(
        share_type: str,
        public_dir: str,
        guardian_count: int,
        **fmtargs
    ) -> Dict[GuardianId, DecryptionShare]:
    shares = {}
    # we assume they're sequential, but not necessarily all present
    # TODO should the earlier fns work that way too?
    for n in range(1, guardian_count + 1):
        guardian_id = f'guardian_{n}'
        try:
            share = from_public_record(
                public_dir, share_type,
                guardian_id=guardian_id,
                **fmtargs
            )
            shares[guardian_id] = share
        except FileNotFoundError:
            print(f'WARNING {guardian_id} tally share missing')
    # assert len(shares) > 0

    # This shouldn't be required, but the ElectionGuard code actually goes into
    # an infinite loop if you try to decrypt with fewer than all the shares
    # available. OK for a demo but obviously not production.
    # TODO is there an easy workaround besides failing early?
    assert len(shares) == guardian_count

    return shares

def load_tally_shares(public_dir, guardian_count):
    return load_decryption_shares(
        'tally_share', public_dir, guardian_count
    )

def load_spoiled_shares(public_dir, guardian_count, spoiled_id):
    return load_decryption_shares(
        'spoiled_share', public_dir, guardian_count,
        spoiled_id=spoiled_id
    )


### build electionguard objects ###

# TODO rewrite, and make it uniform for building + verifying
def build_election(
            details: CeremonyDetails,
            manifest: Manifest,
            joint_key: ElectionJointKey
        ) -> Tuple[
            ElectionConstants,
            InternalManifest,
            CiphertextElectionContext
        ]:

    election_builder = ElectionBuilder(
        details.number_of_guardians,
        details.quorum,
        manifest,
    )

    # TODO add this using IPFS later
    # if verification_url is not None:
    #     election_builder.add_extended_data_field(
    #         self.VERIFICATION_URL_NAME, verification_url
    #     )

    # click.echo("Creating context and internal manifest")

    # from electionguard_tools/factories/election_factory
    election_builder.set_public_key(
        get_optional(joint_key).joint_public_key
    )
    election_builder.set_commitment_hash(
        get_optional(joint_key).commitment_hash
    )

    internal_manifest: InternalManifest
    context:           CiphertextElectionContext
    constants:         ElectionConstants
    internal_manifest, context = get_optional(election_builder.build())
    constants = get_constants()

    return (constants, internal_manifest, context)


# TODO rewrite if needed for below
# TODO name something clearer in the context of referendum questions?
def find_candidate_id(manifest: Manifest, candidate_name: str) -> Optional[str]:
    candidate_name_en = Language(language='en', value=candidate_name)
    for candidate in manifest.candidates:
        for name_variant in candidate.name.text:
            if name_variant == candidate_name_en:
                return candidate.object_id
    return None


# TODO rewrite
# TODO might as well make it uniform for building + verifying too, right?
def build_ballot(
        manifest: Manifest,
        candidate_name: str,
    ) -> PlaintextBallot:

    ballot_id = f"ballot-{uuid.uuid1()}"
    style_id  = 'ballot-style-01'

    candidate_id = find_candidate_id(manifest, candidate_name)
    selection_id = f'{candidate_id}-selection' # TODO clean this up!

    # TODO any reason to include the non-chosen selections too here?
    #      the example data sometimes does
    selections = [
        PlaintextBallotSelection(
            vote=1,
            is_placeholder_selection=False,
            object_id=selection_id
        )
    ]

    contests = [
        PlaintextBallotContest(
            object_id="referendum-pineapple",
            ballot_selections=selections
        )
    ]

    ballot = PlaintextBallot(ballot_id, style_id, contests)

    return ballot
