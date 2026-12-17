import os
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
import logging
from typing import Optional
from egc import EgcBallot
from ..config import ContestsConfig, ResolvedTestConfig
from ....lib.json_utils import fancy_dumps, fancy_raw
from .... import strategies


LOG = logging.getLogger(__name__)


def ballots_from_vote_counts(cfg: ContestsConfig):
    # TODO manifest needed here too?
    raise NotImplementedError


def install_ballot_cfg(
        cfg: ResolvedTestConfig,
        device_number: int,
        ballot_number: int,
        # question: str,
        # answer: str,
        ballot: EgcBallot,
        spoil: bool,
    ):
    LOG.debug('install_ballot_cfg')
    node_name = f'device{device_number}'
    config_dir = cfg.private_path(node_name) / 'egc' / 'config'
    config_dir.mkdir(parents=True, exist_ok=True)
    # TODO handle multiple contests
    # ballot = {
    #     'question': question, # TODO escaping?
    #     'answer': answer,     # TODO escaping?
    # }
    LOG.debug(f'ballot: {ballot}')
    name = f'spoil-{ballot_number}' if spoil else f'cast-{ballot_number}'
    out = (config_dir / name).with_suffix('.json')
    LOG.debug(f'out: {out}')
    txt = fancy_dumps(ballot) # TODO ballot.to_json() instead?
    LOG.debug(f'txt: {txt}')
    out.write_text(txt)


# TODO generate these with hypothesis, either keeping totals or re-deriving them
def install_ballot_cfgs(cfg: ResolvedTestConfig):
    """Install a JSON file per scripted ballot, splitting them amongst encryption devices.
    Based on old election.py vote_commit_all."""
    LOG.debug('install_ballot_cfgs')

    ballots_so_far = 0 # for splitting ballots amongst devices

    n_devices = cfg.config.nodes.devices.count
    LOG.debug(f'n_devices: {n_devices}')

    # TODO handle more than one contest
    contest = cfg.config.ballots.contests[0]
    LOG.debug(f'contest: {contest}')

    for (answer, expected_totals) in contest.answers:
        LOG.debug(f'answer: {answer}')
        LOG.debug(f'expected_totals: {expected_totals}')

        for spoil_number in range(expected_totals.n_spoil):
            device_number = ballots_so_far % n_devices + 1
            install_ballot_cfg(cfg, device_number, spoil_number, ballot, spoil=True)
            ballots_so_far += 1

        for cast_number in range(expected_totals.n_cast):
            device_number = ballots_so_far % n_devices + 1
            install_ballot_cfg(cfg, device_number, cast_number, ballot, spoil=False)
            ballots_so_far += 1

        LOG.debug(f'ballots_so_far: {ballots_so_far}')
