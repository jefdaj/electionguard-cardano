from __future__ import annotations
import sys
import os
from dataclasses import dataclass, field, asdict
from typing import Mapping, Optional, Self
import hashlib, json
from pathlib import Path
from hypothesis import strategies as st
from copy import deepcopy
# from egc import deep_replace, EgcContestType
# from contextlib import contextmanager
# from hypothesis.strategies import composite, integers, text

# from tests.lib.example_data import EXAMPLE_CONTESTS
# from tests.lib.json_utils import fancy_dumps, fancy_raw





### ballot config ###

@dataclass(frozen=True, slots=True)
class VoteConfig:
    "Simple vote in human readable + serializable form."

    question: str
    answer: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        assert isinstance(data, dict)
        return cls(
            question = data['question'],
            answer = data['answer'],
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2) # TODO fancy it up?

    @classmethod
    def from_json(cls, data: str) -> Self:
        assert isinstance(data, str)
        return cls.from_dict(
            json.loads(data)
        )


@dataclass(frozen=True, slots=True)
class BallotConfig:
    "Simple ballot in human readable + serializable form."

    votes: tuple[VoteConfig, ...]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        assert isinstance(data, dict)
        assert isinstance(data['votes'], tuple) or isinstance(data['votes'], list)
        votes = []
        for v in data['votes']:
            votes.append(VoteConfig.from_dict(v))
        return cls(
            votes = tuple(votes)
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict()) # TODO fancy it up

    @classmethod
    def from_json(cls, data: str) -> Self:
        assert isinstance(data, str)
        return cls.from_dict(cls, json.loads(data)) # TODO fancy it up
