from io import StringIO
from .types import *
from typing import Union
import traceback

# TODO unify this with current core.records code
# from ..old_utils import from_public_record

from ..utils import make_log_call
from ..records import RecordStore

from electionguard.election import CiphertextElectionContext
from electionguard.guardian import GuardianId
from electionguard.key_ceremony import ElectionPublicKey
from electionguard.tally import PlaintextTally

# TODO anything else needed? verify_aggregation?
from electionguard_verify import verify_decryption
# from electionguard_verify import *

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


# from https://stackoverflow.com/a/2704866
def freeze_kwargs(kwargs):
    return tuple(sorted(kwargs.items()))


def unfreeze_kwargs(frozen_kwargs):
    return dict(frozen_kwargs)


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


def with_checkmark_message(msg, fn_call):
    try:
        result = fn_call()
        LOG.info(f'✅ {msg}')
        return result
    except Exception as e:
        LOG.error(f'❌ {msg}')
        raise


def require_deps(**deps):
    "Make a target fail when one or more of its deps does, or wait if any are pending"
    LOG_CALL()
    errors = {}
    blocked_keys = set()
    for (k, v) in deps.items():
        LOG.debug(f'k: {k}')
        LOG.debug(f'v: {v}')
        if isinstance(v, dict):
            for (k2, v2) in v.items():
                if isinstance(v2, Error):
                    errors.setdefault(k, {})[k2] = v2
                elif isinstance(v2, Blocked):
                    blocked_keys |= v2.keys
        elif isinstance(v, Error):
            errors[k] = v
        elif isinstance(v, Blocked):
            blocked_keys |= v.keys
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
    LOG_CALL()
    def verify_closure():
        result = verify_decryption(plaintext_tally, all_guardian_pubkeys, context)
        if not result.verified:
            raise Exception(result.message)
        return True
    return with_checkmark_message(msg, verify_closure)


def verify_assertion(msg, assertion):
    # wrapper is required because you can't `assert` inside a lambda
    LOG_CALL()
    def assertion_fn():
        try:
            assert assertion
        except AssertionError as e:
            raise Exception(f'false: {msg}')
    return with_checkmark_message(msg, assertion_fn)


# TODO rename?
def verify_public_record(
    store: RecordStore,  # TODO remove?
    cache: ResultsCache, # TODO remove?
    data: bytes,
    target: TargetName,
    **fmtargs
) -> Union[Blocked, Error, Verified]:
    "Wrap decode_record_data with verification stuff."
    LOG_CALL()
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
        decode_cls = target_to_decode_cls(target)
        LOG.debug(f'decode_cls: {decode_cls}')
        result = with_checkmark_message(
            msg,
            # lambda: from_public_record(pubdir, target, **fmtargs),
            # lambda: store.load_verified_target_by_name_and_args(target, **fmtargs)
            lambda: decode_record_data(decode_cls, data)
        )
        return result
    except Exception as e:
        raise

