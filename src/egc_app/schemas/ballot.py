from pydantic import BaseModel
from egc import EgcBallot, AuthToken # not *!
from .auth import AuthTokenOut
import logging


LOG = logging.getLogger(__name__)


class BallotSubmit(BaseModel):
    ballot: EgcBallot


class BallotSubmitOut(BaseModel):
    vip_token: AuthTokenQR
    # TODO add status_token?


class BallotSpoil(BaseModel):
    vip_token: AuthTokenQR


class BallotSpoilOut(BaseModel):
    vf_token: AuthTokenQR


class BallotCast(BaseModel):
    vip_token: AuthTokenQR


class BallotCastOut(BaseModel):
    vf_token: AuthTokenQR
