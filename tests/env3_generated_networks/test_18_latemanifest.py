from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *
from .test_07_post_manifest import cfg_post_manifest_base


@st.composite
def cfg_latemanifest(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(name = 'install_ballot_cfgs', args = ()),
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin',    '18_admin_latemanifest.sh'),
                ('device',   '18_device_latemanifest.sh'),
                ('guardian', '18_guardian_latemanifest.sh'),
                ('verifier', '18_verifier_latemanifest.sh'),
                ('pause_for_dev_work', True), # TODO remove
            ),
        ),
    ])
    return cfg


@given_cached_tests(cfg_strategy=cfg_latemanifest(), max_examples=1)
def test_latemanifest(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
