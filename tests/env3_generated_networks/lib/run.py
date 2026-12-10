import subprocess
import time

from .arion_network import arion_subprocess_kwargs, arion_network_up
from .config        import resolve_test_config, HashedTestConfig, ResolvedTestConfig
from .setup_fns     import run_setup_fns
from .tmpdir        import init_test_tmpdir, lock_test_tmpdir
from hypothesis     import given, settings, seed, Phase
from hypothesis     import strategies as st
from pathlib        import Path
from pathlib        import Path
from typing         import Callable
from egc            import await_blocks
from egc.core.utils import make_log_call

import logging


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def wait_n_blocks(n: int = 1):
    LOG_CALL()
    n = int(n)
    LOG.warning(f'Waiting {n} blocks for any previous TXs to confirm.')
    await_blocks(n)


def run_egc_scripts_cached(
        request,
        cfg: HashedTestConfig,
        env3_tmp_root: Path,
        env3_arion_dir: Path,
    ) -> ResolvedTestConfig:
    LOG_CALL()
    run = getattr(request.node, "execution_count", 1)  # set by pytest-rerunfailures
    rcfg = resolve_test_config(cfg=cfg, tmp_root=env3_tmp_root, run=run)
    with lock_test_tmpdir(cfg=rcfg):
        log_path = rcfg.log_path()
        if not log_path.exists():
            # the test hasn't been run already
            init_test_tmpdir(cfg=rcfg)
            run_setup_fns(cfg=rcfg)
            with arion_network_up(cfg=rcfg, arion_dir=env3_arion_dir):
                wait_n_blocks(1)
                run_egc_scripts(cfg=rcfg, arion_dir=env3_arion_dir)
    return rcfg

def prerun_egc_scripts(final_test_fn_from_rcfg):
    LOG_CALL()
    def fn_from_fixtures(
            request,
            cfg: HashedTestConfig,
            env3_tmp_root: Path,
            env3_arion_dir: Path
        ):
        rcfg = run_egc_scripts_cached(request, cfg, env3_tmp_root, env3_arion_dir)
        return final_test_fn_from_rcfg(rcfg)
    return fn_from_fixtures


# TODO timeout env var?
def run_egc_scripts(cfg: ResolvedTestConfig, arion_dir: Path, timeout=60*60):
    """Exec /script.sh in each container and log to logfiles. This can be much
    simpler than the old run_many_in_containers, because it only needs to
    manage one long-running script per node."""
    LOG_CALL()

    start = time.monotonic()
    LOG.debug(f'start: {start}')
    deadline = start + timeout
    LOG.debug(f'deadline: {deadline}')

    tmpdir_path = cfg.tmpdir_path()
    procs = {} # node_name -> (proc, log_path)
    node_names = cfg.node_names()
    kwargs = arion_subprocess_kwargs(cfg, arion_dir)
    LOG.debug(f'kwargs: {kwargs}')

    for node_name in node_names:
        log_path = cfg.private_path(node_name) / 'egc' / 'script.log'
        log_handle = log_path.open('w', buffering=1) # TODO 'a' mode?
        # stdbuf here is to force the log to flush line by line
        service_name = f'{node_name}-egc'
        cmd = ['arion', 'exec', '-T', service_name, '--', 'stdbuf', '-oL', '-eL', '/script.sh']
        LOG.debug(f'cmd: {cmd}')
        p = subprocess.Popen(
            cmd,
            stdout = log_handle,
            stderr = subprocess.STDOUT,
            text = True,
            **kwargs,
        )
        procs[node_name] = (p, log_handle)

    # works most of the time, but truncates logs mysteriously on timeout:
    # for node_name, (p, log_handle) in procs.items():
    #     try:
    #         p.communicate(timeout=timeout)
    #     except subprocess.TimeoutExpired:
    #         p.kill()
    #         p.communicate()
    #     finally:
    #         log_handle.close()

    for node_name, (p, log_handle) in procs.items():
        status = 'ok'
        try:
            p.communicate(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            status = 'TIMEOUT'
            p.kill()
            p.communicate()
        finally:
            elapsed = time.monotonic() - start
            log_handle.write(f'\n=== run_egc_scripts: {status} rc={p.returncode} '
                             f'elapsed={elapsed:.0f}s ===\n')
            log_handle.close()

    # results = {}
        # results[node_name] = p.returncode
    # TODO ignore error codes? not sure if helpful
    # error_codes = {k:v for k,v in results.items() if v != 0}
    # assert len(error_codes) == 0, f'Script error codes: {error_codes}'

    return
