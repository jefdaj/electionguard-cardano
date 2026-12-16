from dataclasses import replace, is_dataclass
from deepdiff import DeepDiff
import inspect
# from .plutus.types import *
import logging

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
