from pydantic import BaseModel
from egc import EgcManifest
import logging


LOG = logging.getLogger(__name__)


class BallotSubmit(BaseModel):
    pass
    # TODO what should this hold? whatever loading ballot json provides i guess


class BallotSubmitOut(BaseModel):
    vip_token: AuthToken


class BallotSpoil(BaseModel):
    pass


class BallotSpoilOut(BaseModel):
    vf_token: AuthToken


class BallotCast(BaseModel):
    pass


class BallotCastOut(BaseModel):
    vf_token: AuthToken
