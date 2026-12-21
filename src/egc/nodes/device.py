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
        self.manifest:          Optional[eg.Manifest]                  = None
        self.mediator:          Optional[eg.EncryptionMediator]        = None
        self.internal_manifest: Optional[eg.InternalManifest]          = None # TODO remove?
        self.context:           Optional[eg.CiphertextElectionContext] = None # TODO remove?
        self.ballots_cipher:    Optional[eg.DataStore]                 = None
        self.ballots_final:     Optional[eg.DataStore]                 = None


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

        # self.ballot_box = eg.BallotBox(
        #     internal_manifest, context, self.ballot_store
        # )
        # LOG.debug(f'ballot_box: {self.ballot_box}')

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
        LOG.debug(f'ciphertext: {ciphertext}')
        assert isinstance(ciphertext, eg.CiphertextBallot)

        assert not ciphertext.object_id in self.ballots_cipher, f'{ciphertext.object_id} already submitted'
        assert not ciphertext.object_id in self.ballots_final , f'{ciphertext.object_id} already finalized'

        # save the ciphertext version (with nonces) locally for use in spoil later
        self.ballots_cipher.set(ciphertext.object_id, ciphertext)
        LOG.debug(f'ballots_cipher: {self.ballots_cipher.__dict__}')

        # "submit" it (in EG terms, not on chain yet)
        # note we use our own edited submit_ballot_to_box fn here
        # TODO is this right? there's no corresponding reference implementation
        # submitted: eg.SubmittedBallot = submit_ballot_to_box(
        #     ciphertext,
        #     eg.BallotBoxState.UNKNOWN,
        #     self.internal_manifest,
        #     self.context,
        #     self.ballots_submitted,
        # )

        # remove nonces for posting on chain but don't mark cast or spoiled yet
        submitted = eg.submit_ballot(ciphertext, state = eg.BallotBoxState.UNKNOWN)

        LOG.debug(f'submitted: {submitted}')
        if submitted is None:
            # EG returns None here
            raise Exception(f'Ballot {submitted.object_id} failed validity check!')
        assert isinstance(submitted, eg.SubmittedBallot)
        assert submitted.nonce is None # TODO other nonces to check too?
        assert submitted.object_id == plaintext.object_id
        assert submitted.object_id == ciphertext.object_id

        # save submitted version (nonces removed) as a record for posting
        bid = submitted.object_id
        LOG.debug(f'bid: {bid}')
        meta = BallotSubmitted(ballot_id=bid)
        LOG.debug(f'meta: {meta}')
        # TODO before or after creating vip token?
        self.store.save_record_posting(meta, submitted)

        # return vip token
        vip_token = self.auth_station.submit(ballot_id=bid) # str/bytes ok here?
        LOG.debug(f'vip_token: {vip_token}')
        return vip_token


    def challenge_ballot(self, vip_token: AuthToken, spoil: bool) -> AuthToken:
        LOG_CALL()

        # check that this vip token has a corresponding valid vote in progress,
        # and fetch its ballot id
        LOG.debug(f'vip_token: {vip_token}')
        bid: BallotId = self.auth_station.authorize_challenge(vip_token=vip_token)
        LOG.debug(f'bid: {bid}')
        bid_str = ballot_id_to_string(bid)
        LOG.debug(f'bid str: {bid_str}')

        # create metadata
        LOG.debug(f'spoil: {spoil}')
        if spoil:
            meta = BallotSpoiled(ballot_id=bid)
        else:
            # In this case we don't bother posting the actual ballot again.
            # We just post a notice that it was cast.
            # TODO anything wrong with that?
            meta = CastNotice(ballot_id=bid)
        LOG.debug(f'meta: {meta}')

        # create the cast/spoil record and save it for posting soon
        ciphertext = self.ballots_cipher.get(bid_str)
        LOG.debug(f'ciphertext: {ciphertext}')

        if spoil:
            final: eg.SubmittedBallot = eg.spoil_ballot(ballot=ciphertext)
        else:
            final: eg.SubmittedBallot = eg.cast_ballot(ballot=ciphertext)
        LOG.debug(f'final: {final}')

        self.ballots_final.set(final.object_id, final)
        LOG.debug(f'ballots_final: {self.ballots_final.__dict__}')

        # spend the vip token and issue a new final token
        final_token: AuthToken = self.auth_station.complete_challenge(
            vip_token = vip_token,
            spoiled = spoil, # TODO does it actually need to know which?
        )
        assert isinstance(final_token, AuthToken)
        LOG.debug(f'final_token: {final_token}')

        # TODO remove ciphertext from first store here?

        return final_token


    def cast_ballot(self, vip_token: AuthToken) -> AuthToken:
        LOG_CALL()
        return self.challenge_ballot(vip_token, spoil=False)


    def spoil_ballot(self, vip_token: AuthToken) -> AuthToken:
        LOG_CALL()
        return self.challenge_ballot(vip_token, spoil=True)
