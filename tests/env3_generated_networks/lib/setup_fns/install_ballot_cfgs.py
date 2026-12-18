import os
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
import logging
from typing import Any, Optional
from egc import EgcVote, EgcBallot, EgcContestType
from ..config import ContestConfig, ContestsConfig, ResolvedTestConfig
from ....lib.json_utils import fancy_dumps, fancy_raw
from .... import strategies


LOG = logging.getLogger(__name__)


def ballots_from_vote_counts(cfg: ContestsConfig):
    # TODO manifest needed here too?
    raise NotImplementedError


def _build_ballots(
    contests: tuple[ContestConfig, ...],
    count_key: str,
) -> list[EgcBallot]:
    columns: list[list[dict[str, str]]] = []
    for contest in contests:

        question = contest.question
        selections = [
            # {"question": question, "answer": answer}
            EgcVote(question=question, answer=answer)
            for answer, counts in contest.answers
            for _ in range(getattr(counts, count_key))
        ]
        LOG.debug(f'selections: {selections}')

        columns.append(selections)
        LOG.debug(f'columns: {columns}')

    if len({len(col) for col in columns}) > 1:
        totals = {c["question"]: len(col) for c, col in zip(contests, columns)}
        raise ValueError(f"Contests have different {count_key} totals: {totals}")

    ballots = [list(row) for row in zip(*columns)]
    LOG.debug(f'ballots: {ballots}')

    egc_ballots = [EgcBallot(b) for b in ballots]
    LOG.debug(f'egc_ballots: {egc_ballots}')

    return egc_ballots


def expand_votes(
    cfg: ContestsConfig,
) -> tuple[list[EgcBallot], list[EgcBallot]]:
    """Expand vote counts into (cast, spoiled) lists of ballots.

    Each ballot is a list of {"question", "answer"} selections, one per
    contest. Every contest must have the same n_cast total and the same
    n_spoil total; otherwise a ValueError is raised.
    """

    LOG.debug(f'cfg: {cfg}')

    contests = cfg.contests
    for contest in contests:
        # assert isinstance(contest_config, ContestConfig)
        if contest.type != EgcContestType("office"):
            # TODO handle referendum contests
            raise ValueError(f"Unsupported contest type: {contest.type}")

    # contests = data["votes"]
    # contests = contest_cfg.votes
    cast    = _build_ballots(contests, "n_cast" ); LOG.debug(f'cast: {cast}')
    spoiled = _build_ballots(contests, "n_spoil"); LOG.debug(f'spoiled: {spoiled}')
    return cast, spoiled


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

    votes = cfg.config.votes
    LOG.debug(f'votes: {votes}')
    cast, spoiled = expand_votes(votes)
    LOG.debug(f'cast: {cast}')
    LOG.debug(f'spoiled: {spoiled}')

#     ballots_so_far = 0 # for splitting ballots amongst devices
# 
#     n_devices = cfg.config.nodes.devices.count
#     LOG.debug(f'n_devices: {n_devices}')
# 
#     # TODO handle more than one contest
#     contest = cfg.config.votes.contests[0]
#     LOG.debug(f'contest: {contest}')
# 
#     for (answer, expected_totals) in contest.answers:
#         LOG.debug(f'answer: {answer}')
#         LOG.debug(f'expected_totals: {expected_totals}')
# 
#         for spoil_number in range(expected_totals.n_spoil):
#             device_number = ballots_so_far % n_devices + 1
#             install_ballot_cfg(cfg, device_number, spoil_number, ballot, spoil=True)
#             ballots_so_far += 1
# 
#         for cast_number in range(expected_totals.n_cast):
#             device_number = ballots_so_far % n_devices + 1
#             install_ballot_cfg(cfg, device_number, cast_number, ballot, spoil=False)
#             ballots_so_far += 1
# 
#         LOG.debug(f'ballots_so_far: {ballots_so_far}')

    # raise NotImplementedError
