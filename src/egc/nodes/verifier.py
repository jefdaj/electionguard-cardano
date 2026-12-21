import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from ..core.utils import make_log_call
# from .observer import ObserverNode
from pycardano import *
from dataclasses import replace
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


# TODO ObserverNode, or just ElectionNode?
class VerifierNode(ElectionNode):

    def __init__(
        self,

        # Where to keep records_posting, records_verified, and other files as needed.
        private_dir: Path,

        # election: ElectionContext,
        election_cfg: ElectionConfig,

        # For deriving the ChannelId
        role: str = 'verifier',
        role_index: int = 1,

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
            role       = role,
            role_index = role_index,
            election_cfg    = election_cfg,
            wallet     = wallet,
            keys_dir   = keys_dir,
            key_name   = key_name,
        )

        # Will be filled in before first use with _init_encryption,
        # after the relevant information is on chain + fetched.
        # TODO is there a cleaner pattern for this? maybe another class
        self._init_encryption_done: bool = False
        self.manifest:          Optional[eg.Manifest]                  = None
        self.mediator:          Optional[eg.EncryptionMediator]        = None
        self.internal_manifest: Optional[eg.InternalManifest]          = None # TODO remove?
        self.context:           Optional[eg.CiphertextElectionContext] = None # TODO remove?
        self.ballots_cipher:    Optional[eg.DataStore]                 = None
        self.ballots_final:     Optional[eg.DataStore]                 = None


    # TODO separate node class with this?
    def _init_encryption(self):
        LOG_CALL()

        if self._init_encryption_done:
            return

        self.ballots_cipher = eg.DataStore()
        LOG.debug(f'ballots_cipher: {self.ballots_cipher}')

        self.ballots_final = eg.DataStore()
        LOG.debug(f'ballots_final: {self.ballots_final}')

        # pull verified records (won't work until after ceremony)
        self.manifest = self.store.load_verified_record_by_metadata( Manifest() )
        details   = self.store.load_verified_record_by_metadata( CeremonyDetails() )
        joint_key = self.store.load_verified_record_by_metadata( JointKey() )
        device    = self.store.load_verified_record_by_metadata(
            Device( device_number=self.device_number() )
        )

        LOG.debug(f'manifest: {self.manifest}')
        LOG.debug(f'details: {details}')
        LOG.debug(f'device: {device}')
        LOG.debug(f'joint_key: {joint_key}')

        # TODO constants needed?
        (_, self.internal_manifest, self.context) = build_election(
            details, self.manifest, joint_key
        )
        LOG.debug(f'internal_manifest: {self.internal_manifest}')
        LOG.debug(f'context: {self.context}')

        self.mediator = eg.EncryptionMediator(
            self.internal_manifest, self.context, device
        )
        LOG.debug(f'mediator: {self.mediator}')

        self._init_encryption_done = True
        LOG.debug('_init_encryption done')
