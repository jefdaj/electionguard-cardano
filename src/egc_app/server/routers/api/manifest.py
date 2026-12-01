import asyncio
from fastapi import APIRouter, Depends, Response
from egc_app.server.state import get_state
from egc_app import schemas
from egc import EgcManifest
from egc.core.plutus.types import record

import logging
LOG = logging.getLogger(__name__)

router = APIRouter(prefix="/manifest")

@router.post("") # TODO /create?
async def manifest_create(data: dict, state=Depends(get_state)):
    # LOG.info(f'data: {data}')
    # TODO most of this goes in nodes.admin
    simple_manifest = EgcManifest.from_dict(data)
    LOG.info(f'simple_manifest: {simple_manifest}')
    full_manifest = simple_manifest.to_eg()
    LOG.info(f'full_manifest: {full_manifest}')
    # TODO reject if there's already a set of details? or should that update it?
    metadata = record.Manifest()
    s = state.node.store
    s.save_record_posting(metadata, full_manifest)
    return Response(status_code=201)
