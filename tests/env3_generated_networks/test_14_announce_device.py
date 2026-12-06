from hypothesis import given, settings, seed, Phase
from hypothesis import strategies as st
from egc import *
from ..lib import *
from .lib  import *

from .test_04_subscribe     import assert_election_events
from .test_07_post_manifest import cfg_post_manifest_base
from .test_08_post_batch    import assert_advance_phase


@st.composite
def cfg_announce_device(draw):
    cfg = draw( cfg_post_manifest_base() )
    cfg = append_config_fn_name(cfg)
    cfg = append_setup_fns(cfg, [
        FnCallConfig(
            name = 'render_egc_scripts',
            args = (
                ('admin', '14_admin_announce.sh'),
                ('device', '14_device_announce.sh'),
                ('guardian', '14_guardian_announce.sh'),
                ('default', '14_sub_announce.sh'),
            ),
        ),
    ])
    return cfg


# def assert_peer_id_posted(cfg, node_name: str):
#     assert_script_logs_match(cfg, '.*', [
#         f'{node_name} posted ipfs peer_id',
#         f'"{node_name}": ."peer_id": "12D3Koo',
#     ])


# def assert_all_peer_ids_posted(cfg):
#     for n in cfg.node_names():
#         assert_peer_id_posted(cfg, n)


@given_cached_tests(cfg_strategy=cfg_announce_device(), max_examples=1)
def test_announce_device(cfg: ResolvedTestConfig):
    assert_test_completed(cfg)
    # assert_all_peer_ids_posted(cfg)
    # assert_script_logs_match(cfg, 'admin', ['^all peer_ids on chain$'])
