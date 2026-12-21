from __future__ import annotations
import sys
import os
from dataclasses import dataclass, field, asdict
from typing import Mapping, Optional, Self
import hashlib, json
from pathlib import Path
from hypothesis import strategies as st
from copy import deepcopy
from egc import deep_replace, EgcContestType
# from contextlib import contextmanager
# from hypothesis.strategies import composite, integers, text
from hypothesis import assume

from tests import strategies
# from tests.lib.example_data import EXAMPLE_CONTESTS
from tests.lib.json_utils import fancy_dumps, fancy_raw

import logging


LOG = logging.getLogger(__name__)


### hashed test config ###

@dataclass(frozen=True, slots=True)
class VotesConfig:
    """Votes for a particular contest.
    Note that the entire `votes` field in the config is populated by
    ContestsConfig; this is only votes for one contest."""

    n_cast: int
    n_spoil: int

# @st.composite
# def votes_config(draw) -> VotesConfig:
#     return VotesConfig(
#         n_cast  = draw(st.integers(0, 3)), # TODO actual bounds?
#         n_spoil = draw(st.integers(0, 3)), # TODO actual bounds?
#     )


@dataclass(frozen=True, slots=True)
class ContestConfig:
    "A single scripted contest with question and vote counts per answer."

    # TODO type, starting with office and referendum
    type: EgcContestType
    question: str        # office/question
    answers: tuple[
        tuple[
            str,         # candidate/answer
            VotesConfig, # vote counts for candidate/answer
        ],
        ...
    ]

    @classmethod
    def from_dict(cls, data: dict, structure) -> Self:
        assert isinstance(data, dict)
        assert isinstance(data['answers'], dict)
        answers = []
        for k,v in data['answers'].items():
            answers.append((k, structure(v, VotesConfig)))
        return cls(
            type = EgcContestType(data['type']),
            question = data['question'],
            answers = tuple(answers)
        )

    def to_dict(self, unstructure) -> dict:
        return {"type": self.type.value,
                "question": self.question,
                "answers": {k: unstructure(v) for k, v in self.answers}}


# @st.composite
# def contest_config(draw, example) -> ContestConfig:
#     "A single contest with scripted vote counts for each candidate/answer."
#     n_answers = draw(st.integers(2, len(example['answers']))) # TODO allow one candidate?
#     example2 = deepcopy(example)
#     example2['answers'] = example2['answers'][:n_answers]
#     return ContestConfig(
#         type = EgcContestType(example['type']),
#         question = example['question'],
#         answers = tuple(
#             tuple([k, draw(votes_config())])
#             for k in example2['answers']
#         )
#     )
#     # TODO assume at least one vote here?


@dataclass(frozen=True, slots=True)
class ContestsConfig:
    "A list of contests and the scripted vote counts for each one."

    contests: tuple[ContestConfig, ...]

    # def to_dict(self) -> dict:
    #     return {"question": self.question,
    #             "answers": {k: asdict(v) for k, v in self.answers}}

# @st.composite
# def contests_config(draw) -> ContestsConfig:
#     "A list of unique contests with scripted vote counts for each one."
#     contests = draw(strategies.example_contest_dicts())
#     return ContestsConfig(contests=tuple(contests))


def _split_total(draw, total: int, n_parts: int) -> list[int]:
    """Split `total` into `n_parts` non-negative ints that sum to `total`."""
    cuts = sorted(
        draw(
            st.lists(
                st.integers(min_value=0, max_value=total),
                min_size=n_parts - 1,
                max_size=n_parts - 1,
            )
        )
    )
    bounds = [0, *cuts, total]
    return [hi - lo for lo, hi in zip(bounds, bounds[1:])]


