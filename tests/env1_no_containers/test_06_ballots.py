import pytest
import json
import electionguard as eg
from egc import EgcManifest, EgcVote, EgcBallot
from hypothesis import given, settings
from hypothesis import strategies as st
from .. import strategies
from ..lib.json_utils import assert_json_roundtrip
import logging


LOG = logging.getLogger(__name__)


@given(vote=strategies.votes())
@settings(max_examples = 1_000)
def test_construct_vote(vote: EgcVote):
    assert isinstance(vote, EgcVote)


@given(ballot=strategies.ballots())
@settings(max_examples = 1_000)
def test_construct_ballot(ballot: EgcBallot):
    assert isinstance(ballot, EgcBallot)


@given(ballot=strategies.ballots())
@settings(max_examples = 1_000)
def test_roundtrip_ballot_to_json(ballot: EgcBallot):
    assert_json_roundtrip(ballot)


@given(pair=strategies.manifest_ballot_pairs())
@settings(max_examples = 1_000)
def test_ballot_to_eg(pair: tuple[EgcManifest, EgcBallot]):
    (manifest, ballot) = pair
    assert isinstance(manifest, EgcManifest)
    assert isinstance(ballot, EgcBallot)
    eg_manifest = manifest.to_eg()
    eg_ballot = ballot.to_eg(manifest=eg_manifest)
    assert isinstance(eg_ballot, eg.PlaintextBallot)
