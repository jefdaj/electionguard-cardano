import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state

import logging
LOG = logging.getLogger(__name__)

router = APIRouter(prefix="/device")

@router.post("") # TODO /create?
async def device_announce(state=Depends(get_state)):
    tx = state.node.announce_device()
    # TODO this whole block as a util fn?
    try:
        state.node.await_tx_confirmed(tx, subscriber_too=True)
    except (asyncio.TimeoutError, TimeoutError):
        raise HTTPException(
            status_code = HTTP_504_GATEWAY_TIMEOUT,
            default = f"TX failed to confirm: {tx}",
        )
    return Response(status_code=201)
