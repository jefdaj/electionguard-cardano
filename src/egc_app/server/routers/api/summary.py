import json
from fastapi import APIRouter, Depends, HTTPException, Response
from egc_app.server.state import get_state
from egc_app import schemas
import shutil
from egc import *
from egc.core.utils import make_log_call


import logging
LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


router = APIRouter(prefix="/summary")


@router.get("")
async def summary_show(state=Depends(get_state)):
    LOG_CALL()
    summary = state.node.show_summary()
    LOG.debug(f'summary: {summary}')
    data = schemas.SummaryOut(summary = summary)
    LOG.debug(f'data: {data}')
    return data


@router.post("") # TODO put? depends on eventual protocol
async def summary_post(state=Depends(get_state)):
    LOG_CALL()
    tx = state.node.post_summary()
    # TODO this whole block as a util fn?
    try:
        state.node.await_tx_confirmed(tx, subscriber_too=True)
    except (asyncio.TimeoutError, TimeoutError):
        raise HTTPException(
            status_code = HTTP_504_GATEWAY_TIMEOUT,
            default = f"TX failed to confirm: {tx}",
        )
    return Response(status_code=201)
