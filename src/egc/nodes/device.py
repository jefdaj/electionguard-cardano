import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from ..core.utils import make_log_call
from .verifier import VerifierNode
from pycardano import *
from dataclasses import replace
import logging
import electionguard as eg
from electionguard import encrypt as ege


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


class DeviceNode(VerifierNode):

    def __init__(
        self,

        # Where to keep records_posting, records_verified, and other files as needed.
        private_dir: Path,

        # For deriving the ChannelId
        role_index: int,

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
            role       = 'device',
            role_index = role_index,
            election_cfg = election_cfg,
            wallet     = wallet,
            keys_dir   = keys_dir,
            key_name   = key_name,
        )

        # Set up for issuing and accepting auth tokens
        # For now, only accept self-signed tokens
        # TODO full auth workflow
        self._auth_sources = AuthSources({self.publisher.wallet.vkh})
        LOG.debug(f'_auth_sources: {self._auth_sources.__dict__}')
        self._auth_station = DeviceStation(
            self.publisher.wallet.sk,
            self._auth_sources,
            AuthNullifiers(),
            own_channel_id = self.channel_id(),
            recipient_channel_id = self.channel_id(),
        )
        LOG.debug(f'_auth_station: {self._auth_station.__dict__}') # TODO don't print sk


    def device_number(self):
        return self.publisher.role_index


    def announce_device(self):
        "Post an announcement with device details."
        # TODO combine with posting ipfs info
        LOG_CALL()
        metadata = Device(device_number=self.device_number())
        LOG.debug(f'metadata: {metadata}')
        device = ege.EncryptionDevice(
            ege.generate_device_uuid(), # device id (TODO is it deterministic?)
            self.device_number() * 12345, # session id (TODO what's this for?)
            self.device_number() * 45678, # launch code (TODO what's this for?)
            'electionguard-cardano-polling-place', # TODO make dynamic
        )
        LOG.debug(f'device: {device}')
        # TODO post directly with no batch?
        self.store.save_record_posting(metadata, device)
        return self.batch_post()


    def submit_ballot(self, ballot: EgcBallot) -> AuthToken:
        LOG_CALL()
        assert isinstance(ballot, EgcBallot), f'wrong ballot type: {type(ballot)}'
        LOG.debug(f'egc ballot: {ballot}')

        # construct eg ballot
        manifest = self.store.load_verified_record_by_metadata(Manifest())
        LOG.debug(f'manifest: {manifest}')
        eg_ballot = ballot.to_eg(manifest=manifest)
        LOG.debug(f'eg ballot: {eg_ballot}')
        assert isinstance(eg_ballot, eg.PlaintextBallot)

        # construct metadata
        bid = eg_ballot.object_id
        LOG.debug(f'bid: {bid}')
        meta = BallotSubmitted(ballot_id=bid) # TODO any str -> bytes conversion needed?
        LOG.debug(f'meta: {meta}')

        vip_token = self._auth_station.submit(ballot_id=bid)

        # save record posting
        # TODO before or after creating vip token?
        self.store.save_record_posting(meta, eg_ballot)

        # TODO construct + return a status token too

        return vip_token
