import asyncio
from fastapi import APIRouter, Depends, Response
from egc import *
from egc_app.server.state import get_state
from egc_app import schemas
from egc.core.plutus.types import record
from fastapi import HTTPException
import logging


LOG = logging.getLogger(__name__)


router = APIRouter(prefix="/manifest")


@router.get("")
async def manifest_show(state=Depends(get_state)):
    try:
        manifest = state.node.store.load_verified_record_by_metadata(
            record.Manifest()
        )
        LOG.debug(f'manifest: {manifest}')
        egc_manifest = EgcManifest.from_eg(manifest)
        LOG.debug(f'egc_manifest: {egc_manifest}')
        out = schemas.ManifestShowOut(manifest=egc_manifest)
        return out
    except TimeoutError:
        raise HTTPException(404) # TODO 409? something else?


@router.post("") # TODO /create?
async def manifest_create(data: dict, state=Depends(get_state)):
    state.node.create_manifest(data)
    return Response(status_code=201)

