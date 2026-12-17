import pytest
import json
import electionguard as eg
from egc import EgcManifest, EgcContest
from hypothesis import given, settings
from hypothesis import strategies as st
# from ..lib.example_data import EXAMPLE_CONTESTS
from .. import strategies
from ..lib.json_utils import assert_json_roundtrip

import logging
LOG = logging.getLogger(__name__)


# @given(contests = st.lists(
#     st.sampled_from(EXAMPLE_CONTESTS),
#     unique_by = lambda c: c['question'])
# )
# @settings(max_examples = 1_000)
# def test_roundtrip_manifest_to_json(contests: list[dict]):
#     LOG.debug(f'contests: {contests}')
#     # egc_manifest = EgcManifest(
#         # contests = [EgcContest.from_dict(c) for c in contests]
#     # )
#     # assert_json_roundtrip(egc_manifest)
#     raise NotImplementedError
# 

# TODO test creating EgcBallot from contests
# TODO test build_ballot (create EG ballot from EGC ballot)