@st.composite
def contests_config(
    draw,
    min_contests: int = 1,
    max_contests: int | None = 3,
    max_ballots: int = 10, # TODO raise for larger tests
):
    n_cast_total = draw(st.integers(min_value=0, max_value=max_ballots))
    n_spoil_total = draw(st.integers(min_value=0, max_value=max_ballots))
    assume(n_cast_total + n_spoil_total) > 0 # TODO remove?
    LOG.debug(f'n_cast_total: {n_cast_total}')
    LOG.debug(f'n_spoil_total: {n_spoil_total}')

    contests = draw(
        strategies.example_contest_dict_lists(min_size=min_contests, max_size=max_contests)
    )
    LOG.debug(f'contests: {contests}')

    votes = []
    for contest in contests:
        answers = contest["answers"]
        cast_counts = _split_total(draw, n_cast_total, len(answers))
        spoil_counts = _split_total(draw, n_spoil_total, len(answers))
        LOG.debug(f'cast_counts: {cast_counts}')
        LOG.debug(f'spoil_counts: {spoil_counts}')
        v = ContestConfig(
            type = EgcContestType(contest['type']),
            question = contest["question"],
            answers = tuple(
                (answer, VotesConfig(n_cast=c, n_spoil=s))
                for answer, c, s in zip(answers, cast_counts, spoil_counts)
            ),
        )
        LOG.debug(f'v: {v}')
        votes.append(v)

    # return {"votes": votes}
    cs = ContestsConfig(
        contests=tuple(c for c in votes),
    )
    LOG.debug(f'cs: {cs}')
    return cs


# @dataclass(frozen=True, slots=True)
# class AdminConfig:
#     template: str = field(default='admin.sh')

# @st.composite
# def admin_config(draw, template: Optional[str] = None):
#     # TODO remove?
#     _ = draw(st.integers(1,1)) # stop hypothesis complaining about draw
#     kwargs = {}
#     if template is not None:
#         kwargs['template'] = template
#     return AdminConfig(**kwargs)


@dataclass(frozen=True, slots=True)
class GuardiansConfig:
    number_of_guardians: int = 3
    quorum: int = 2
    # template: str = field(default='guardian.sh')

    def __post_init__(self):
        assert 0 < self.quorum <= self.number_of_guardians

@st.composite
def guardians_config(draw):
    number_of_guardians = draw(st.integers(2,3)) # TODO actual upper bound? (currently low for faster tests)
    kwargs = {
        'number_of_guardians':  number_of_guardians,
        'quorum': draw(st.integers(1, number_of_guardians)),
    }
    # if template is not None:
    #     kwargs['template'] = template
    return GuardiansConfig(**kwargs)


@dataclass(frozen=True, slots=True)
class ArionConfig:
    "The parts of the Arion config that should affect the hash."
    egc_image: str
    # TODO add private_dir below
    # TODO add egc_scripts below

@st.composite
def arion_config(draw):
    _ = draw(st.integers(1,1)) # silence hypothesis warning
    cfg = ArionConfig(
        egc_image = os.environ.get("EGC_DOCKER_IMAGE") # TODO fallback?
    )
    return cfg


@dataclass(frozen=True, slots=True)
class DevicesConfig:
    count: int
    # template: str = field(default='device.sh')

@st.composite
def devices_config(draw):
    kwargs = {
        'count': draw(st.integers(1, 3)), # TODO actual upper bound?
    }
    # if template is not None:
    #     kwargs['template'] = template
    return DevicesConfig(**kwargs)


@dataclass(frozen=True, slots=True)
class VerifiersConfig:
    count: int
    # template: str = field(default='verifier.sh')

@st.composite
def verifiers_config(draw):
    kwargs = {
        'count': draw(st.integers(1, 3)), # TODO actual upper bound?
    }
    # if template is not None:
    # kwargs['template'] = template
    return VerifiersConfig(**kwargs)

# Used to be called "election", which was confusing
@dataclass(frozen=True, slots=True)
class NodesConfig:
    # admin:     AdminConfig
    guardians: GuardiansConfig
    devices:   DevicesConfig
    verifiers: VerifiersConfig

@st.composite
def nodes_config(draw):
    return NodesConfig(
        # admin     = draw( admin_config()     ),
        guardians = draw( guardians_config() ),
        devices   = draw( devices_config()   ),
        verifiers = draw( verifiers_config() ),
    )


