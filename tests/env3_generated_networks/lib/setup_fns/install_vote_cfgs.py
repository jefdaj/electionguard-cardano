import os
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
import logging
from typing import Optional
from ..config import ResolvedTestConfig
from ....lib.json_utils import fancy_dumps, fancy_raw

LOG = logging.getLogger(__name__)


# TODO rename ballot config?
def install_vote_cfg(
        cfg: ResolvedTestConfig,
        device_number: int,
        vote_number: int,
        answer: str,
        spoil: bool,
    ):
    LOG.debug('install_vote_cfg')
    node_name = f'device{device_number}'
    config_dir = cfg.private_path(node_name) / 'egc' / 'config'
    config_dir.mkdir(parents=True, exist_ok=True)
    # TODO handle multiple contests
    vote = {
        'answer': answer, # TODO any escaping needed?
        # 'spoil': spoil,
    }
    LOG.debug(f'vote: {vote}')
    name = f'spoil-{vote_number}' if spoil else f'cast-{vote_number}'
    out = (config_dir / name).with_suffix('.json')
    LOG.debug(f'out: {out}')
    txt = fancy_dumps(vote)
    LOG.debug(f'txt: {txt}')
    out.write_text(txt)


# TODO rename ballot configs?
def install_vote_cfgs(cfg: ResolvedTestConfig):
    """Install a JSON file per scripted vote, splitting them amongst encryption devices.
    Based on old election.py vote_commit_all."""
    LOG.debug('install_vote_cfgs')

    votes_so_far = 0 # for splitting votes amongst devices

    n_devices = cfg.config.nodes.devices.count
    LOG.debug(f'n_devices: {n_devices}')

    # TODO handle more than one contest
    contest = cfg.config.votes.contests[0]
    LOG.debug(f'contest: {contest}')

    for (answer, expected_totals) in contest.answers:
        LOG.debug(f'answer: {answer}')
        LOG.debug(f'expected_totals: {expected_totals}')

        for spoil_number in range(expected_totals.n_spoil):
            device_number = votes_so_far % n_devices + 1
            install_vote_cfg(cfg, device_number, spoil_number, answer, spoil=True)
            votes_so_far += 1

        for cast_number in range(expected_totals.n_cast):
            device_number = votes_so_far % n_devices + 1
            install_vote_cfg(cfg, device_number, cast_number, answer, spoil=False)
            votes_so_far += 1

        LOG.debug(f'votes_so_far: {votes_so_far}')
