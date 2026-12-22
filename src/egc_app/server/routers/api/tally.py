import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state
from egc_app import schemas
from egc import CeremonyDetails
from egc.core.plutus.types import record
from electionguard import key_ceremony as eg_ceremony


import logging
LOG = logging.getLogger(__name__)


router = APIRouter(prefix="/tally")


@router.post("/create")
async def tally_create(state=Depends(get_state)):
    state.node.store.tally_create()
    return Response(status_code=201)


@router.post("/share")
async def tally_share(state=Depends(get_state)):
    state.node.store.tally_share()
    return Response(status_code=201)


@router.post("/combine")
async def tally_combine(state=Depends(get_state)):
    tx = state.node.tally_combine()
    return Response(status_code=201)
