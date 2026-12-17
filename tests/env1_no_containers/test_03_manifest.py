import pytest
import json
import electionguard as eg
from egc import EgcManifest, EgcContest
from hypothesis import given, settings
from hypothesis import strategies as st
from .. import strategies
from ..lib.json_utils import assert_json_roundtrip
import logging


LOG = logging.getLogger(__name__)


@given(egc_manifest=strategies.manifests())
@settings(max_examples = 1_000)
def test_roundtrip_manifest_to_json(egc_manifest: EgcManifest):
    assert_json_roundtrip(egc_manifest)


@given(egc_manifest=strategies.manifests())
@settings(max_examples = 1_000)
def test_validate_manifest_json(egc_manifest: EgcManifest):
    eg_manifest = egc_manifest.to_eg()
    # eg_json_str = json.dumps( egc_manifest.to_eg_dict() )
    # eg_manifest = eg.serialize.from_raw(eg.Manifest, eg_json_str)
    assert isinstance(eg_manifest, eg.Manifest)
    assert eg_manifest.is_valid()
