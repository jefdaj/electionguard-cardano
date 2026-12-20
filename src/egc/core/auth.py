from __future__ import annotations
import base64, os, time
from dataclasses import dataclass, field, fields, asdict
from enum import IntEnum
from typing import Optional

import json

import cbor2
from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError
from pycardano import PaymentSigningKey, PaymentVerificationKey, VerificationKeyHash

from egc.core.plutus import BallotId, ballot_id_to_string
from egc.core.utils import make_log_call
from egc.core import qrcodes
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


"""Minimal auth tokens to support use in demos.

See here for the rest of the design so far:
github.com/jefdaj/electionguard-cardano/tree/trunk/catalyst/milestone3/tokens-and-stations

The check-in station with ok-to-vote tokens, etc. will be implemented after fund13;
for now the minimal version is just vote-in-progress tokens local to each device.
"""


class AuthKind(IntEnum):
    # OK_TO_VOTE = 0 # issued by check-in station
    VOTE_IN_PROGRESS = 0 # issued on submit
    VOTE_FINALIZED = 1 # issued at challenge station as the end receipt
    # TODO extra optional auth for "I voted" NFT? or just issue that directly at checkin?


# ---- canonical signing payload -------------------------------------------------
def _signing_bytes(kind: int, jti: bytes, exp: int,
                   issuer: bytes, recipient: bytes, bid: bytes) -> bytes:
    LOG_CALL()
    # deterministic CBOR array; excludes sig. Order matters.
    return cbor2.dumps([int(kind), jti, int(exp), issuer, recipient, bid])


class HexReprMixin:
    def __repr__(self):
        parts = []
        for f in fields(self):
            v = getattr(self, f.name)
            v = "'" + v.hex() + "'" if isinstance(v, (bytes, bytearray)) else repr(v)
            parts.append(f"{f.name}={v}")
        return f"{type(self).__name__}({', '.join(parts)})"


@dataclass(repr=False)
class AuthToken(HexReprMixin):
    kind: AuthKind
    jti: bytes                 # 16 random bytes, the nullifier id
    exp: int                   # unix seconds
    issuer: bytes              # issuer Ed25519 pubkey (32 bytes)

    # TODO use pubkey here? not sure it matters since ids will come from on chain
    recipient: bytes           # recipient ChannelId (raw bytes), to prevent double-spends

    bid: bytes = b""           # Ballot ID (raw bytes) when relevant, else empty

    # TODO is cid important here? if so, need to add the file to ipfs early to get it
    # cid: bytes = b""           # IPFS CID (raw bytes) when relevant, else empty

    sig: bytes = b""           # 64-byte Ed25519 signature
    # TODO one specific authorized device so they don't need a shared on chain nullifier set

    # ---- signing / verification ----
    def _payload(self) -> bytes:
        LOG_CALL()
        return _signing_bytes(
            self.kind,
            self.jti,
            self.exp,
            self.issuer,
            self.recipient,
            self.bid,
            # self.cid
        )

    def sign(self, sk: PaymentSigningKey) -> "AuthToken":
        LOG_CALL()
        self.sig = sk.sign(self._payload())
        return self

    def verify(self) -> bool:
        LOG_CALL()
        try:
            VerifyKey(self.issuer).verify(self._payload(), self.sig)
        except BadSignatureError:
            return False
        return True

    def expired(self, now: Optional[int] = None) -> bool:
        LOG_CALL()
        return (now or int(time.time())) > self.exp

    # ---- QR (matches your existing pattern) ----
    def to_qr_str(self) -> str:
        LOG_CALL()
        blob = cbor2.dumps([
            int(self.kind),
            self.jti,
            self.exp,
            self.issuer,
            self.recipient,
            self.bid,
            # self.cid,
            self.sig
        ])
        blob = base64.urlsafe_b64encode(blob).decode()
        qr_str = ':'.join([
            'egc',
            token_prefix(self), # this is extra for human readability
            blob
        ])
        return qr_str

    @classmethod
    def from_qr_str(cls, s: str) -> "AuthToken":
        LOG_CALL()
        txt = ''.join(l.strip() for l in s.splitlines())
        words = txt.split(':')
        prefix = words[:2]
        assert prefix[0] == 'egc'
        assert prefix[1] in ['oktovote', 'voteinprogress', 'final'] # TODO 'finalized'?
        blob = words[2]
        kind, jti, exp, issuer, recipient, bid, sig = cbor2.loads(
            base64.urlsafe_b64decode(blob.encode()))
        return cls(AuthKind(kind), jti, exp, issuer, recipient, bid, sig)


def token_prefix(tok: AuthToken) -> str:
    LOG_CALL()
    return str(tok.kind.name).lower().replace('_', '')


# ---- single-use nullifier store (could go on chain later if needed) -------------------


class HexByteSet(set):
    "Just makes a set[bytes] more human readable."

    def __repr__(self):
        return "{" + ", ".join(
            v.hex() if isinstance(v, (bytes, bytearray)) else repr(v)
            for v in self
        ) + "}"
    def __or__(self, o):  return HexByteSet(super().__or__(o))
    def __and__(self, o): return HexByteSet(super().__and__(o))
    def __sub__(self, o): return HexByteSet(super().__sub__(o))
    def __xor__(self, o): return HexByteSet(super().__xor__(o))
    def copy(self):       return HexByteSet(self)


