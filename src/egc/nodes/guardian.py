import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from .verifier import VerifierNode
from pycardano import *
from dataclasses import replace
from ..core.utils import make_log_call
from electionguard.key_ceremony import (
    CeremonyDetails,
    ElectionKeyPair,
    ElectionPublicKey,
    ElectionPartialKeyBackup,
    ElectionPartialKeyVerification,
    generate_election_key_pair,
    generate_election_partial_key_backup,
    verify_election_partial_key_backup,
)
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


    # def round1(self, guardian_id, sequence_order, egsync_api, private_dir):
    def round1(self, guardian_id, sequence_order, egsync_api, private_dir):
        '''Round 1: create and share pubkeys
        '''
        LOG_CALL()

        # details = from_public_record(egsync_api, 'ceremony_details')
        details = self.store.load_verified_record_by_metadata(CeremonyDetails())
        LOG.debug(f'details: {details}')

        # generate election key pair
        guardian_id = self.channel_str
        sequence_order = self.role_index
        election_key_pair: ElectionKeyPair = generate_election_key_pair(
            guardian_id, sequence_order, details.quorum
        )
        LOG.debug(f'election_key_pair: {election_key_pair}')

        # to_private_record(private_dir, 'election_key_pair', election_key_pair)
        self.save_private_record('election_key_pair.json', election_key_pair)

        metadata = GuardianPubkey(guardian_number=self.role_index)
        LOG.debug(f'metadata: {metadata}')

        # share the public key (and other info)
        public_key: ElectionPublicKey = election_key_pair.share()
        LOG.debug(f'public_key: {public_key}')

        # to_public_record(
        #    egsync_api, guardian_id, 'guardian_pubkey', public_key,
        #     guardian_id=guardian_id
        # )
        self.store.save_record_posting(metadata, public_key)

        # TODO also post record immediately
        # TODO later, combine with posting ipfs details to speed it up?
