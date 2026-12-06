import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state

import logging
LOG = logging.getLogger(__name__)

router = APIRouter(prefix="/device")

@router.post("") # TODO /create?
async def device_announce(state=Depends(get_state)):
    state.node.announce_device()
    return Response(status_code=201)
