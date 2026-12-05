from dataclasses import dataclass
from typing import Any, Union
from ..records import *

# normally one of 4th tuple values in the PUBLIC_RECORDS map,
# but might also be prefixed with , all_, gather_, etc.
TargetName = str

# any extra arguments needed to identify a record (guardian_id etc)
# has to be frozen (hashable) to go in results below
# TargetArgs = tuple[tuple[str, Any]]

# trailing ... so it's a variable-length tuple of pairs, not exactly one pair
TargetArgs = tuple[tuple[str, Any], ...]


# was: Error = str
@dataclass(frozen=True)
class Error:
    """Final failed outcome for a target."""
    message: str

    def __str__(self):
        return self.message



@dataclass(frozen=True)
class Blocked:
    """Returned by verify() in place of a result when a target can't be checked yet."""
    keys: frozenset[RecordMetadataRelPath]


# TODO similar Failed class that returns error(s)?


class BlockedBy(Exception):
    """Raised by verify_deps after all its args have been evaluated."""
    def __init__(self, keys):
        self.keys = frozenset(keys)
        super().__init__(f"waiting on {len(self.keys)} keys")

# successfully verified public record
Verified = Any

# main state of the verify program
ResultsCache = dict[
    TargetName,
    dict[
        TargetArgs,
        Union[Error, Verified] # no Blocked here, only final outcomes
    ]
]

# summary of just the failed results
Errors = dict[
    TargetName,
    dict[TargetArgs, Error]
]

# TODO OK without target args?
# TODO rename?
Successes = dict[
    TargetName,
    dict # TODO variant of Dict[TargetArgs, Success] that can go into a JSON
]

# flat summary of whether each top-level node was verified
# (not including the ones that are mapped over lots of files)
VerifiedBools = dict[TargetName, bool]

# TODO rename
class DependencyError(Exception):
    "Make a target fail when one or more of its deps does"
