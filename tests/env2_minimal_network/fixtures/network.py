import pytest
import os
import subprocess
import time
from pathlib import Path
from egc import *
from egc.core.utils import make_log_call
import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


# TODO alias for package scope to match the others

# TODO what should this yield, if anything?
# TODO how to force arion down on pytest exceptions, keyboardinturrupt etc?
@pytest.fixture(scope='module')
def env2_arion_network(request):
    compose_dir = Path(__file__).parent.parent
    env = os.environ.copy()
    env["COMPOSE_PROGRESS"] = "quiet"

    # works, but probably loses error messages:
    # subprocess.run(["arion", "down", "--remove-orphans", "--volumes"], cwd=compose_dir, check=True, env=env, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    # subprocess.run(["arion", "up", "-d"], cwd=compose_dir, check=True, env=env, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

    proc = subprocess.run(["arion", "down", "--remove-orphans", "--volumes"], cwd=compose_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        print(proc.stdout, end="", file=sys.stderr)

    proc = subprocess.run(["arion", "up", "-d"], cwd=compose_dir, check=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        print(proc.stdout, end="", file=sys.stderr)

    time.sleep(10) # TODO remove?
    try:
        yield compose_dir # TODO or parse arion cat /docker inspect? or None?
    finally:
        proc = subprocess.run(["arion", "down", "--remove-orphans", "--volumes"], cwd=compose_dir, check=False, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if proc.returncode != 0:
            print(proc.stdout, end="", file=sys.stderr)

@pytest.fixture(scope='module')
def env2_ogmios(env2_arion_network) -> OgmiosV6ChainContext:
    ctx = OGMIOS_CTX
    deadline = time.monotonic() + OGMIOS_TIMEOUT_SEC
    while True:
        try:
            health = ogmios_health_sync()
            status = health["connectionStatus"]
            sync   = health["networkSynchronization"]
        except:
            status = None
            sync   = None
        if status == "connected" and int(sync) == 1:
            LOG.debug('ogmios connected and synced')
            LOG.debug(f'ogmios: {ctx}')
            return ctx
        if time.monotonic()  >= deadline:
            raise TimeoutError(f'ogmios not ready after {OGMIOS_TIMEOUT_SEC}s.')
        time.sleep(OGMIOS_POLL_SEC)

@pytest.fixture(scope='module')
def env2_records_posting_dir(env2_tmp_root: Path):
        return env2_tmp_root / 'env2_ipfs' / 'records' / 'posting'

@pytest.fixture(scope='module')
def env2_records_rejected_dir(env2_tmp_root: Path):
        return env2_tmp_root / 'env2_ipfs' / 'records' / 'rejected'

@pytest.fixture(scope='module')
def env2_records_verified_dir(env2_tmp_root: Path):
        return env2_tmp_root / 'env2_ipfs' / 'records' / 'verified'


@pytest.fixture(scope='module')
def env2_record_store(
        env2_records_posting_dir : Path,
        env2_records_rejected_dir: Path,
        env2_records_verified_dir: Path,
    ):
    LOG_CALL()
    return RecordStore(
        env2_records_posting_dir,
        env2_records_rejected_dir,
        env2_records_verified_dir,
    )


@pytest.fixture(scope='module')
def env2_verifier(env2_record_store):
    LOG_CALL()
    return Verifier(
        store = env2_record_store,
        verifier_id = 'verifier1', # TODO something env2 specific?
    )


@pytest.fixture(scope='module')
def env2_ipfs(
    env2_arion_network,
    env2_record_store: RecordStore,
    env2_verifier: Verifier,
):
    LOG_CALL()
    ipfs_ = IPFSService(
        store = env2_record_store,
        verifier = env2_verifier,
    )
    ipfs_.start()
    ipfs_.wait_until_stable_sync()
    yield ipfs_
    ipfs_.stop()
