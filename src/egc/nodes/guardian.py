import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from .verifier import VerifierNode
from pycardano import *
from dataclasses import replace
from ..core.utils import make_log_call

# import qualified to avoid conflicts with egc type names
from electionguard import key_ceremony as egkc
# from electionguard.key_ceremony import (
    # CeremonyDetails,
    # ElectionKeyPair,
    # ElectionPublicKey,
    # ElectionPartialKeyBackup,
    # ElectionPartialKeyVerification,
    # generate_election_key_pair,
    # generate_election_partial_key_backup,
    # verify_election_partial_key_backup,
# )
import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


class GuardianNode(VerifierNode):

    def __init__(
        self,

        # Where to keep records_posting, records_verified, and other files as needed.
        private_dir: Path,

        # For deriving the ChannelId
        role_index: int,

        # election: ElectionContext,
        election_cfg: ElectionConfig,

        # No need for keys_dir or key_name if you pass an existing wallet.
        # You can also omit them without passing wallet, in which case a new
        # Wallet will generated based on the role + index and saved in the
        # default dir. This logic is handled by the Publisher.
        wallet: Optional[Wallet] = None,
        keys_dir: Optional[Path] = None,
        key_name: Optional[Path] = None,

    ):
        LOG_CALL()
        super().__init__(
            private_dir = private_dir,
            role       = 'guardian',
            role_index = role_index,
            election_cfg = election_cfg,
            wallet     = wallet,
            keys_dir   = keys_dir,
            key_name   = key_name,
        )

        # filled in by _init_* methods later
        self.election_keys: Optional[egkc.ElectionKeyPair] = None
        self.guardian:      Optional[eg.Guardian]          = None


    def _init_guardian(self):
        # TODO rename?
        LOG_CALL()
        if self.guardian is not None:
            return
        if self.details is not None:
            self._init_election_keys()
            # self.details = self.store.load_ceremony_details()
        self.guardian = eg.Guardian(self.election_keys, self.details)
        LOG.debug(f'guardian: {self.guardian}')


    def sequence_order(self):
        return self.publisher.role_index


    def guardian_id(self):
        return f'guardian_{self.sequence_order()}' # not sure whether underscore is important


    def _init_election_keys(self):
        LOG_CALL()
        # TODO prevent if it already exists
        self.details = self.store.load_ceremony_details() # TODO ok to set more than once?
        LOG.debug(f'details: {self.details}')
        fname = 'election_keys'
        try:
            self.election_keys = self.load_private_record(egkc.ElectionKeyPair, fname)
            LOG.warning(f'loaded existing {fname}')
        except:
            LOG.warning('failed to load existing election_keys. generating new ones...')
            self.election_keys: egkc.ElectionKeyPair = egkc.generate_election_key_pair(
                self.guardian_id(), self.sequence_order(), self.details.quorum
            )
            self.save_private_record(self.election_keys, 'election_keys')
        LOG.debug(f'election_keys: {self.election_keys}') # TODO don't print?


    def ceremony_round1(self):
        "Round 1: create and share pubkeys."
        # TODO combine with posting ipfs info
        LOG_CALL()
        self._init_election_keys()
        metadata = GuardianPubkey(guardian_number=self.sequence_order())
        LOG.debug(f'metadata: {metadata}')
        # share the public key (and other info)
        public_key: egkc.ElectionPublicKey = self.election_keys.share()
        LOG.debug(f'public_key: {public_key}')
        self.store.save_record_posting(metadata, public_key)
        # TODO might have to repeat this until everything posts
        return self.batch_post()


    def ceremony_round2(self):
        "Round 2: create and share backups."
        LOG_CALL()
        self._init_election_keys()

        guardian_pubkeys = self.store.load_all_guardian_pubkeys()
        LOG.debug(f'guardian_pubkeys: {guardian_pubkeys}')

        for other_guardian_pubkey in guardian_pubkeys:
            backup_order = other_guardian_pubkey.sequence_order
            if other_guardian_pubkey.owner_id == self.guardian_id():
                # skip self
                assert backup_order == self.sequence_order()
                continue
            backup = egkc.generate_election_partial_key_backup(
                self.guardian_id(),
                self.election_keys.polynomial,
                other_guardian_pubkey
            )
            LOG.debug(f'backup {backup_order}: {backup}')
            metadata = GuardianBackup(
                guardian_number = self.sequence_order(),
                backup_order    = backup_order
            )
            LOG.debug(f'metadata {backup_order}: {metadata}')
            self.store.save_record_posting(metadata, backup)

        # TODO might have to repeat this until everything posts
        return self.batch_post()


    def ceremony_round3(self):
        "Round 3: confirm backups."
        LOG_CALL()
        self._init_election_keys()

        # load backups sent to us by other guardians
        designated_backups = self.store.load_designated_guardian_backups(
            for_guardian_number = self.sequence_order(),
        )

        other_guardian_pubkeys = {
            p.owner_id : p
            for p in self.store.load_all_guardian_pubkeys()
            if p.owner_id != self.guardian_id()
        }
        LOG.debug(f'other_guardian_pubkeys: {other_guardian_pubkeys}')

        for (other_guardian_number, backup) in designated_backups.items():
            other_guardian_id = f'guardian_{other_guardian_number}'
            other_guardian_pubkey = other_guardian_pubkeys[other_guardian_id]
            verification: egkc.ElectionPartialKeyVerification = \
                egkc.verify_election_partial_key_backup(
                    self.guardian_id(),
                    backup,
                    other_guardian_pubkey,
                    self.election_keys, # mine
                )
            assert verification.verified, f'backup verification failed: {verification}'
            metadata = GuardianVerification(
                    guardian_number = other_guardian_number,
                    backup_order = self.sequence_order(),
            )
            LOG.debug(f'metadata: {metadata}')
            self.store.save_record_posting(metadata, verification)

        # TODO might have to repeat this until everything posts
        return self.batch_post()


    def tally_share(self):
        "Create a decryption share of the final tally."
        LOG_CALL()
        self._init_build_election()
        self._init_guardian()
        ciphertext = self.store.load_verified_record_by_metadata(CiphertextTally())
        LOG.debug(f'ciphertext: {ciphertext}')
        # TODO capture log and print in case of errors?
        share = self.guardian.compute_tally_share(ciphertext, self.context)
        LOG.debug(f'share: {share}')
        assert share is not None, 'failed to create tally decryption share'
        metadata = TallyShare(guardian_number=self.sequence_order())
        LOG.debug(f'metadata: {metadata}')
        self.store.save_record_posting(metadata, share)


    def spoiled_shares(self):
        "Create decryption shares for spoiled ballots."
        LOG_CALL()
        self._init_guardian()

        ch_str = self.guardian_id()

        # TODO remove already decrypted ballot ids here to avoid duplication

        spoiled_ballots = self.store.load_all_spoiled_ballots()
        LOG.debug(f'spoiled_ballots: {spoiled_ballots}')

        LOG.debug(f'computing {len(spoiled_ballots)} spoiled ballot shares...')
        spoiled_shares: dict[BallotId, Optional[DecryptionShare]] = \
            self.guardian.compute_ballot_shares(spoiled_ballots, self.context)
        LOG.info(f'computed {len(spoiled_shares)} spoiled ballot shares')
        LOG.debug(f'spoiled_shares: {spoiled_shares}')

        for (spoiled_id, spoiled_share) in spoiled_shares.items():
            LOG.debug(f'spoiled_id: {spoiled_id}')
            LOG.debug(f'spoiled_share: {spoiled_share}')

            metadata = SpoiledShare(
                spoiled_id=spoiled_id,
                guardian_number=self.sequence_order()
            )
            LOG.debug(f'metadata: {metadata}')

            try:
                assert spoiled_share is not None
                LOG.info(f'computed {ch_str} decryption share of {spoiled_id}')
            except Exception as e:
                LOG.error(f'Failed to compute {ch_str} spoiled_share for {spoiled_id}:\n{e}')

            try:
                self.store.save_record_posting(metadata, spoiled_share)
            except Exception as e:
                LOG.error(f'Failed to save {ch_str} spoiled_share for {spoiled_id}:\n{e}')
