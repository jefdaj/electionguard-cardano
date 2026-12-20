import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from ..core.utils import make_log_call, build_election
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

        # Set up for issuing and accepting auth tokens.
        # For now, only accept self-signed tokens
        # TODO full auth workflow
        self._auth_sources = AuthSources({self.publisher.wallet.vkh})
        LOG.debug(f'_auth_sources: {self._auth_sources.__dict__}')
        self.auth_station = DeviceStation(
            self.publisher.wallet.sk,
            self._auth_sources,
            AuthNullifiers(),
            own_channel_id = self.channel_id(),
            recipient_channel_id = self.channel_id(),
        )
        LOG.debug(f'auth_station: {self.auth_station.__dict__}') # TODO don't print sk

        # Will be filled in before first use with _init_encryption,
        # after the relevant information is on chain + fetched.
        # TODO is there a cleaner pattern for this? maybe another class
        self._init_encryption_done: bool = False
        self.manifest:     Optional[eg.Manifest]           = None
        self.mediator:     Optional[eg.EncryptionMediator] = None
        self.ballot_store: Optional[eg.DataStore]          = None
        self.ballot_box:   Optional[eg.BallotBox]          = None


    def _init_encryption(self):
        LOG_CALL()

        if self._init_encryption_done:
            return

        self.ballot_store = eg.DataStore()
        LOG.debug(f'ballot_store: {self.ballot_store}')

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
        (_, internal_manifest, context) = build_election(
            details, self.manifest, joint_key
        )
        LOG.debug(f'internal_manifest: {internal_manifest}')
        LOG.debug(f'context: {context}')

        self.mediator = eg.EncryptionMediator(
            internal_manifest, context, device
        )
        LOG.debug(f'mediator: {self.mediator}')

        self.ballot_box = eg.BallotBox(
            internal_manifest, context, self.ballot_store
        )
        LOG.debug(f'ballot_box: {self.ballot_box}')

        self._init_encryption_done = True
        LOG.debug('_init_encryption done')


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
        """There isn't a direct EG equivalent to this because they don't seem
        to publish the pre-cast/spoil ballot anywhere by default. I *think* the
        proper thing is to submit with ballot box state UNKNOWN, but need to
        double check that."""

        LOG_CALL()

        assert isinstance(ballot, EgcBallot), f'wrong ballot type: {type(ballot)}'
        LOG.debug(f'egc ballot: {ballot}')

        self._init_encryption()

        # construct plaintext eg ballot
        plaintext = ballot.to_eg(manifest=self.manifest)
        LOG.debug(f'plaintext: {plaintext}')
        assert isinstance(plaintext, eg.PlaintextBallot)
        # TODO save plaintext ballot somewhere for debugging?

        # encrypt ballot
        ciphertext: eg.CiphertextBallot = self.mediator.encrypt(plaintext)
        assert isinstance(ciphertext, eg.CiphertextBallot)
        LOG.debug(f'ciphertext: {ciphertext}')

        # "submit" it (in EG terms, not on chain yet)
        # TODO is this right? there's no corresponding reference implementation
        submitted: eg.SubmittedBallot = eg.submit_ballot_to_box(
            ciphertext,
            eg.BallotBoxState.UNKNOWN,
            self.ballot_box._internal_manifest,
            self.ballot_box._encryption, # context
            self.ballot_store,
        )
        LOG.debug(f'submitted: {submitted}')
        if submitted is None:
            # EG returns None here
            raise Exception(f'Ballot {submitted.object_id} failed validity check!')
        assert isinstance(submitted, eg.SubmittedBallot)
        assert submitted.nonce is None # TODO other nonces to check too?
        assert submitted.object_id == plaintext.object_id # no reason it wouldn't match

        # TODO use this to look up spoiled ballots rather than reconstructing them?
        LOG.debug(f'ballot_store: {self.ballot_store.__dict__}')

        # construct metadata
        bid = submitted.object_id
        LOG.debug(f'bid: {bid}')
        meta = BallotSubmitted(ballot_id=bid)
        LOG.debug(f'meta: {meta}')

        vip_token = self.auth_station.submit(ballot_id=bid)
        LOG.debug(f'vip_token: {vip_token}')

        # save record posting
        # TODO before or after creating vip token?
        self.store.save_record_posting(meta, submitted)

        # TODO construct + return a status token too

        return vip_token


    def spoil_ballot(self, vip_token: AuthToken) -> AuthToken:
        LOG_CALL()
        LOG.debug(f'vip_token: {vip_token}')
        final_token: AuthToken = self.auth_station.challenge(
            vip_token = vip_token,
            spoiled = True,
            final_bid = vip_token.bid, # TODO would this ever be different?
        )


    # TODO return final token
    def cast_ballot(self, vip_token: AuthToken) -> AuthToken:
        LOG_CALL()
        raise NotImplementedError
