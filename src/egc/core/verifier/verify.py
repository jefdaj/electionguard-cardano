from .utils import freeze_kwargs
from ..plutus.types import record as r
from ..plutus.types import ChannelId
from .types import *
from . import dag # for looking up verify_* functions
from .utils import make_log_call
from pathlib import Path

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)

# TODO version of verify_public_record here that starts from the record metadata directly?


# ---------------------------------------------------------------------------
# Stateful verifier
# ---------------------------------------------------------------------------


# TODO use relpaths instead of tuple sof target name, args
# TODO keep main results cache here, but also update store with record states as you go

class Verifier:
    """Stateful verifier for use in a node."""


    def __init__(self, store: RecordStore, verifier_id: ChannelId):
        LOG_CALL()

        # Used to keep the sets of records per state updated for a future UI.
        # TODO is previously verified data also needed?
        self.store = store

        # Current state of the verifier. Should match the old whole-dir-at-once
        # state for now, so it includes all previously verified objects.
        self.cache: ResultsCache = {} # settled outcomes only

        # Keys are more or less the same as
        # RecordStore._records_pending_verify, but this one also tracks which
        # other keys are blocking a blocked one. There may temporarily be
        # unblocked keys in here (with empty blocking sets). They aren't
        # retried automatically because I don't think this needs any threading
        # etc yet. Instead callers can scan `list_unblocked` and retry those
        # keys whenever they want.
        self._blocking: dict[
            RecordMetadataRelPath, # target blocked
            tuple[
                set[RecordMetadataRelPath], # targets blocking it (may be empty)
                bytes, # data to verify once unblocked
            ]
        ]

        # For the final on-chain summary JSON.
        self.verifier_id = verifier_id


    def _accept(self, key: RecordMetadataRelPath, data: bytes):
        LOG_CALL()
        # TODO write this
        # cid = record.ipfs_cid
        # self.store.record_seen_on_chain(record) # TODO remove? should be redundant
        # self._pending[cid] = (0, 0) # TODO is this right?
        # self._fresh_q.put_nowait((cid, 0)) # then attempt promptly


    def verify_record_soon(self, key: RecordMetadataRelPath, data: bytes):
        "Called from the ipfs thread. Returns immediately."
        LOG_CALL()
        self._loop.call_soon_threadsafe(self._accept, key, data)


    def list_blocked(self) -> list[RecordMetadataRelPath]:
        LOG_CALL()
        "Keys that are still blocked."
        return sorted(
            t for (t, (deps, _))
            in self._blocking.items()
            if deps
        )


    def list_unblocked(self) -> list[tuple[RecordMetadataRelPath, bytes]]:
        """Keys that were blocked, but are now ready to retry.

        Returns the key along with the previously-passed data, which should
        have been (separately) verified to match an on-chain CID paired with
        that key in a PublicRecord.
        """
        LOG_CALL()
        return sorted(
            (t, d) for (t, (deps, d))
            in self._blocking.items()
            if not deps
        )


    # TODO verify_unblocked


    def verify_record(
            self,
            metadata: r.PublicRecordMetadata,
            data: bytes
        ) -> Union[
            Blocked,
            Error, # TODO rename Rejected?
            Verified, # any type possible here
        ]:
        """Verify one record and update the relevant state, here + in the
        RecordStore.

        Only verifies that the data is valid for the metadata given;
        caller should verify first that the data also matches the CID in the
        record.

        Called from a Subscriber callback constructed in node.py,
        or manually via the client or server app.
        """
        LOG_CALL()
        (target, fmtargs) = metadata_to_verify_info(metadata)
        LOG.debug(f'target: {target}')
        LOG.debug(f'fmtargs: {fmtargs}')
        if target in self.cache:
            return self.cache[target]  # duplicate arrival

        # outcome = run_verifier(...)  # TODO: shared try/except helper from before
        outcome = verify(self.cache, target)

        if isinstance(outcome, Blocked):
            self._blocking[target] = set(outcome.targets)
            return outcome

        self.cache[target] = outcome  # success or failure; both unblock
        for t, deps in list(self._blocked.items()):
            deps.discard(target)
            if not deps:
                del self._blocked[t]
        return outcome


    def verify_target_by_name(self, target_name: str) -> Union[Blocked, Error, Verified]:
        """Called by Subscriber in response to phase changes (gather_* phony targets).
        Returns a result, or Blocked if something is still missing.
        """
        LOG_CALL()
        return verify(self.cache, target_name)


    def summary_json(self):
        LOG_CALL()
        (successes, errors, bools) = simplify_and_partition(self.cache)
        return summarize_results_sofar(
            successes, errors, bools,
            # TODO: maybe pass self.list_blocked() for "waiting on N files" info
        )


    def save_final_summary(self):
        LOG_CALL()
        (successes, errors, bools) = simplify_and_partition(self.cache)
        # TODO: decide how to report anything still in self._blocked at the
        # end, probably as errors ("never verified: missing dependencies").
        return summarize_results_final(
            successes, errors, bools,
            records_posting_dir=self.records_posting_dir, verifier_id=self.verifier_id,
        )


    def main(self):
        """Verify and summarize all targets in an order that results in nice
        human readable printed output. Otherwise, verifying the
        `gather_election` target alone should have equivalent results.
        """
        # TODO is there any situation where this is still needed now that there are callbacks?
        LOG_CALL()

        # these partially overlap, which is fine
        self.verify_target_by_name('gather_config')
        self.verify_target_by_name('all_ballots_submitted')
        self.verify_target_by_name('all_ballots_cast')
        self.verify_target_by_name('all_ballots_spoiled')
        self.verify_target_by_name('all_spoiled_results')
        self.verify_target_by_name('ballot_sets')
        self.verify_target_by_name('gather_tally')
        self.verify_target_by_name('gather_decryptions')
        self.verify_target_by_name('gather_election')

        n_errors = self.save_final_summary()

        # TODO in the CLI, exit with n_errors? or just something non-zero when > 0
        return n_errors
