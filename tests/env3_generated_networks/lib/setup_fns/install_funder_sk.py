import os
import shutil
from pathlib import Path
from ..config import ResolvedTestConfig

def install_funder_sk(cfg: ResolvedTestConfig):
    "Copy ./keys/dev.sk -> admin private dir for use in init_election."

    host_keys_dir   = Path(os.environ.get('EGC_WALLET_DIR', 'keys')) # TODO better default?
    egc_private_dir = cfg.private_path('admin') / 'egc'
    config_dir      = egc_private_dir / 'config'

    egc_private_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    host_sk_path  = host_keys_dir  / 'dev.sk' # source
    admin_sk_path = config_dir / 'funder.sk'  # destination
    shutil.copy(host_sk_path, admin_sk_path)
