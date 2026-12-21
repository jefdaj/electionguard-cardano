from io import StringIO
from dataclasses import replace, is_dataclass
from deepdiff import DeepDiff
import inspect
# from .plutus.types import *
import logging
# from typing import Optional

import electionguard as eg
# from electionguard.constants import ElectionConstants, get_constants
# from electionguard import constants as egcs
# from electionguard.election import CiphertextElectionContext
# from electionguard.manifest import Manifest, InternalManifest, Language
# from electionguard import manifest as egm
# from electionguard.utils import get_optional
from electionguard_tools.helpers.election_builder import ElectionBuilder
# from electionguard.key_ceremony import (CeremonyDetails, ElectionJointKey,ElectionKeyPair,ElectionPublicKey,ElectionPartialKeyBackup,ElectionPartialKeyVerification,combine_election_public_keys, generate_election_key_pair,generate_election_partial_key_backup,verify_election_partial_key_backup)
# from electionguard import key_ceremony as egkc


def make_log_call(log_fn):
    def log_call():
    	# Logs the name of the current function or method for debugging.
        frame = inspect.currentframe()
        try:
            caller = frame.f_back if frame else None
            name = caller.f_code.co_qualname if caller else "<unknown>"
            log_fn(name)
        finally:
            del frame
    return log_call


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def reverse_lookup(dct: dict, val: str):
    for (k, v) in dct.items():
        if v == val:
            return k
    raise KeyError(f'no key found with val "{str}"') # TODO ValueError? Something else?


# monkeypatch to work around:
# https://github.com/qlustered/deepdiff/issues/472
# TODO contribute upstream
import deepdiff.model as _dm
_orig = _dm.stringify_element
def _patched(param, quote_str=None):
    if isinstance(param, bytes):
        param = repr(param)  # keeps b'...' readable rather than mangling it
    return _orig(param, quote_str=quote_str)
_dm.stringify_element = _patched

def safe_deepdiff(a, b, *args, **kwargs):
    # Just makes sure we apply the patch before using.
    return DeepDiff(a, b, *args, **kwargs)

def deep_replace(obj, path, value):
    "Usage: new = deep_replace(root, 'a.b.c', 42)"
    key, _, rest = path.partition(".")
    if rest:
        value = deep_replace(getattr(obj, key), rest, value)
    return replace(obj, **{key: value})


# TODO make a log utils module?
# based on:
# docs.python.org/3/howto/logging-cookbook.html#using-a-context-manager-for-selective-logging
# gist.github.com/66Ton99/b13c2867adef506554a4
class CaptureLog:

    def __init__(self, level=None, close=True):
        self.logger = logging.getLogger('electionguard') # TODO others?
        self.log_buffer = StringIO()
        self.handler = logging.StreamHandler(self.log_buffer)
        self.level = level
        self.close = close

    def __enter__(self):

        # remove original handlers and add the temporary one
        self.old_handlers = list(h for h in self.logger.handlers)
        self.logger.handlers.clear()
        self.logger.addHandler(self.handler)

        if self.level is not None:
            self.old_level = self.logger.level
            self.logger.setLevel(self.level)

        # for use within the context manager block
        return self.log_buffer

    def __exit__(self, et, ev, tb):
        if self.level is not None:
            self.logger.setLevel(self.old_level)
        if self.close:
            self.handler.close()

        # remove temporary handler and put back the originals
        self.logger.handlers.clear()
        for h in self.old_handlers:
            self.logger.addHandler(h)

        # implicit return of None => don't swallow exceptions


### election utils used by both nodes and verifier ###
# TODO where should they actually live?


def build_election(
    details: eg.CeremonyDetails,
    manifest: eg.Manifest,
    joint_key: eg.ElectionJointKey
) -> tuple[
    eg.ElectionConstants,
    eg.InternalManifest,
    eg.CiphertextElectionContext
]:
    LOG_CALL()

    election_builder = ElectionBuilder(
        details.number_of_guardians,
        details.quorum,
        manifest,
    )

    # LATER add this using IPFS
    # if verification_url is not None:
    #     election_builder.add_extended_data_field(
    #         self.VERIFICATION_URL_NAME, verification_url
    #     )

    # click.echo("Creating context and internal manifest")

    # from electionguard_tools/factories/election_factory
    election_builder.set_public_key(
        eg.get_optional(joint_key).joint_public_key
    )
    election_builder.set_commitment_hash(
        eg.get_optional(joint_key).commitment_hash
    )
    LOG.debug(f'election_builder: {election_builder}')

    internal_manifest: eg.InternalManifest
    context:           eg.CiphertextElectionContext
    constants:         eg.ElectionConstants
    internal_manifest, context = eg.get_optional(election_builder.build())
    constants = eg.get_constants()

    return (constants, internal_manifest, context)


# def submit_ballot_to_box(
#     ballot: eg.CiphertextBallot,
#     state: eg.BallotBoxState,
#     internal_manifest: eg.InternalManifest,
#     context: eg.CiphertextElectionContext,
#     store: eg.DataStore,
# ) -> Optional[eg.SubmittedBallot]:
#     """Copied from electionguard ballot_box.py, and check for existing ballots
#     altered to accept if the previous state was 999 UNKNOWN.
# 
#     Submit a ballot within the context of a specified election and against an existing data store
#     Verified that the ballot is valid for the election `internal_manifest` and `context` and
#     that the ballot has not already been cast or spoiled.
#     :return: a `SubmittedBallot` or `None` if there was an error
#     """
#     LOG_CALL()
# 
#     if not eg.ballot_is_valid_for_election(ballot, internal_manifest, context, True):
#         LOG.warning(f"ballot: {ballot.object_id} failed validity check")
#         return None
# 
#     existing_ballot = store.get(ballot.object_id)
#     if existing_ballot is not None:
#         assert ballot.state is not eg.BallotBoxState.UNKNOWN, f'Ballot added twice in UNKNOWN state: {ballot}'
#         if existing_ballot.state is not eg.BallotBoxState.UNKNOWN:
#             LOG.warning(
#                 f"error accepting ballot, {ballot.object_id} already exists with state: {existing_ballot.state}"
#             )
#             # TODO raise error here?
#             return None
#         else:
#             LOG.debug(f'Updating {ballot.object_id} state to {ballot.state}')
# 
#     # TODO: ISSUE #56: check if the ballot includes the nonce, and regenerate the proofs
#     # TODO: ISSUE #56: check if the ballot includes the proofs, if it does not include the nonce
# 
#     ballot_box_ballot = eg.submit_ballot(ballot, state)
# 
#     store.set(ballot_box_ballot.object_id, ballot_box_ballot)
#     return store.get(ballot_box_ballot.object_id)
