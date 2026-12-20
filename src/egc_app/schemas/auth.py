from pydantic import BaseModel
import logging


LOG = logging.getLogger(__name__)


class AuthTokenOut(BaseModel):
    qr_str: str
    # TODO schema version?
