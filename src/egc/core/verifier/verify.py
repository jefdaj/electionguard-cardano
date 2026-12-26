import logging
import queue
import threading
from collections import defaultdict, deque
from pathlib import Path
from typing import Optional, Union

from .utils import *
from .summary import (
    simplify_and_partition,
    summarize_results_sofar,
    summarize_results_final,
)
from .dag import * # TODO just verify()?
from ..plutus.types import ChannelId
from ..records import RecordStore
from .types import *
from ..utils import make_log_call


# TODO at the end, raise all blocked things as errors and summarize them too
# TODO exclude 4_verify from verifications to avoid recursively waiting on records?
# TODO sort summary dicts for stable hashes


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)

_STOP = object()     # worker shutdown sentinel
_MISSING = object()  # cache lookup default (Verified can be None)

Outcome = Union[Blocked, Error, Verified]
Key = Union[RecordMetadataRelPath, TargetName]


class Verifier:
    """Stateful verifier for use in a node.

    Data enters via verify_record_soon() (ipfs thread -> worker thread) or
    verify_record() (synchronous). Both run under self._lock, so only one
    verify() runs at a time and cache/_blocking/_waiters stay consistent.
    """

    def __init__(
            self,
            store: RecordStore,
            verifier_id: str, # TODO ChannelId?
            # records_posting_dir: Optional[Path] = None, # TODO remove and do this via store
        ):
        LOG_CALL()
        self.store = store
        self.cache: ResultsCache = {}  # final outcomes only, same format as before
        self.verifier_id = verifier_id
        # self.records_posting_dir = records_posting_dir

        # blocked key -> (unsettled keys blocking it, data to retry with)
        self._blocking: dict[Key, tuple[set[Key], bytes]] = {}
        # blocker key -> keys waiting on it (may hold stale entries)
        self._waiters: dict[Key, set[Key]] = defaultdict(set)
        self._lock = threading.RLock()

        # intake side; separate lock so the ipfs and subscriber threads never wait on verify()
        self._submit_lock = threading.Lock()
        self._seen: set[tuple[Key, Optional[str]]] = set()  # (key, cid or None for phony targets)
        self._closed = False
        self._queue: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._run, name='verifier', daemon=True)
        self._worker.start()

    # --- store hooks ---------------------------------------------------------

    def record_verified(self, key: Key, data: bytes):
        LOG_CALL()
        self.store.record_verified(key, data)

    def record_rejected(self, key: Key, data: bytes, error: Error):
        LOG_CALL()
        err_msg = error.message # so store doesn't need to import Error
        self.store.record_rejected(key, data, err_msg)

    def record_blocked(self, key: Key, blocking: set[Key]):
        LOG_CALL()
        self.store.record_blocked(key)

    # --- intake ----------------------------------------------------------------

    def verify_record_soon(self, key: Key, cid_str: str, data: bytes):
        """Called from the ipfs thread once data is known to match cid_str.
        Returns immediately; identical (key, cid) pairs are ignored."""
        LOG_CALL()
        with self._submit_lock:
            if self._closed:
                raise RuntimeError('Verifier is closed')
            if (key, cid_str) in self._seen:
                LOG.debug(f'duplicate ignored: {key} {cid_str}')
                return
            self._seen.add((key, cid_str))
            self._queue.put((key, data))

    def verify_record(self, key: Key, data: bytes) -> Outcome:
        """Synchronous version, for the client/server apps. Caller should
        already have checked data against the record's CID."""
        LOG_CALL()
        return self._verify_and_cascade(key, data)

    def verify_phony_soon(self, key: TargetName):
        """Called from Subscriber in response to phase changes. Should be able
        to be blocked and retry, same as record targets. Takes no data."""
        LOG_CALL()
        LOG.debug(f'target_name (key): {key}')
        with self._submit_lock:
            if self._closed:
                raise RuntimeError('Verifier is closed')
            if (key, None) in self._seen:
                LOG.debug(f'duplicate phony target ignored: {key}')
                return
            self._seen.add((key, None))
            self._queue.put((key, None))

    # def verify_target_by_name(self, target_name: TargetName) -> Outcome:
    #     """Called by Subscriber in response to phase changes (gather_* phony targets)."""
    #     LOG_CALL()
    #     with self._lock:
    #         return verify(self.store, self.cache, target_name, None)

    def close(self):
        """Finish all queued work (and retries it triggers), then stop the worker."""
        LOG_CALL()
        with self._submit_lock:
            if self._closed:
                return
            self._closed = True
            self._queue.put(_STOP)
        self._worker.join()
        # TODO also trigger errors for all blocked or fetching files here?
        LOG.debug('stopped verifier')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- queries -----------------------------------------------------------------

    def list_blocked(self) -> list[Key]:
        "Keys that are still blocked."
        LOG_CALL()
        with self._lock:
            return sorted(self._blocking)

    def summary_json(self) -> dict:
        LOG_CALL()
        with self._lock:
            (successes, errors, bools) = simplify_and_partition(self.cache)
        (summary, _n_errors) = summarize_results_sofar(successes, errors, bools)
        return summary

    def save_final_summary(self):
        LOG_CALL()
        with self._lock:
            (successes, errors, bools) = simplify_and_partition(self.cache)
        return summarize_results_final(
            successes, errors, bools,
            store=self.store,
            verifier_id=self.verifier_id,
        )

    def main(self):
        """Verify and summarize all targets in an order that results in nice
        human readable printed output."""
        # TODO is there any situation where this is still needed now that there are callbacks?
        LOG_CALL()
        self.close()  # drain queued records first
        for name in ('gather_config', 'all_ballots_submitted', 'all_ballots_cast',
                     'all_ballots_spoiled', 'all_spoiled_results', 'ballot_sets',
                     'gather_tally', 'gather_decryptions', 'gather_election'):
            self.verify_target_by_name(name)
        return self.save_final_summary()

    # --- internals -----------------------------------------------------------------

    @staticmethod
    def _target_of(key: Key) -> tuple[TargetName, TargetArgs]:
        LOG.debug(f'key: {key}')
        try:
            metadata = relpath_to_metadata(key)
            (target_name, fmtargs) = metadata_to_verify_info(metadata)
            return target_name, tuple(sorted(fmtargs.items()))
        except ValueError:
            # probably a phony target
            # TODO is there a more elegant way?
            return key, tuple({})

    def _cached(self, key: Key):
        name, args = self._target_of(key)
        return self.cache.get(name, {}).get(args, _MISSING)

    def _run_verify(self, target: TargetName, data: bytes | None = None, **fmtargs) -> Outcome:
        """The shared try/except helper: always returns an Outcome."""
        try:
            return verify(self.store, self.cache, target, data, **fmtargs)
        except BlockedBy as e:
            return Blocked(e.keys)
        except DependencyError as e:
            return Error(f'dependency failed: {e}')
        except Exception as e:
            LOG.exception(f'verify crashed on {target} {fmtargs}')
            return Error(f'{type(e).__name__}: {e}')

    def _run(self):
        while True:
            item = self._queue.get()
            if item is _STOP:
                return
            try:
                self._verify_and_cascade(*item)
            except Exception:
                LOG.exception(f'verifying {item[0]} failed')

    def _verify_and_cascade(self, key: Key, data: bytes | None) -> Outcome:
        with self._lock:
            outcome, ready = self._verify_one(key, data)
            work = deque(ready)
            while work:
                k, d = work.popleft()
                try:
                    _, more = self._verify_one(k, d)
                except Exception:
                    LOG.exception(f'retrying {k} failed')
                    continue
                work.extend(more)
            return outcome

    def _verify_one(self, key: Key, data: bytes | None):
        """Must hold self._lock. Returns (outcome, newly unblocked (key, data) pairs)."""
        cached = self._cached(key)
        if cached is not _MISSING and not isinstance(cached, Error):
            return cached, []  # already verified; new data for this key is ignored
        # Not seen yet, or previously rejected: a different CID gets a fresh try.

        # if data is None:
            # phony target with no args
            # TODO any other checks to do here?
            # name = key
            # args = {}
        # else:
        name, args = self._target_of(key)

        outcome = self._run_verify(name, data, **dict(args))

        if isinstance(outcome, Blocked):
            deps = {k for k in outcome.keys if self._cached(k) is _MISSING}
            if not deps:
                # All blockers already settled, so a retry would loop forever.
                outcome = Error(f'blocked only by settled keys: {sorted(outcome.keys)}')
            else:
                self._blocking[key] = (deps, data)
                for d in deps:
                    self._waiters[d].add(key)
                if data is None:
                    LOG.info(f'phony target {key} blocked by: {deps}')
                else:
                    self._safe_call(self.record_blocked, key, deps)
                return outcome, []

        # self.cache.setdefault(name, {})[args] = outcome

        self._blocking.pop(key, None)
        if isinstance(outcome, Error):
            if data is None:
                LOG.error(f'phony target {key} failed with: {outcome}')
            else:
                self._safe_call(self.record_rejected, key, data, outcome)
        else:
            if data is None:
                LOG.info(f'phony target {key} verified')
            else:
                self._safe_call(self.record_verified, key, data)
        return outcome, self._release(key)

    def _release(self, settled: Key):
        ready = []
        for k in self._waiters.pop(settled, ()):
            entry = self._blocking.get(k)
            if entry is None:
                continue  # stale
            deps, data = entry
            deps.discard(settled)
            if not deps:
                del self._blocking[k]
                ready.append((k, data))
        return ready

    @staticmethod
    def _safe_call(fn, *args):
        try:
            fn(*args)
        except Exception:
            LOG.exception(f'{fn.__name__} failed for {args[0]!r}')

