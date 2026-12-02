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


    def create_election_keys(self, quorum: int):
        LOG_CALL()
        # TODO prevent if it already exists
        # details = from_public_record(egsync_api, 'ceremony_details')
        sequence_order = self.publisher.role_index # TODO make a top level node prop too?
        guardian_id = f'guardian_{sequence_order}' # not sure whether underscore is important
        election_keys: egkc.ElectionKeyPair = egkc.generate_election_key_pair(
            guardian_id, sequence_order, quorum
        )
        # LOG.debug(f'election_keys: {election_keys}') # TODO don't print?
        self.save_private_record(election_keys, 'election_keys')
        return election_keys


    def ceremony_round1(self):
        "Round 1: create and share pubkeys."
        LOG_CALL()
        details = self.store.load_verified_record_by_metadata(CeremonyDetails())
        LOG.debug(f'details: {details}')
        election_keys = self.create_election_keys(quorum=details.quorum)
        metadata = GuardianPubkey(guardian_number=self.publisher.role_index)
        LOG.debug(f'metadata: {metadata}')
        # share the public key (and other info)
        public_key: egkc.ElectionPublicKey = election_keys.share()
        LOG.debug(f'public_key: {public_key}')
        self.store.save_record_posting(metadata, public_key)
        self.batch_post()
