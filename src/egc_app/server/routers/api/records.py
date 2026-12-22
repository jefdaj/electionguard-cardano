from fastapi import APIRouter, Depends, HTTPException, Query, Response
from egc_app.server.state import get_state
from egc_app import schemas
from typing import Annotated
import shutil
import time
from egc import *
from egc.core.utils import make_log_call
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


router = APIRouter(prefix="/records")


@router.get("")
async def records_list(state=Depends(get_state)):
    LOG_CALL()
    metas = [m for (p, m) in state.node.batch_list()] # already sorted
    LOG.debug(f'metas: {metas}')
    data = schemas.RecordsListOut(records=metas)
    LOG.debug(f'data: {data}')
    return data


@router.delete("")
async def records_drop(data: schemas.RecordsDrop, state=Depends(get_state)):
    LOG_CALL()
    # reverse so affected indexes don't change during delete
    idxs = sorted(data.indexes_to_drop, reverse=True)
    idxs = [i-1 for i in idxs] # make zero indexed
    relpaths = [p for (p, m) in state.node.batch_list()] # already sorted
    if idxs and (idxs[0] >= len(relpaths) or idxs[-1] < 0):
        raise HTTPException(400, "Index out of range")
    for i in idxs:
        relpath = relpaths[i]
        LOG.info(f'delete record {i+1}: {relpath}') # display as 1-indexed
        # path.unlink(missing_ok=False) # TODO store call
        state.node.batch_drop(relpath)


@router.post("/post", status_code=201)
def records_post(data: schemas.RecordsPost, state=Depends(get_state)):
    LOG_CALL()
    LOG.debug(f'data: {data}')
    new_egc_phase = None if data.new_phase is None else EgcPhase(data.new_phase.egc_phase_value)
    LOG.debug(f'new_egc_phase: {new_egc_phase}')

    # TODO how should this actually be handled?
    if len(state.node.batch_list()) == 0:
        return Response(status_code=201)

    tx = state.node.batch_post(
        indexes   = data.indexes_to_post,
        min_size  = data.min_size,
        max_size  = data.max_size,
        all_      = data.all_, # node will confirm each tx except the last one internally
        new_egc_phase = new_egc_phase,
    )
    try:
        # only wait for the last tx here in case of --all
        state.node.await_tx_confirmed(tx)
    except (asyncio.TimeoutError, TimeoutError):
        raise HTTPException(
            status_code = HTTP_504_GATEWAY_TIMEOUT,
            default = f"TX failed to confirm: {tx}",
        )
    return Response(status_code=201)


@router.get("/await", status_code=200)
async def records_await(params: Annotated[schemas.RecordsAwait, Query()], state=Depends(get_state)):
    LOG_CALL()
    state.node.await_records(timeout=params.timeout)
    # TODO do I have to return anything?