@dataclass(frozen=True, slots=True)
class FnCallConfig:
    "A fn call with a name and (kw)args dict."

    name: str
    args: tuple[
        tuple[str, str|int],
        ...
    ]

    @classmethod
    def from_dict(cls, data: dict, structure) -> Self:
        assert isinstance(data, dict)
        assert isinstance(data['args'], dict)
        args = []
        for k,v in data['args'].items():
            args.append((k, structure(v, str|int)))
        return cls(
            name = data['name'],
            args = tuple(args)
        )

    def to_dict(self, unstructure) -> dict:
        # print(f'call cfg to_dict: {self}')
        args = {}
        for a in self.args:
            k, v = a
            args[k] = unstructure(v)
        return {"name": self.name, 'args': args}

    def __post_init__(self):
        assert isinstance(self.args, tuple)
        for pair in self.args:
            assert isinstance(pair, tuple)
            assert len(pair) == 2


@dataclass(frozen=True, slots=True)
class ConfigFnsConfig:
    "This one only has names because the fns are strategies."
    names: tuple[str, ...]

    # TODO is this right even though not a dict?
    # def to_dict(self):
    #     return list(self.names)

    def __post_init__(self):
        assert isinstance(self.names, tuple)


@dataclass(frozen=True, slots=True)
class SetupFnsConfig:
    fns: tuple[FnCallConfig, ...]
    def __post_init__(self):
        assert isinstance(self.fns, tuple)

@st.composite
def setup_fns_config(draw):
    _ = draw(st.integers(1,1)) # silence hypothesis warning
    return SetupFnsConfig(fns=(
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('default', 'base.sh'),
                ('pause_for_dev_work', False),
            ),
        ),
    ))


@dataclass(frozen=True, slots=True)
class AttackFnsConfig:
    fns: tuple[FnCallConfig, ...]
    def __post_init__(self):
        assert isinstance(self.fns, tuple)

@st.composite
def attack_fns_config(draw):
    _ = draw(st.integers(1,1)) # silence hypothesis warning
    return AttackFnsConfig(fns=())


@dataclass(frozen=True, slots=True)
class PytestConfig:
    config_fns: ConfigFnsConfig
    setup_fns:  SetupFnsConfig
    attack_fns: AttackFnsConfig


@dataclass(frozen=True, slots=True)
class HashedTestConfig:
    pytest: PytestConfig
    arion:  ArionConfig
    nodes:  NodesConfig
    votes:  ContestsConfig

    def canonical(self) -> str:
        # sort_keys canonicalizes DICT KEYS only; list/tuple order is untouched
        return json.dumps(asdict(self), sort_keys=True,
                           separators=(",", ":"), default=str)

    def cache_key(self) -> str:
        # TODO any reason sha256 is better than md5 here?
        # return hashlib.md5(self.canonical().encode()).hexdigest()[:5]
        return hashlib.sha256(self.canonical().encode()).hexdigest()[:5]

# This follows a different naming convention because it's the first that will
# be used by name in the config files.
@st.composite
def cfg_test_base(draw) -> HashedTestConfig:
    fn_name = sys._getframe().f_code.co_name # TODO util fn for this
    pytest_config = PytestConfig(
        config_fns = ConfigFnsConfig(names=(fn_name,)),
        setup_fns = SetupFnsConfig(fns=(
            # TODO anything that should go here?
        )),
        attack_fns = AttackFnsConfig(fns=()),
    )
    return HashedTestConfig(
        pytest = pytest_config,
        arion  = draw( arion_config()    ),
        nodes  = draw( nodes_config()    ),
        votes  = draw( contests_config() ),
    )


### config editing functions ###

def append_config_fn_name(cfg: HashedTestConfig) -> HashedTestConfig:
    "Append the *caller*'s name to the list of config_fns."
    caller = sys._getframe().f_back.f_code.co_name
    return deep_replace(
        cfg,
        'pytest.config_fns.names',
        tuple(list(cfg.pytest.config_fns.names) + [caller])
    )

