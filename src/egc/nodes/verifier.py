import time
from pathlib import Path
from typing import List, Optional
from ..core import *
from ..core.utils import make_log_call
# from .observer import ObserverNode
from pycardano import *
from dataclasses import replace
import logging

LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


# TODO ObserverNode, or just ElectionNode?
class VerifierNode(ElectionNode):

    def __init__(
        self,

        # Where to keep records_posting, records_verified, and other files as needed.
        private_dir: Path,

        # election: ElectionContext,
        election_cfg: ElectionConfig,

        # For deriving the ChannelId
        role: str = 'verifier',
        role_index: int = 1,

        # No need for keys_dir or key_name if you pass an existing wallet.
        # You can also omit them without passing wallet, in which case a new
        # Wallet will generated based on the role + index and saved in the
        # default dir. This logic is handled by the Publisher.
        wallet: Optional[Wallet] = None,
        keys_dir: Optional[Path] = None,
        key_name: Optional[Path] = None,

    ):
        LOG_CALL()
        super().__init__(
            private_dir = private_dir,
            role       = role,
            role_index = role_index,
            election_cfg    = election_cfg,
            wallet     = wallet,
            keys_dir   = keys_dir,
            key_name   = key_name,
        )
