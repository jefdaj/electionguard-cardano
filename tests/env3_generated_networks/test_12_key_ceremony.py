from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *

# from .test_04_subscribe     import assert_election_events
# from .test_07_post_manifest import cfg_post_manifest_base
# from .test_08_post_batch    import assert_advance_phase

from .test_11_subs_post_ipfs import cfg_subs_post_ipfs


@st.composite
def cfg_key_ceremony(draw):
    cfg = draw( cfg_subs_post_ipfs() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('default' , '12_key_ceremony_default.sh'),
                ('admin'   , '12_key_ceremony_admin.sh'),
                ('guardian', '12_key_ceremony_guardian.sh'),
            ),
        ),
    ])
    return cfg


def assert_config_finalize(cfg, node_name: str):
    assert_script_logs_match(cfg, '.*', [
        'admin advanced phase to ElectionConfigPhase(phase=ConfigFinalizePhase())'
    ])


@given_cached_tests(cfg_strategy=cfg_key_ceremony(), max_examples=1)
def test_key_ceremony(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
    assert_config_finalize(cfg)
