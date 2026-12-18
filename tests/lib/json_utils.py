import json
import cattrs
import dataclasses
from deepdiff import DeepDiff
from typing import Any
import logging


LOG = logging.getLogger(__name__)


def _raw_fancy_dumps(obj, indent=2, width=70, _level=0) -> str:
    "Like json.dumps, but refrains from indenting things that fit on one line."

    pad = " " * (indent * (_level + 1))
    close_pad = " " * (indent * _level)

    if isinstance(obj, dict):
        if not obj:
            return "{}"
        compact = json.dumps(obj, separators=(", ", ": "))
        if len(compact) + len(pad) <= width:
            return compact
        items = [f'{pad}{json.dumps(k)}: {_raw_fancy_dumps(v, indent, width, _level+1)}'
                 for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + "\n" + close_pad + "}"

    if isinstance(obj, list):
        if not obj:
            return "[]"
        # LOG.debug(f'list obj: {obj}')
        compact = json.dumps(obj, separators=(", ", ": ")) # TODO fails to fancy dump within this?
        # LOG.debug(f'compact: {compact}')
        # raise Exception
        if len(compact) + len(pad) <= width:
            return compact
        items = [f'{pad}{_raw_fancy_dumps(v, indent, width, _level+1)}' for v in obj]
        return "[\n" + ",\n".join(items) + "\n" + close_pad + "]"

    return json.dumps(obj)

def make_converter():
    c = cattrs.Converter(forbid_extra_keys=True)
    c.register_structure_hook(
        str | int,
        lambda v, _: v if isinstance(v, (str, int)) else int(v),
    )
    def has_to_dict(cls) -> bool:
        return isinstance(cls, type) and callable(getattr(cls, "to_dict", None))
    def has_from_dict(cls) -> bool:
        return isinstance(cls, type) and callable(getattr(cls, "from_dict", None))
    # factory receives the concrete type, returns the hook
    # TODO name the method for this something else! it's confusing that it takes an arg
    c.register_unstructure_hook_factory(
        has_to_dict,
        lambda cls: lambda obj: obj.to_dict(c.unstructure),
    )
    c.register_structure_hook_factory(
        has_from_dict,
        lambda cls: lambda data, _: cls.from_dict(data, c.structure),
    )
    return c

# TODO subclass instead?
JSON_CONVERTER = make_converter()

# TODO rename/refactor
def fancy_raw(obj):
    return JSON_CONVERTER.unstructure(obj)

def fancy_dumps(obj):
    "Encode a structured type as a str, falling back to regular json if needed."
    # TODO unify with the to/from raw pattern in electionguard?
    try:
        h = JSON_CONVERTER.get_unstructure_hook(type(obj))
        raw = fancy_raw(obj)
        # return json.dumps(raw)
        txt = _raw_fancy_dumps(raw)
        LOG.debug('dumped via fancy_raw')
        return txt
    except:
        try:
            txt = obj.to_json()
            LOG.debug(f'dumped via {type(obj).__name__}.to_json')
            return txt
        except:
            txt = json.dumps(obj)
            LOG.debug('dumped via json.dumps')
            return txt

def fancy_loads(obj_type, obj_json_str):
    "Decode a structured type from a str, falling back to regular json if needed."
    # TODO unify with the to/from raw pattern in electionguard?
    try:
        raw = json.loads(obj_json_str)
        obj = JSON_CONVERTER.structure(raw, obj_type)
        LOG.debug('loaded via structured converter')
        return obj
    except:
        try:
            obj = obj_type.from_json(obj_json_str)
            LOG.debug(f'loaded via {obj_type.__name__}.from_json')
            return obj
        except:
            raw = json.loads(obj_json_str)
            obj = obj_type.from_dict(raw)
            LOG.debug(f'loaded via json.loads + {obj_type.__name__}.from_dict')
            return obj


# TODO pick either the simpler standard pattern or this to use everywhere
def assert_json_roundtrip(obj: Any):
    tmp_str = fancy_dumps(obj)
    decode_cls = type(obj)
    LOG.debug(f'decode_cls: {decode_cls}')
    obj2 = fancy_loads(decode_cls, tmp_str)
    if obj != obj2:
        LOG.debug(f'obj: {obj}')
        LOG.debug(f'tmp_str: {tmp_str}')
        LOG.debug(f'obj: {obj2}')
        diff = DeepDiff(obj, obj2)
        LOG.debug(f'diff: {diff}')
    assert obj == obj2
