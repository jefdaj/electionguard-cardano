from pydantic import BaseModel
from egc import EgcBallot, AuthToken # not *!
from .auth import AuthTokenOut
import logging


LOG = logging.getLogger(__name__)


class BallotSubmit(BaseModel):
    ballot: EgcBallot


class BallotSubmitOut(BaseModel):
    vip_token: AuthTokenOut
    # TODO add status_token: AuthToken


class BallotSpoil(BaseModel):
    pass


class BallotSpoilOut(BaseModel):
    vf_token: AuthToken


class BallotCast(BaseModel):
    pass


class BallotCastOut(BaseModel):
    vf_token: AuthToken
