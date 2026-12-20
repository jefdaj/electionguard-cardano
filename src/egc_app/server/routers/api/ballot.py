import asyncio
from fastapi import APIRouter, Depends, Response
from egc.core.utils import make_log_call
from egc_app.server.state import get_state
from egc_app import schemas
# from egc import CeremonyDetails
from egc.core.plutus.types import record
# from electionguard import key_ceremony as eg_ceremony
from fastapi import HTTPException
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


router = APIRouter(prefix="/ballot")


# TODO add /ballot/status for people to check with verifiers


@router.post("/submit")
async def ballot_submit(data: schemas.BallotSubmit, state=Depends(get_state)):
    LOG_CALL()
    LOG.debug(f'data: {data}')
    vip_token = state.node.submit_ballot(ballot=data.ballot)
    LOG.debug(f'vip_token: {vip_token}')
    qr_str = vip_token.to_qr_str()
    data = schemas.BallotSubmitOut(
        vip_token = schemas.AuthTokenOut(qr_str=qr_str)
        # TODO add status token
    )
    LOG.debug(f'data: {data}')
    return data


