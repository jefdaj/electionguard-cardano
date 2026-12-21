from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *
from .test_07_post_manifest import cfg_post_manifest_base


@st.composite
def cfg_voting(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(name = 'install_ballot_cfgs', args = ()),
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin',    '16_admin_voting.sh'),
                ('device',   '16_device_voting.sh'),
                ('guardian', '16_guardian_voting.sh'),
                ('verifier', '16_verifier_voting.sh'),
            ),
        ),
    ])
    return cfg


@given_cached_tests(cfg_strategy=cfg_voting(), max_examples=1)
def test_voting(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
