from hypothesis import strategies as st
from egc import EgcContest, EgcManifest
from .contest_dicts import example_contest_dict_lists


"""
Interactive usage:
    from pprint import pprint
    pprint(manifests().example())
"""


def manifest_from_contests(contests: list[dict]) -> EgcManifest:
    return EgcManifest(
        contests=[EgcContest.from_dict(c) for c in contests]
    )


# TODO also from synthetic_contest_dicts
def manifests(contests=example_contest_dict_lists()):
    return contests.map(manifest_from_contests)
