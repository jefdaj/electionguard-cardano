import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state
from egc_app import schemas
from egc import CeremonyDetails
from egc.core.plutus.types import record
from electionguard import key_ceremony as eg_ceremony


import logging
LOG = logging.getLogger(__name__)


router = APIRouter(prefix="/ceremony")


@router.post("/create")
async def ceremony_create(data: schemas.CeremonyDetails, state=Depends(get_state)):
    # TODO reject if there's already a set of details? or should that update it?
    s = state.node.store
    metadata = record.CeremonyDetails()
    obj = eg_ceremony.CeremonyDetails(
        number_of_guardians = data.number_of_guardians,
        quorum = data.quorum,
    )
    s.save_record_posting(metadata, obj)
    return Response(status_code=201)


@router.get("")
async def ceremony_show(state=Depends(get_state)):
    s = state.node.store
    rec = s.load_verified_record_by_metadata(CeremonyDetails())
    LOG.debug(f'rec: {rec}')
    out = schemas.CeremonyDetails(
        number_of_guardians = rec.number_of_guardians,
        quorum = rec.quorum,
    )
    LOG.debug(f'ceremony_show out: {out}')
    return out


@router.post("/round1")
async def ceremony_round1(state=Depends(get_state)):
    tx = state.node.ceremony_round1()
    state.node.await_tx_confirmed(tx) # TODO what to return if error here?
    return Response(status_code=201)


@router.post("/round2")
async def ceremony_round2(state=Depends(get_state)):
    tx = state.node.ceremony_round2()
    state.node.await_tx_confirmed(tx) # TODO what to return if error here?
    return Response(status_code=201)


@router.post("/round3")
async def ceremony_round3(state=Depends(get_state)):
    tx = state.node.ceremony_round3()
    state.node.await_tx_confirmed(tx) # TODO what to return if error here?
    return Response(status_code=201)


@router.post("/finalize")
async def ceremony_finalize(state=Depends(get_state)):
    tx = state.node.publish_joint_key() # TODO rename ceremony_finalize?
    state.node.await_tx_confirmed(tx) # TODO what to return if error here?
    return Response(status_code=201)
