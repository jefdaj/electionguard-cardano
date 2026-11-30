from .types import *
from . import dag # for looking up verify_* fns
from typing import Union
import traceback

# TODO unify this with current core.records code
from ..old_utils import from_public_record, CaptureLog

from electionguard.election import CiphertextElectionContext
from electionguard.guardian import GuardianId
from electionguard.key_ceremony import ElectionPublicKey
from electionguard.tally import PlaintextTally

# from electionguard_verify import *

import logging
LOG = logging.getLogger(__name__)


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
        # else drop the non-errors (TODO is this right?)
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


# TODO rename?
def verify_public_record(
    cache: ResultsCache,
    target: TargetName,
    data: bytes,
    **fmtargs
) -> Union[Blocked, Error, Verified]:
    "Wrap decode_record_data with verification stuff."
    # TODO rewrite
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
        metadata = targetargs_to_metadata(target, **fmtargs)
        LOG.debug(f'metadata: {metadata}')
        result = with_checkmark_message(
            msg,
            # lambda: from_public_record(pubdir, target, **fmtargs),
            # lambda: store.load_verified_target_by_name_and_args(target, **fmtargs)
            lambda: decode_record_data(metadata, data)
        )
        return result
    except Exception as e:
        raise


def verify(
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
    verify_fn = getattr(dag, fn_name, None) # look up in the dag module
    if verify_fn is None:
        raise ValueError(f"Verify fn not found for target: {target}")
    with CaptureLog(level=logging.DEBUG) as log2:
        try:
            result = verify_fn(cache, data, **kwargs)
        except BlockedBy as b:
            return Blocked(b.targets)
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