def append_setup_fns(cfg: HashedTestConfig, new_fns: list[FnCallConfig]) -> HashedTestConfig:
    all_fns = list(cfg.pytest.setup_fns.fns) + new_fns
    return deep_replace(
        cfg,
        'pytest.setup_fns',
        SetupFnsConfig(fns=tuple(all_fns))
    )

# TODO remove?
# def replace_setup_fns(cfg: HashedTestConfig, fns: list[FnCallConfig]) -> HashedTestConfig:
#     return deep_replace(
#         cfg,
#         'pytest.setup_fns',
#         SetupFnsConfig(fns=tuple(fns))
#     )



### resolved test config ###

@dataclass(frozen=True, slots=True)
class ResolvedTestConfig:
    """Final test config including the non-hashed parts. Since this doesn't
    need to be round-tripped, some things are just in the JSON output."""

    config: HashedTestConfig
    cache_key: str
    tmp_root: Path
    run: int = field(default=1)

    def tmpdir_path(self) -> Path:
        root = Path(self.tmp_root) / f'test{self.cache_key}'
        if self.run > 1:
            root = root.with_name(root.name + f'_run{self.run}')
        return root

    def cfg_path(self) -> Path:
        return self.tmpdir_path() / 'test.json'

    def lock_path(self) -> Path:
        return self.tmpdir_path() / 'test.lock'

    def log_path(self) -> Path:
        return self.tmpdir_path() / 'test.log'

    def arion_project_name(self):
        return f'egc-test{self.cache_key}'

    def private_path(self, node_name: str) -> Path:
        # TODO prevent shooting self in foot by forgetting to append 'egc'?
        assert node_name in self.node_names()
        return self.tmpdir_path() / 'data' / 'private' / node_name

    def node_log_path(self, node_name: str) -> Path:
        return self.private_path(node_name) / 'egc' / 'server.log'

    def script_log_path(self, node_name: str) -> Path:
        return self.private_path(node_name) / 'egc' / 'script.log'

    # TODO cli log path?

    def qrcodes_path(self) -> Path:
        return self.tmpdir_path() / 'data' / 'qrcodes'

    def node_names(self):
        names  = ['admin']
        names += [f'guardian{n}' for n in range(1, self.config.nodes.guardians.number_of_guardians+1)]
        names += [  f'device{n}' for n in range(1, self.config.nodes.devices.count+1)]
        names += [f'verifier{n}' for n in range(1, self.config.nodes.verifiers.count+1)]
        return names

    def bind_dirs(self) -> list[Path]:
        "Dirs that should be created with user permissions before `arion up`."
        dirs = ['data/qrcodes']
        per_node_dirs = [ 'ipfs', 'egc']
        for name in self.node_names():
            dirs += [f'{self.private_path(name)}/{d}' for d in per_node_dirs]
        return sorted(list(dirs))

    @classmethod
    def from_config(cls, cfg: HashedTestConfig, tmp_root: Path, run: int) -> Self:
        key = cfg.cache_key()
        return cls(
            config    = cfg,
            cache_key = key,
            tmp_root  = str(tmp_root),
            run = run,
        )

    def to_json(self) -> str:
        cfg = fancy_raw(self.config)
        # print(f'fancy raw cfg: {json.dumps(cfg, indent=2)}')

        # add fields not part of cached config
        cfg['pytest']['cache_key'] = self.cache_key
        cfg['arion']['project_name'] = self.arion_project_name()
        cfg['arion']['tmpdir'] = self.tmpdir_path()

        # TODO calculate total n_ballots here?

        # fix extra nesting
        cfg['pytest']['config_fns'] = cfg['pytest']['config_fns']['names']
        cfg['pytest']['setup_fns' ] = cfg['pytest']['setup_fns' ]['fns']
        cfg['pytest']['attack_fns'] = cfg['pytest']['attack_fns']['fns']
        cfg['votes'] = cfg['votes']['contests']

        # print(f'cfg: {cfg}')
        return fancy_dumps(cfg)

# @contextmanager
def resolve_test_config(
        cfg: HashedTestConfig,
        tmp_root: Path,
        run: int
    ) -> ResolvedTestConfig:
    return ResolvedTestConfig.from_config(cfg, tmp_root, run)
