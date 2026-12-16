from pydantic import BaseModel
import logging


LOG = logging.getLogger(__name__)


class BallotListOut(BaseModel):
    question: str
    answers: list[str]
    # TODO handle multiple contests
    # TODO handle no contests yet (manifest not published)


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
