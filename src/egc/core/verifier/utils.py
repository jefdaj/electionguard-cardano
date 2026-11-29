from .types import *
from typing import Union

# TODO unify this with current core.records code
from ..old_utils import from_public_record

from electionguard.election import CiphertextElectionContext
from electionguard.guardian import GuardianId
from electionguard.key_ceremony import ElectionPublicKey
from electionguard.tally import PlaintextTally

from collections import deque
from dataclasses import dataclass

# from electionguard_verify import *

import logging
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Blocked:
    """Returned by verify() in place of a result when a target can't be checked yet."""
    keys: frozenset[RecordMetadataRelpath]


# TODO similar Failed class that returns error(s)?


class BlockedBy(Exception):
    """Raised by verify_deps after all its args have been evaluated."""
    def __init__(self, keys):
        self.keys = frozenset(keys)
        super().__init__(f"waiting on {len(self.keys)} keys")


# from https://stackoverflow.com/a/2704866
def freeze_kwargs(kwargs):
    return tuple(sorted(kwargs.items()))

def unfreeze_kwargs(frozen_kwargs):
    return dict(frozen_kwargs)

def with_checkmark_message(msg, fn_call):
    try:
        result = fn_call()
        LOG.info(f'✅ {msg}')
        return result
    except Exception as e:
        LOG.error(f'❌ {msg}')
        raise


def verify_deps(**deps):
    "Make a target fail when one or more of its deps does, or wait if any are pending"
    errors = {}
    blocked_keys = set()
    for (k, v) in deps.items():
        if isinstance(v, dict):
            for (k2, v2) in v.items():
                if isinstance(v2, Error):
                    errors.setdefault(k, {})[k2] = v2
                elif isinstance(v2, Blocked):
                    blocked_keys |= v2.targets
        elif isinstance(v, Error):
            errors[k] = v
        elif isinstance(v, Blocked):
            blocked_keys |= v.targets
        # else drop the non-errors
    if errors:
        error_keys = ', '.join(sorted(errors.keys()))
        raise DependencyError(f'dependencies failed: {error_keys}')
    if blocked_keys:
        raise BlockedBy(blocked_keys)
    return deps


def verify_decryption_with_checkmark_message(
    msg: str,
    plaintext_tally: PlaintextTally,
    all_guardian_pubkeys: dict[GuardianId, ElectionPublicKey],
    context: CiphertextElectionContext,
) -> bool:
    def verify_closure():
        result = verify_decryption(plaintext_tally, all_guardian_pubkeys, context)
        if not result.verified:
            raise Exception(result.message)
        return True
    return with_checkmark_message(msg, verify_closure)

def verify_assertion(msg, assertion):
    # wrapper is required because you can't `assert` inside a lambda
    def assertion_fn():
        try:
            assert assertion
        except AssertionError as e:
            raise Exception(f'false: {msg}')
    return with_checkmark_message(msg, assertion_fn)

def verify_public_record(
    results: ResultsCache,
    # pubdir: str,
    store: RecordStore,
    target: TargetName,
    **fmtargs
) -> Union[Error, Success]:
    "Wrap from_public_record with verification stuff"
    try:
        # If one of the kwargs is explicitly msg, that should be used.
        msg = fmtargs.pop('msg')
    except:
        # Otherwise, use target + fmtargs if any, and otherwise just target
        if len(fmtargs) == 0:
            msg = target
        else:
            msg = f'{target} {fmtargs}'
    try:
        result = with_checkmark_message(
            msg,
            # lambda: from_public_record(pubdir, target, **fmtargs),
            lambda: store.load_verified_target_by_name_and_args(target, **fmtargs)
        )
        return result
    except Exception as e:
        raise

def verify_target(
    results: ResultsCache,
    # pubdir: str,
    store: RecordStore,
    # log: logging.Logger,
    target: TargetName,
    **kwargs
):
    """
    Main verify function that calls the others with caching etc
    `results` is the main verification state
    `store` is the RecordStore for fetching previously verified data
    `pubrec` is a key in the PUBLIC_RECORDS map
    """

    kwargs_frozen = freeze_kwargs(kwargs)

    # memoize
    # note this could sort of be done using functools.cache,
    # except that wouldn't also accumulate errors
    if target in results:
        if kwargs_frozen in results[target]:
            result = results[target][kwargs_frozen]
            return result

    # find and call the verify_ function,
    # capturing logs + errors
    # verify_fn = globals()[f'verify_{target}']
    verify_fn = getattr(dag, target, None)
    if verify_fn is None:
        raise ValueError(f"Unknown verifier: {target}")
    with CaptureLog(level=logging.DEBUG) as log2:
        try:
            result = verify_fn(results, store, **kwargs)
        except BlockedBy as w:
            return Blocked(w.targets)
        except Exception as e:
            msgs = [str(e)]
            msgs.append(log2.getvalue().strip())
            result = Error(' '.join(msgs).strip())
            # print(f'err during {verify_fn.__name__}: "{result}"')

    # cache result
    if not target in results:
        results[target] = {}
    results[target][kwargs_frozen] = result

    return result


