from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *
from .test_07_post_manifest import cfg_post_manifest_base


@st.composite
def cfg_decrypt(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(name = 'install_ballot_cfgs', args = ()),
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin',    '17_admin_decrypt.sh'),
                ('device',   '17_device_decrypt.sh'),
                ('guardian', '17_guardian_decrypt.sh'),
                ('verifier', '17_verifier_decrypt.sh'),
                # ('pause_for_dev_work', True), # TODO remove
            ),
        ),
    ])
    return cfg


@given_cached_tests(cfg_strategy=cfg_decrypt(), max_examples=1)
def test_decrypt(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
