from pathlib import Path

import time
import electionguard as eg
from electionguard import key_ceremony as egkc
import hashlib
import os
import shutil
import tempfile
import json
import traceback

from ..plutus import IpfsCid, ipfs_cid_to_string
from ..plutus.types import record as r
from ..utils import make_log_call
from .paths import *

import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(LOG.debug)


# How long to wait for a record to be fetched + verified before raising an error.
# TODO tune for real network delays
RECORDS_TIMEOUT_SEC = 900

# How often to check whether a record has been fetched + verified yet.
RECORDS_INTERVAL_SEC = 3


class VerifiedPostingMismatchError(Exception):
    "One or more verified paths have different content than their to-post equivalents."

    def __init__(self, mismatches: list[Path]):
        self.key = key
        super().__init__(f"Verified version of {key} differs from the one in the posting dir!")


# TODO record state enum here? might be good for the interface


class RecordStore:
    """Manages fetching and verifying records. All save and load operations
    should go through this rather than reading or writing files directly.
    Various other objects should keep references to it for record related queries.

    Also provides lists of records matching various queries: all guardian
    pubkeys, all submitted ballots, etc. Unless you specify
    include_unverified=True, these queries default to showing only verified
    records.
    """

    def __init__(
            self,
            records_posting_dir : Path,
            records_rejected_dir: Path,
            records_verified_dir: Path,
            leave_existing_files = False, # Set True to avoid clobbering existing files you're confident in
        ):
        LOG_CALL()

        self.records_posting_dir : Path = records_posting_dir
        self.records_rejected_dir: Path = records_rejected_dir
        self.records_verified_dir: Path = records_verified_dir

        # ensure record dirs exist and are empty (if not leave_existing_files)
        for d in [records_posting_dir, records_rejected_dir, records_verified_dir]:
            if not isinstance(d, Path):
                d = Path(d)
            if leave_existing_files:
                d.mkdir(parents=True, exist_ok=True)
            else:
                shutil.rmtree(d, ignore_errors=True)
                d.mkdir(parents=True, exist_ok=False)

        # All records seen so far, except the rejected ones.
        # (These need to be excluded to keep the keys unique)
        # Also excludes records posting (below), which haven't been seen on chain yet.
        # TODO what should this be called?
        self._records_on_chain: dict[RecordMetadataRelPath, r.PublicRecord] = {}

        # Records this node has created but not finished posting on chain yet.
        # TODO rename something to do with "batch"? Goes with the batch cli commands.
        # TODO should there be a second set of keys already posted but not yet confirmed?
        self._records_posting: dict[RecordMetadataRelPath, r.PublicRecord] = {}

        # Records this node has created and already posted on chain, but whose
        # transaction hasn't confirmed yet. Without this the node might try to
        # post the same record again in the next batch.
        # TODO rename to make it clear that records on chain but not fetched/verified stay here
        self._records_confirming: set[RecordMetadataRelPath] = set()

        # Records which have been seen on chain, but whose data has not been successfully fetched.
        # More info about the number of attempts etc should be available from the IPFSService.
        self._records_pending_fetch: set[RecordMetadataRelPath] = set()

        # Records whose data have been fetched but not verified yet.
        # They may have just not been looked at yet, or they may be waiting for
        # an unfetched dependency. More info available from the Verifier.
        # TODO also reject if the election/phase ends with the dep still missing?
        self._records_pending_verify: set[RecordMetadataRelPath] = set()

        # Records successfully verified.
        self._records_verified: set[RecordMetadataRelPath] = set()

        # Records definitively rejected, in no particular order for now.
        # They can't be kept as a set of keys because those keys aren't reliable and could overlap.
        # TODO organize by who posted them for disputes: dict[ChannelId, list[r.PublicRecord]]
        # TODO name by metadata with prefix/suffix to make debugging easier
        self._records_rejected: list[r.PublicRecord] = []


    ### misc basic utilities ###


    def key_for_record(self, record: r.PublicRecord):
        LOG_CALL()
        return metadata_to_relpath(record.metadata)


    def record_for_key(self, key: str):
        LOG_CALL()
        return self._records_on_chain[key]


    def records_for_cid(self, cid: IpfsCid) -> list[r.PublicRecord]:
        """When a CID has been fetched, this is used to determine which records
        should be verified and saved in response.
        """
        LOG_CALL()
        return sorted([
            r for (k, r) in self._records_on_chain.items()
            and r.ipfs_cid == cid
        ])


    ### post new records ###


    def records_posted(self, records: list[r.PublicRecord]):
        "Called by a Node immediately after posting records on chain, before they confirm."
        # TODO rename on_records_posted or on_records_confirming
        LOG_CALL()
        for record in records:
            key = self.key_for_record(record)
            self._records_confirming.add(key)
            LOG.debug(f'add {key} to confirming')


    def save_record_posting(self, metadata: r.PublicRecordMetadata, obj: Any) -> Path:
        "Save a new record in the posting dir and return its path."
        LOG_CALL()
        relpath = metadata_to_relpath(metadata)
        if relpath in self._records_posting.keys():
            raise Exception(f'duplicate posting: {relpath}')
        LOG.debug(f'metadata: {metadata}')
        path = self.records_posting_dir / relpath
        LOG.debug(f'path: {path}')
        path.parent.mkdir(parents=True, exist_ok=True)
        # TODO use my fancy_dumps or similar here?
        # with open(fpath, 'w') as f:
            # json.dump(obj, f)
        txt = eg.serialize.to_raw(obj) # TODO helper fn? will this fail on the couple odd ones?
        LOG.debug(f'raw txt: {txt}')
        path.write_text(txt)
        self._records_posting[relpath] = metadata
        LOG.info(f'Saved {metadata} -> {path}')
        return path


    def list_records_posting(self) -> list[tuple[RecordMetadataRelPath, r.PublicRecord]]:
        "List records posting (more or less the current batch?) with abs paths in order."
        LOG_CALL()
        pm_pairs = sorted(list(self._records_posting.items()))
        LOG.debug(f'pm_pairs: {pm_pairs}')
        LOG.debug(f'confirming: {self._records_confirming}')
        pm_pairs = [
            (k, r) for (k, r) in pm_pairs
            if not k in self._records_confirming
            and not k in self._records_on_chain.keys() # TODO remove?
        ]
        LOG.debug(f'pm_pairs not yet posted: {pm_pairs}')
        return pm_pairs


    def load_record_posting_json(self, relpath: RecordMetadataRelPath):
        "Used during node.batch_assemble."
        LOG_CALL()
        if relpath in self._records_confirming:
            raise Exception(f'already posted, but confirming: {relpath}')
        if not relpath in self._records_posting.keys():
            raise Exception(f'no such record posting: {relpath}')
        path = self.records_posting_dir / relpath
        with path.open('r') as f:
             data = json.load(f) # TODO util fn?
        return data


    def drop_record_posting(self, relpath: RecordMetadataRelPath):
        "Only used manually from the CLI during testing for now."
        LOG_CALL()
        if not relpath in self._records_posting.keys():
            raise Exception(f'no such record posting: {relpath}')
        if relpath in self._records_confirming:
            raise Exception(f'already posted, but confirming: {relpath}')
        path = self.records_posting_dir / relpath
        path.unlink(missing_ok=False)
        del self._records_posting[relpath]
        LOG.debug(f'path dropped: {path}')


    ### fetch and verify records on chain ###


    def record_seen_on_chain(self, record):
        """Called by Subscriber in response to a record being posted on chain.
        Should only be called once if the event filtering is working properly
        and there are no rollbacks, but idempotent just in case. Records are
        still considered 'confirming' until verified, so we don't remove them
        from _records_confirming here.
        """
        # TODO rename on_new_records? on_records_confirmed?
        # TODO what should happen to the RecordStore state on rollbacks?
        LOG_CALL()
        key = self.key_for_record(record)
        LOG.debug(f'key: {key}')
        if key in self._records_on_chain:
            LOG.info(f'ignoring duplicate record: {record}')
        else:
            LOG.info(f'add {record}')
            self._records_on_chain[key] = record
            self._records_pending_fetch.add(key)


    def cid_data_fetched(self, cid: IpfsCid, data: bytes) -> list[RecordMetadataRelPath]:
        """Called by IPFSService after a successful fetch. Implies the data
        matches the CID and is ready to be parsed + verified + written to disk.
        """
        LOG_CALL()
        cid_str = ipfs_cid_to_string(cid)
        LOG.debug(f'cid fetched: {cid_str}')
        # there may be more than one record per cid, so make a list
        # TODO use self.records_for_cid here?
        keys_fetched = sorted([
            k for (k, r) in self._records_on_chain.items()
            if k in self._records_pending_fetch and r.ipfs_cid == cid
        ])
        LOG.debug(f'cid {cid_str} matches {len(keys_fetched)} records: {keys_fetched}')
        # Move from pending fetch -> pending verification
        for k in keys_fetched:
            LOG.debug(f'move {k}: pending fetch -> pending verify')
            self._records_pending_verify.add(k)
            self._records_pending_fetch.remove(k)
        # Return keys so caller (IPFS service) can queue them for verification
        return keys_fetched


    def count_unverified_records(self, records=[], exclude_summaries=True):
        """A bit like IPFSService.count_pending_cids, except:
        - does not count pending CIDs for other records not passed as an arg
        - counts records not yet seen on chain
        - returns the number of records with unverified data, not unverified CIDs
        - by default, excludes summaries to avoid delays related to everyone posting them at once
        If not given any records, defaults to all of them.
        """
        LOG_CALL()
        if not records:
            records = list(self._records_on_chain.values())
        if exclude_summaries:
            records = [rec for rec in records if not isinstance(rec.metadata, r.Summary)]
            LOG.debug(f'records after excluding summaries: {len(records)}')
        keys = [self.key_for_record(rec) for rec in records]
        unverified   = [k for k in keys if not k in self._records_verified]
        n            = len(records)
        n_unverified = len(unverified)
        n_verified   = n - len(unverified)
        LOG.info(f'{n_verified}/{n} records verified, {n_unverified} unverified: {unverified}')
        return n_unverified


    def record_verified(self, key: RecordMetadataRelPath, data: bytes):
        """Called by Verifier when a record has been successfully verified.
        This should be the only way records end up saved in the verified dir.
        """
        LOG_CALL()
        LOG.debug(f'move {key}: pending verify -> verified')
        # TODO defensively update more sets?
        self._save_verified_record(key, data)
        self._records_verified.add(key)
        try:
            self._records_pending_verify.remove(key)
        except:
            LOG.error(f'record verified was not pending verification: {key}')

        # TODO should this stuff happen earlier? seems doable even when verification is blocked?
        #      not sure whether that can happen on the node that sent the tx anyway though
        if key in self._records_confirming:
            self._records_confirming.remove(key)
            LOG.debug(f'remove {key} from confirming')
        self._rm_verified_from_posting(key)


    def record_blocked(self, key: RecordMetadataRelPath):
        """Called by Verifier when a record's data has been fetched but it
        can't be verified yet. Details about which other records it's waiting
        on live in the Verifier.
        """
        # TODO rename record_blocked or similar?
        LOG_CALL()
        LOG.debug(f'move {key}: pending fetch -> pending verify')
        # TODO defensively update more sets?
        # TODO does this need to associate the key with its CID too?
        self._records_pending_verify.add(key)
        try:
            self._records_pending_fetch.remove(key)
        except KeyError:
            # TODO needs lock?
            tb = traceback.format_exc()
            LOG.error(tb)


    def _next_reject_paths(self) -> tuple[PosixPath, PosixPath]:
        "Returns the first unused rejected record path pair."
        # TODO don't add json suffix, since it may be unparsable data?
        LOG_CALL()
        n = 1
        while True:
            prefix = self.records_rejected_dir / f'invalid{n}'
            data_path = prefix.with_suffix('.json')
            error_path = prefix.with_suffix('.txt')
            if data_path.exists():
                n += 1
                continue
            return (data_path, error_path)


    def record_rejected(self, key: RecordMetadataRelPath, data: bytes, err_msg: str):
        """Called by Verifier when a record is definitively rejected (not just pending).
        """
        # TODO defensively update more sets?
        # TODO later, prefix these with who posted them (channel ID) to make attribution easier
        # TODO later, should rejecting any single record auto trigger an on-chain dispute with the poster?
        LOG_CALL()
        self._records_rejected.append(key)
        self._records_pending_verify.remove(key)
        (data_path, error_path) = self._next_reject_paths()
        data_path.write_bytes(data)
        error_path.write_text(err_msg)
        LOG.debug(f'wrote rejected {key} data to {data_path}')
        LOG.debug(f'wrote rejected {key} error to {error_path}')


    def _save_verified_record(self, key: RecordMetadataRelPath, data: bytes):
        """Given a key (relpath) and bytes, write the bytes to the proper file."""
        # TODO swap args
        LOG_CALL()
        # save_path = metadata_to_path(record.metadata, self.records_verified_dir)
        save_path = self.records_verified_dir / key
        LOG.debug(f'save_path: {save_path}')
        # cid_str = ipfs_cid_to_string(record.ipfs_cid)
        # LOG.debug(f'cid_str: {cid_str}')
        save_path.parent.mkdir(parents=True, exist_ok=True)

        # It seems to be essential to use the same filesystem here to avoid
        # "invalid cross-device link".
        fd, tmp_path = tempfile.mkstemp(dir=save_path.parent, suffix=".json.part")

        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, save_path)
            LOG.info(f'saved verified {key} -> {save_path}')
            # return save_path
        finally:
            # Clean up the temp file if anything failed before the replace
            try:
                os.remove(tmp_path)
            except FileNotFoundError:
                pass


    def _rm_verified_from_posting(self, key: RecordMetadataRelPath):
        """Removes a record from records_posting_dir only if the identical file
        has already appeared in records_verified_dir at the same relative path.
        Raises VerifiedPostingMismatchError if the verified path exists but
        with different content.

        The idea is to keep the posting dir clean of extra JSON files, but also
        never accidentally delete something of forensic significance.

        This should NOT remove posting files which match rejected records,
        because the same data can be rejected in one case but valid in another,
        depending on the metadata.
        """
        LOG_CALL()

        # TODO simpler built-in hash call?
        def _hash(path: Path, chunk=64*1024) -> str:
            LOG_CALL()
            h = hashlib.sha256()
            with path.open("rb") as f:
                for block in iter(lambda: f.read(chunk), b""):
                    h.update(block)
            return h.hexdigest()

        posting_path  = self.records_posting_dir  / key
        verified_path = self.records_verified_dir / key

        if not posting_path.is_file():
            # LOG.debug(f'posting_path not found: {posting_path}')
            # no problem, record was posted by someone else
            return
        if not verified_path.is_file():
            raise Exception(f'verified_path not found: {verified_path}')
        if (posting_path.stat().st_size == verified_path.stat().st_size \
                and _hash(posting_path) == _hash(verified_path)):
            posting_path.unlink()
        else:
            raise VerifiedPostingMismatchError(key=key)


    ### load a single verified record ###


    def load_verified_record_by_metadata(
            self,
            metadata: r.PublicRecordMetadata,
            timeout=RECORDS_TIMEOUT_SEC,
        ):
        """Given PublicRecordMetadata, load the corresponding record object.
        Handles decoding, and implicitly verification (by using the verified dir).
        """
        # TODO this should be written in terms of the key one below, not the other way around?
        LOG_CALL()
        key = metadata_to_relpath(metadata)
        LOG.debug(f'key: {key}')
        deadline = time.monotonic() + timeout
        while not key in self._records_verified:
            LOG.debug(f'Waiting for record: {key}')
            if time.monotonic() >= deadline:
                raise TimeoutError(f'Waited {timeout}s for record: {key}')
            time.sleep(RECORDS_INTERVAL_SEC)
        path = metadata_to_path(metadata, self.records_verified_dir)
        data = path.read_bytes()
        decode_cls = metadata_class_to_decode_class(type(metadata))
        return decode_record_data(decode_cls, data)


    def load_verified_record_by_key(
            self,
            key: RecordMetadataRelPath,
            timeout=RECORDS_TIMEOUT_SEC,
        ):
        """Given a relative path, load the corresponding verified record
        object. I mostly envision this being useful for the CLI so users can
        autocomplete the path rather than trying to type out the metdata
        format. It could also be used to load from various key sets.
        """
        # TODO CLI needs to remove the verified dir prefix, then this will re add it?
        # TODO catch relative paths here?
        LOG_CALL()
        LOG.debug(f'key: {key}')
        metadata = relpath_to_metadata(key)
        LOG.debug(f'metadata: {metadata}')
        return self.load_verified_record_by_metadata(metadata, timeout=timeout)


    def load_verified_record_by_name_and_args(self, target_name, **fmtargs):
        # TODO remove?
        pass


    ### load specific records for use in the verifier + rest of the codebase ###
    #
    # The goal here is to be as simple as possible and decouple from details of
    # the verifier. These methods should block and time out if a requested
    # record hasn't been fetched + verified yet, but not mention DAG
    # dependencies.


    def load_ceremony_details(self, timeout=RECORDS_TIMEOUT_SEC):
        LOG_CALL()
        m = r.CeremonyDetails()
        return self.load_verified_record_by_metadata(m, timeout=timeout)


    def load_all_guardian_pubkeys(self, timeout=RECORDS_TIMEOUT_SEC):
        "Load all guardian pubkeys, or raise an error if any are missing."
        # TODO redundant with equivalent part of the verifier?
        # TODO raise a more specific error for record not verfied yet
        LOG_CALL()

        details = self.load_ceremony_details(timeout=timeout)
        n_guardians = details.number_of_guardians
        LOG.debug(f'n_guardians: {n_guardians}')

        records = []
        for i in range(1, n_guardians+1):
            m = r.GuardianPubkey(guardian_number=i)
            LOG.debug(f'm: {m}')
            rec = self.load_verified_record_by_metadata(m, timeout=timeout)
            LOG.debug(f'guardian pubkey: {rec}')
            records.append(rec)

        assert len(records) == n_guardians
        return records


    def load_all_guardian_backups(self, timeout=RECORDS_TIMEOUT_SEC) -> list[egkc.ElectionPartialKeyBackup]:
        "Load all guardian backups, or raise an error if any are missing."
        LOG_CALL()
        # TODO redundant with equivalent part of the verifier?
        # TODO prevent guardians from gaming this by posting extra backups

        details = self.load_ceremony_details(timeout=timeout)
        n_guardians = details.number_of_guardians
        LOG.debug(f'n_guardians: {n_guardians}')
        n_backups_expected = n_guardians**2 - n_guardians
        LOG.debug(f'n_backups_expected: {n_backups_expected}')

        records = []
        for guardian_number in range(1, n_guardians+1):
            for backup_order in range(1, n_guardians+1):
                if guardian_number == backup_order:
                    LOG.debug(f'skip guardian_number {guardian_number} backup {backup_order}')
                    continue # guardians don't send themselves a backup
                m = r.GuardianBackup(
                    guardian_number = guardian_number,
                    backup_order    = backup_order
                )
                LOG.debug(f'm: {m}')
                rec = self.load_verified_record_by_metadata(m, timeout=timeout)
                LOG.debug(f'guardian backup: {rec}')
                records.append(rec)

        assert len(records) == n_backups_expected
        return records


    def load_designated_guardian_backups(
            self,
            for_guardian_number: int,
            timeout=RECORDS_TIMEOUT_SEC,
        ) -> dict[int, egkc.ElectionPartialKeyBackup]:
        """Load all backups sent to a particular guardian (normally this node),
        organized by who sent them."""
        LOG_CALL()

        backups = self.load_all_guardian_backups(timeout=timeout)
        LOG.debug(f'all backups: {backups}')

        designated = {
            r.owner_id.split('_')[-1]: r
            for r in backups
            if r.designated_sequence_order == for_guardian_number
        }
        LOG.debug(f'designated for guardian {for_guardian_number}: {designated}')

        details = self.load_ceremony_details(timeout=timeout)
        n_guardians = details.number_of_guardians
        LOG.debug(f'n_guardians: {n_guardians}')
        assert len(designated) == n_guardians - 1

        return designated


    def load_all_guardian_verifications(self, timeout=RECORDS_TIMEOUT_SEC):
        "Used to determine whether round3 is complete."
        LOG_CALL()
        # TODO use a verifier target instead

        details = self.load_ceremony_details(timeout=timeout)
        n_guardians = details.number_of_guardians
        LOG.debug(f'n_guardians: {n_guardians}')

        n_verifications_expected = n_guardians**2 - n_guardians
        LOG.debug(f'n_verifications_expected: {n_verifications_expected}')

        records = []
        for guardian_number in range(1, n_guardians+1):
            for backup_order in range(1, n_guardians+1):
                if guardian_number == backup_order:
                    LOG.debug(f'skip guardian_number {guardian_number} backup {backup_order}')
                    continue # guardians don't send themselves a backup
                m = r.GuardianVerification(
                    guardian_number = guardian_number,
                    backup_order    = backup_order
                )
                LOG.debug(f'm: {m}')
                # timeout is zero because we want to know if it's already complete
                rec = self.load_verified_record_by_metadata(m, timeout=0)
                LOG.debug(f'guardian verification: {rec}')
                records.append(rec)

        assert len(records) == n_verifications_expected
        return records


    def load_all_cast_ballots(self, timeout=RECORDS_TIMEOUT_SEC):
        """Since we only publish a "cast notice" when casting,
        the objects we want here are the earlier submitted ballots."""
        LOG_CALL()
        ballots = []
        for fmtargs in self.list_cast_ballot_fmtargs():
            LOG.debug(f'fmtargs: {fmtargs}')
            # We want the submitted ballot matching the given cast ballot
            # fmtargs, not the CastNotice itself.
            meta = r.BallotSubmitted(**fmtargs)
            LOG.debug(f'meta: {meta}')
            ballot = self.load_verified_record_by_metadata(meta, timeout=timeout)
            LOG.debug(f'ballot: {ballot}')
            assert isinstance(ballot, eg.SubmittedBallot)
            assert ballot.state == eg.BallotBoxState.UNKNOWN
            ballot.state = eg.BallotBoxState.CAST
            assert ballot.state == eg.BallotBoxState.CAST
            LOG.debug(f'ballot (now cast): {ballot}')
            ballots.append(ballot)
        LOG.debug(f'loaded {len(ballots)} cast ballots')
        return ballots


    def load_all_spoiled_ballots(self, timeout=RECORDS_TIMEOUT_SEC):
        """Since we only publish a "spoil notice" when spoiling,
        the objects we want here are the earlier submitted ballots."""
        LOG_CALL()
        ballots = []
        for fmtargs in self.list_spoiled_ballot_fmtargs():
            LOG.debug(f'fmtargs: {fmtargs}')
            # We want the submitted ballot matching the given spoiled ballot
            # fmtargs, not the SpoilNotice itself.
            meta = r.BallotSubmitted(**fmtargs)
            LOG.debug(f'meta: {meta}')
            ballot = self.load_verified_record_by_metadata(meta, timeout=timeout)
            LOG.debug(f'ballot: {ballot}')
            assert isinstance(ballot, eg.SubmittedBallot)
            assert ballot.state == eg.BallotBoxState.UNKNOWN
            ballot.state = eg.BallotBoxState.SPOILED
            LOG.debug(f'ballot: {ballot}')
            assert ballot.state == eg.BallotBoxState.SPOILED
            ballots.append(ballot)
        LOG.debug(f'loaded {len(ballots)} spoiled ballots')
        return ballots


    def load_all_spoiled_results(self, timeout=RECORDS_TIMEOUT_SEC):
        LOG_CALL()
        ballots = []
        for fmtargs in self.list_spoiled_ballot_fmtargs():
            LOG.debug(f'fmtargs: {fmtargs}')
            meta = r.SpoiledResult(**fmtargs)
            LOG.debug(f'meta: {meta}')
            spoiled = self.load_verified_record_by_metadata(meta, timeout=timeout)
            LOG.debug(f'spoiled: {spoiled}')
            assert isinstance(spoiled, eg.PlaintextTally)
            ballots.append(spoiled)
        LOG.debug(f'loaded {len(ballots)} spoiled results')
        return ballots


    def load_all_tally_shares(self, timeout=RECORDS_TIMEOUT_SEC):
        LOG_CALL()
        shares = []
        for n in range(1, self.n_guardians()+1):
            meta = r.TallyShare(guardian_number=n)
            LOG.debug(f'meta: {meta}')
            share = self.load_verified_record_by_metadata(meta, timeout=timeout)
            LOG.debug(f'share: {share}')
            shares.append(share)
        LOG.debug(f'loaded {len(shares)} tally shares')
        return shares


    def load_all_spoiled_shares(self, timeout=RECORDS_TIMEOUT_SEC):
        LOG_CALL()
        shares = []
        for fmtargs in self.list_spoiled_ballot_fmtargs():
            LOG.debug(f'spoiled ballot fmtargs: {fmtargs}')
            for guardian_number in range(1, self.n_guardians()+1):
                meta = r.SpoiledShare(
                    # TODO switch to ballot_id everywhere?
                    spoiled_id      = fmtargs['ballot_id'],
                    guardian_number = guardian_number,
                )
                LOG.debug(f'meta: {meta}')
                share = self.load_verified_record_by_metadata(meta, timeout=timeout)
                LOG.debug(f'share: {share}')
                shares.append(share)
        LOG.debug(f'loaded {len(shares)} spoiled shares')
        return shares


    ### load fmtargs for use in the verifier ###
    #
    # The goal here is to get the verifier working quickly without a lot of
    # changes. Maybe later it can be refactored to reduce duplication and
    # referencing back and forth between RecordStore and Verifier, which isn't
    # ideal.


    def _list_verified_records_of_type(self, m_class):
        # TODO should this be a public method?
        # TODO any need to dedup on chain and posting here?
        # TODO any use cases for non verified ones?
        # TODO warn that these aren't sorted?
        LOG_CALL()
        records = [
            rec for (key, rec)
            in self._records_on_chain.items() # + self._records_posting.items()
            if key in self._records_verified
            and type(rec.metadata) == m_class
        ]
        # no, because unhashable: records = sorted(set(list(records)))
        LOG.debug(f'records of type {m_class}: {records}')
        return records


    def n_guardians(self):
        details = self.load_ceremony_details()
        return details.number_of_guardians


    # TODO would _n_devices be helpful?
    # TODO would _n_verifiers be helpful?


    def list_device_fmtargs(self) -> list[dict]:
        LOG_CALL()
        records = self._list_verified_records_of_type(r.Device)
        LOG.debug(f'records: {records}')
        fmtargs_list = []
        numbers = sorted([rec.metadata.device_number for rec in records])
        for n in numbers:
            fmtargs_list.append({
                'device_number': n,
            })
        LOG.debug(f'fmtargs_list: {fmtargs_list}')
        return fmtargs_list


    def list_guardian_backup_fmtargs(self) -> list[dict]:
        LOG_CALL()
        n_guardians = self.n_guardians()
        fmtargs_list = []
        for n in range(1, n_guardians+1):
            # guardian_id = f'guardian_{n}'
            for backup_order in range(1, n_guardians+1):
                if backup_order == n:
                    continue # no backup to of a guardian to itself
                fmtargs_list.append({
                    'guardian_number': n,
                    'backup_order': backup_order,
                })
        LOG.debug(f'fmtargs_list: {fmtargs_list}')
        return fmtargs_list


    def list_guardian_verification_fmtargs(self) -> list[dict]:
        LOG_CALL()
        return self.list_guardian_backup_fmtargs()


    def list_ballot_fmtargs(self, m_class) -> list[dict]:
        LOG_CALL()
        records = self._list_verified_records_of_type(m_class); LOG.debug(f'records: {records}')
        bids = [r.metadata.ballot_id for r in records]; LOG.debug(f'bids: {bids}')
        dicts = [{'ballot_id': bid} for bid in bids]; LOG.debug(f'dicts: {dicts}')
        return dicts


    def list_submitted_ballot_fmtargs(self) -> list[dict]:
        LOG_CALL()
        return self.list_ballot_fmtargs(m_class=r.BallotSubmitted)


    def list_cast_ballot_fmtargs(self) -> list[dict]:
        LOG_CALL()
        return self.list_ballot_fmtargs(m_class=r.CastNotice)


    def list_spoiled_ballot_fmtargs(self) -> list[dict]:
        LOG_CALL()
        return self.list_ballot_fmtargs(m_class=r.SpoilNotice)


    ### test progress through sub-phases ###


    def _test_load_all_fn(self, load_fn):
        LOG_CALL()
        try:
            # Timeout is zero here because we want to know whether they're all
            # here already, not wait for them.
            load_fn(timeout=0)
            return True
        except TimeoutError:
            return False
        except Exception as e:
            # TODO remove this case and just raise anything else as usual?
            tb = traceback.format_exc()
            LOG.error(tb)
            return False


    def key_ceremony_round1_complete(self):
        "Used by Subscriber to deteremine where we are in the key ceremony."
        LOG_CALL()
        return self._test_load_all_fn(self.load_all_guardian_pubkeys)


    def key_ceremony_round2_complete(self):
        "Used by Subscriber to deteremine where we are in the key ceremony."
        LOG_CALL()
        return self._test_load_all_fn(self.load_all_guardian_backups)


    def key_ceremony_round3_complete(self):
        """Used by admin Subscriber to deteremine whether the key ceremony has finished.
        Then other participants have to wait for the admin to officially advance the phase.
        """
        # TODO is there a more elegant way? probably using verifier targets
        LOG_CALL()
        return self._test_load_all_fn(self.load_all_guardian_verifications)


    def decrypt_shares_complete(self):
        LOG_CALL()
        def load_all_shares(timeout):
            self.load_all_tally_shares(timeout=timeout)
            LOG.debug('load_all_tally_shares succeeded')
            self.load_all_spoiled_shares(timeout=timeout)
            LOG.debug('load_all_spoiled_shares succeeded')
        return self._test_load_all_fn(load_all_shares)


    def decrypt_combine_complete(self):
        LOG_CALL()
        def load_all_results(timeout):
            self.load_verified_record_by_metadata(r.PlaintextTally(), timeout=timeout)
            LOG.debug('load plaintext tally succeeded')
            self.load_all_spoiled_results(timeout=timeout)
            LOG.debug('load_all_spoiled_results succeeded')
        return self._test_load_all_fn(load_all_results)
