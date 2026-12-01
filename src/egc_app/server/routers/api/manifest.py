import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state

import logging
LOG = logging.getLogger(__name__)

router = APIRouter(prefix="/manifest")

@router.post("") # TODO /create?
async def manifest_create(data: dict, state=Depends(get_state)):
    state.node.create_manifest(data)
    return Response(status_code=201)
