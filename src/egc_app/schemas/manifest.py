from pydantic import BaseModel
from egc import EgcManifest
import logging


LOG = logging.getLogger(__name__)


class ManifestShowOut(BaseModel):
    manifest: EgcManifest
