from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *

from .test_11_subs_post_ipfs import cfg_subs_post_ipfs


@st.composite
def cfg_summaries(draw):
    cfg = draw( cfg_subs_post_ipfs() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('default', '12_sub_summary.sh'),
                ('admin'  , '12_admin_summary.sh'),
            ),
        ),
    ])
    return cfg



def assert_summary_posted(cfg, node_name: str):
    assert_script_logs_match(cfg, '.*', [
        f"{node_name} posted Summary\\(verifier_id=b'{node_name}'\\)"
    ])


def assert_all_summaries_posted(cfg):
    for n in cfg.node_names():
        assert_summary_posted(cfg, n)


@given_cached_tests(cfg_strategy=cfg_summaries(), max_examples=1)
def test_summaries(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
    assert_all_summaries_posted(cfg)
