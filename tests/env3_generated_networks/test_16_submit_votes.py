from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *
from .test_07_post_manifest import cfg_post_manifest_base


@st.composite
def cfg_submit_votes(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(name = 'install_ballot_cfgs', args = ()),
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin',    '16_admin_submit.sh'),
                ('device',   '16_device_submit.sh'),
                ('guardian', '16_guardian_submit.sh'),
                ('verifier', '16_verifier_submit.sh'),
                # ('pause_for_dev_work', True), # TODO remove
            ),
        ),
    ])
    return cfg


@given_cached_tests(cfg_strategy=cfg_submit_votes(), max_examples=1)
def test_submit_votes(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
