from .utils import freeze_kwargs
from ..plutus.types import record as r
from ..plutus.types import ChannelId
from .types import *
from . import dag # for looking up verify_* functions
from pathlib import Path

import logging
LOG = logging.getLogger(__name__)

# TODO version of verify_public_record here that starts from the record metadata directly?


# TODO rewrite as a class for use from a node
# def main(pubdir, log, verifier_id):
# 
#     # main program state
#     # accumulates successful result objects and error messages
#     results: ResultsCache = {}
# 
#     # these partially overlap, which is fine
#     verify(results, pubdir, log, 'gather_config')
#     verify(results, pubdir, log, 'all_ballots_submitted')
#     verify(results, pubdir, log, 'all_ballots_cast')
#     verify(results, pubdir, log, 'all_ballots_spoiled')
#     verify(results, pubdir, log, 'all_spoiled_results')
#     verify(results, pubdir, log, 'ballot_sets')
#     verify(results, pubdir, log, 'gather_tally')
#     verify(results, pubdir, log, 'gather_decryptions')
#     verify(results, pubdir, log, 'gather_election')
# 
#     (successes, errors, bools) = simplify_and_partition(results, log)
# 
#     n_errors = summarize_results(
#         successes, errors, bools,
#         pubdir, log, verifier_id,
#     )
# 
#     sys.exit(n_errors)


# ---------------------------------------------------------------------------
# Stateful verifier
# ---------------------------------------------------------------------------


# TODO use relpaths instead of tuple sof target name, args
# TODO keep main results cache here, but also update store with record states as you go

class Verifier:
    """Stateful verifier for use in a node."""


    def __init__(self, store: RecordStore, verifier_id: ChannelId):

        # Used to keep the sets of records per state updated for a future UI.
        # TODO is previously verified data also needed?
        self.store = store

        # Current state of the verifier. Should match the old whole-dir-at-once
        # state for now, so it includes all previously verified objects.
        self.results: ResultsCache = {} # settled outcomes only

        # Keys are more or less the same as
        # RecordStore._records_pending_verify, but this one also tracks which
        # other keys are blocking a blocked one. There may temporarily be
        # unblocked keys in here (with empty blocking sets). They aren't
        # retried automatically because I don't think this needs any threading
        # etc yet. Instead callers can scan `list_unblocked` and retry those
        # keys whenever they want.
        self._blocking: dict[
            RecordMetadataRelpath, # target blocked
            tuple[
                set[RecordMetadataRelPath] # targets blocking it (may be empty)
                bytes, # data to verify once unblocked
            ]
        ]

        # For the final on-chain summary JSON.
        self.verifier_id = verifier_id


    def list_blocked(self) -> list[RecordMetadataRelpath]:
        "Keys that are still blocked."
        return sorted(
            t for (t, (deps, _))
            in self._blocking.items()
            if deps
        )


    def list_unblocked(self) -> list[tuple[RecordMetadataRelpath, bytes]]:
        """Keys that were blocked, but are now ready to retry.

        Returns the key along with the previously-passed data, which should
        have been (separately) verified to match an on-chain CID paired with
        that key in a PublicRecord.
        """
        return sorted(
            (t, d) for (t, (deps, d))
            in self._blocking.items()
            if not deps
        )


    # TODO verify_unblocked


    def verify(
            self,
            metadata: r.PublicRecordMetadata,
            data: bytes
        ) -> Union[
            Rejected,
            Blocked,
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
        target = ...  # TODO: metadata -> TargetName
        if target in self.results:
            return self.results[target]  # duplicate arrival

        # outcome = run_verifier(...)  # TODO: shared try/except helper from before
        outcome = verify_target(self.results, self.store

        if isinstance(outcome, Blocked):
            self._blocking[target] = set(outcome.targets)
            return outcome

        self.results[target] = outcome  # success or failure; both unblock
        for t, deps in list(self._blocked.items()):
            deps.discard(target)
            if not deps:
                del self._blocked[t]
        return outcome


    def verify_target_by_name(self, target_name: str):
        """Called by Subscriber in response to phase changes (gather_* phony targets).
        Returns a result, or Blocked if something is still missing.
        """
        return verify(self.results, target_name)
        # Optional: if Blocked, register it in self._blocked so it gets
        # retried automatically instead of waiting for the Subscriber.


    def summary_json(self):
        (successes, errors, bools) = simplify_and_partition(self.results)
        return summarize_results_sofar(
            successes, errors, bools,
            # TODO: maybe pass self.list_blocked() for "waiting on N files" info
        )


    def save_final_summary(self):
        (successes, errors, bools) = simplify_and_partition(self.results)
        # TODO: decide how to report anything still in self._blocked at the
        # end, probably as errors ("never verified: missing dependencies").
        return summarize_results_final(
            successes, errors, bools,
            records_posting_dir=self.records_posting_dir, verifier_id=self.verifier_id,
        )


# @click.command("verify")
# @click.option(
#     "--public-dir",
#     prompt="Public records directory",
#     help="The location of a directory into which will be placed all public records. "
#     + "This folder should be protected. Existing files will be overwritten.",
#     type=click.Path(exists=False, dir_okay=True, file_okay=False, resolve_path=True),
# )
# @click.option(
#     "--verifier-id",
#     prompt="Unique ID for this verifier",
#     help="Used when saving the final JSON summary file",
#     type=click.STRING,
# )
# @click.option(
#     "--logfile",
#     prompt="Logfile (default: stdout)",
#     help="Where to log printed messages",
#     type=click.STRING,
# )
# def VerifyCommand(
#     public_dir: str,
#     verifier_id: str,
#     logfile: Optional[str],
# ) -> None:
#     """Verify all public election artifacts."""
#     # TODO parse and pass cfg here
#     log = init_log(logfile, logging.INFO)
#     try:
#         main(public_dir, log, verifier_id)
#     except Exception as e:
#         log.error(e)
#         raise
#         sys.exit(1)
# 
# @click.group
# def cli() -> None:
#     pass
# 
# cli.add_command(VerifyCommand)
# 
# if __name__ == '__main__':
#     cli()
# 
