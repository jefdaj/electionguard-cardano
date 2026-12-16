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

from egc.core import qrcodes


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
                   issuer: bytes, recipient: bytes, bid: bytes, cid: bytes) -> bytes:
    # deterministic CBOR array; excludes sig. Order matters.
    return cbor2.dumps([int(kind), jti, int(exp), issuer, recipient, bid, cid])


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
    cid: bytes = b""           # IPFS CID (raw bytes) when relevant, else empty
    sig: bytes = b""           # 64-byte Ed25519 signature
    # TODO one specific authorized device so they don't need a shared on chain nullifier set

    # ---- signing / verification ----
    def _payload(self) -> bytes:
        return _signing_bytes(
            self.kind,
            self.jti,
            self.exp,
            self.issuer,
            self.recipient,
            self.bid,
            self.cid
        )

    def sign(self, sk: PaymentSigningKey) -> "AuthToken":
        self.sig = sk.sign(self._payload())
        return self

    def verify(self) -> bool:
        try:
            VerifyKey(self.issuer).verify(self._payload(), self.sig)
        except BadSignatureError:
            return False
        return True

    def expired(self, now: Optional[int] = None) -> bool:
        return (now or int(time.time())) > self.exp

    # ---- QR (matches your existing pattern) ----
    def to_qr_str(self) -> str:
        blob = cbor2.dumps([
            int(self.kind),
            self.jti,
            self.exp,
            self.issuer,
            self.recipient,
            self.bid,
            self.cid,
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
        txt = ''.join(l.strip() for l in s.splitlines())
        words = txt.split(':')
        prefix = words[:2]
        assert prefix[0] == 'egc'
        assert prefix[1] in ['oktovote', 'voteinprogress', 'ivoted']
        blob = words[2]
        kind, jti, exp, issuer, recipient, bid, cid, sig = cbor2.loads(
            base64.urlsafe_b64decode(blob.encode()))
        return cls(AuthKind(kind), jti, exp, issuer, recipient, bid, cid, sig)


def token_prefix(tok: AuthToken) -> str:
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
        self._spent = HexByteSet()

    def spend(self, jti: bytes) -> bool:
        if jti in self._spent:
            return False
        self._spent.add(jti)
        return True


# ---- trust registry -----

class AuthSources:
    """Wraps the on-chain set of authorized issuer hashes."""

    def __init__(self, hashes: set[VerificationKeyHash]):
        self._hashes = hashes  # normalized from chain

    def is_trusted(self, issuer: bytes) -> bool:
        vk = PaymentVerificationKey.from_primitive(issuer)
        return vk.hash() in self._hashes

    def refresh(self, hashes: set[VerificationKeyHash]) -> None:
        self._hashes = hashes


def verify_token(tok: AuthToken, registry: AuthSources) -> None:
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
DEFAULT_TTL = 15 * 60  # seconds


class AuthStation:
    def __init__(
            self,
            sk: PaymentSigningKey,
            registry: AuthSources,
            nullifiers: AuthNullifiers,
            own_channel_id: bytes,
            recipient_channel_id: bytes
        ):
        self.sk = sk
        self.pk = PaymentVerificationKey.from_signing_key(sk).payload  # 32 bytes
        self.registry = registry
        self.nullifiers = nullifiers
        self.own_channel_id = own_channel_id
        self.recipient_channel_id = recipient_channel_id # TODO only one set at creation, right?

    def _issue(self, kind: AuthKind, bid: bytes = b"", cid: bytes = b"",
               ttl: int = DEFAULT_TTL) -> AuthToken:
        return AuthToken(
            kind=kind, jti=os.urandom(16), exp=int(time.time()) + ttl,
            issuer=self.pk, recipient=self.recipient_channel_id, bid=bid, cid=cid,
        ).sign(self.sk)

    def _accept(self, tok: AuthToken, expected: AuthKind) -> AuthToken:
        verify_token(tok, self.registry)
        if tok.kind != expected:
            raise PermissionError(f"expected {expected}, got {tok.kind}")
        if not self.nullifiers.spend(tok.jti):   # atomic single-use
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
    def submit(self, ballot_id: bytes, ballot_cid: bytes) -> AuthToken:
        return self._issue(AuthKind.VOTE_IN_PROGRESS, bid=ballot_id, cid=ballot_cid)

    # vote-in-progress -> i-voted
    # TODO add optional ok-to-vote if spoiled
    def challenge(self, vip_token: AuthToken, spoiled: bool,
            final_bid: bytes, final_cid: bytes) -> AuthToken:
        self._accept(vip_token, AuthKind.VOTE_IN_PROGRESS)    # consumes in-progress
        # ...record cast/spoil decision in ElectionGuard...
        ivoted = self._issue(AuthKind.VOTE_FINALIZED, bid=final_bid, cid=final_cid)
        # reissue = self._issue(AuthKind.OK_TO_VOTE) if spoiled else None
        # return ivoted, reissue
        return ivoted