class AuthNullifiers:
    """Atomic insert-if-absent. In-memory for now."""

    def __init__(self) -> None:
        LOG_CALL()
        self._spent = HexByteSet()

    def spend(self, jti: bytes) -> bool:
        LOG_CALL()
        if jti in self._spent:
            return False
        self._spent.add(jti)
        return True

    def test(self, jti: bytes) -> bool:
        LOG_CALL()
        return jti in self._spent


# ---- trust registry -----

class AuthSources:
    """Wraps the on-chain set of authorized issuer hashes."""

    def __init__(self, hashes: set[VerificationKeyHash]):
        LOG_CALL()
        self._hashes = hashes  # normalized from chain

    def is_trusted(self, issuer: bytes) -> bool:
        LOG_CALL()
        vk = PaymentVerificationKey.from_primitive(issuer)
        return vk.hash() in self._hashes

    def refresh(self, hashes: set[VerificationKeyHash]) -> None:
        LOG_CALL()
        self._hashes = hashes


def verify_token(tok: AuthToken, registry: AuthSources) -> None:
    LOG_CALL()
    # 1. authorization: issuer hash on chain
    if not registry.is_trusted(tok.issuer):
        raise PermissionError("issuer not in trust set")
    # 2. authentication: signature valid for that pubkey
    try:
        VerifyKey(tok.issuer).verify(tok._payload(), tok.sig)
    except BadSignatureError:
        raise PermissionError("bad signature")
    # 3. freshness
    if tok.exp < int(time.time()):
        raise PermissionError("expired")


# ---- stations ------------------------------------------------------------------
DEFAULT_TTL_SEC = 30 * 60


class AuthStation:
    def __init__(
            self,
            sk: PaymentSigningKey,
            registry: AuthSources,
            nullifiers: AuthNullifiers,
            own_channel_id: bytes,
            recipient_channel_id: bytes
        ):
        LOG_CALL()
        self.sk = sk
        self.pk = PaymentVerificationKey.from_signing_key(sk).payload  # 32 bytes
        self.registry = registry
        self.nullifiers = nullifiers
        self.own_channel_id = own_channel_id
        self.recipient_channel_id = recipient_channel_id # TODO only one set at creation, right?

    def _issue(self, kind: AuthKind, bid: bytes = b"",
               ttl: int = DEFAULT_TTL_SEC) -> AuthToken:
        LOG_CALL()
        return AuthToken(
            kind=kind, jti=os.urandom(16), exp=int(time.time()) + ttl,
            issuer=self.pk, recipient=self.recipient_channel_id, bid=bid,
        ).sign(self.sk)

    def _test(self, tok: AuthToken, expected: AuthKind) -> AuthToken:
        "Like _accept, but does not consume the token. Returns token unchanged."
        return self._accept(self, tok, expected, consume=False)

    def _accept(self, tok: AuthToken, expected: AuthKind, consume=True) -> AuthToken:
        "Verify and consume the token (by default), then return it."
        LOG_CALL()
        verify_token(tok, self.registry)
        if tok.kind != expected:
            raise PermissionError(f"expected {expected}, got {tok.kind}")
        if consume:
            if not self.nullifiers.spend(tok.jti):   # atomic single-use
                raise PermissionError("token already spent")
        else:
            if not self.nullifiers.test(tok.jti):   # not consumed
                raise PermissionError("token already spent")
        if tok.recipient != self.own_channel_id:
            raise PermissionError("token intended for another recipient")
        if not tok.verify():
            raise ValueError("bad signature")
        if tok.expired():
            raise ValueError("expired")
        return tok


class DeviceStation(AuthStation):
    # TODO split into SubmitStation, ChallengeStation?

    # vote-in-progress
    def submit(self, ballot_id: bytes) -> AuthToken:
        LOG_CALL()
        return self._issue(AuthKind.VOTE_IN_PROGRESS, bid=ballot_id)

    def authorize_challenge(self, vip_token: AuthToken) -> Optional[BallotId]:
        """Part 1 of the challenge: does the token match a vote in progress?
        If so, return the ballot_id. Token not consumed yet.
        If no valid vote in progress, return None.
        """
        LOG_CALL()
        LOG.debug(f'vip_token: {vip_token}')
        try:
            self._test(vip_token, AuthKind.VOTE_IN_PROGRESS)
            bid = vip_token.bid
            LOG.debug(f'bid str: {ballot_id_to_string(bid)}')
            return bid
        except:
            LOG.error('No valid vote in progress for token.')
            # TODO throw custom error here?
            return None

    # vote-in-progress -> final
    # TODO add optional ok-to-vote too if spoiled for full auth workflow
    def complete_challenge(self, vip_token: AuthToken, spoiled: bool) -> AuthToken:
        """Part 2 of the challenge, to be done after creating the challenge
        ballot. Consumes the VIP token and produces a final token. In the full
        version, will also issue an authorization for the check-in desk to
        create a new OK_TO_VOTE.
        """
        LOG_CALL()
        LOG.debug(f'vip_token: {vip_token}')
        bid = vip_token.bid
        LOG.debug(f'bid str: {ballot_id_to_string(bid)}')
        self._accept(vip_token, AuthKind.VOTE_IN_PROGRESS) # consumes in-progress
        final_token = self._issue(AuthKind.VOTE_FINALIZED, bid=bid)
        # reissue = self._issue(AuthKind.OK_TO_VOTE) if spoiled else None
        # return final, reissue
        return final_token
