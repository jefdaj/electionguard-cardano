from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *
from .test_07_post_manifest import cfg_post_manifest_base


@st.composite
def cfg_start_election(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin', '15_admin_start.sh'),
                ('device', '15_device_start.sh'),
                ('guardian', '15_guardian_start.sh'),
                ('default', '15_sub_start.sh'),
            ),
        ),
    ])
    return cfg


@given_cached_tests(cfg_strategy=cfg_start_election(), max_examples=1)
def test_start_election(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
