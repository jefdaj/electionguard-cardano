from __future__ import annotations
from typing import Iterable
import click
import cloup
from cloup.constraints import mutually_exclusive, require_one
import os
import asyncio
from egc_app.client import Client
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import functools
import json as _json # json conflicts with payload_io
import logging

LOG = logging.getLogger(__name__)


### config parsing ###


def get_cli_config(cfg_path):
    if cfg_path:
        with open(cfg_path, "r", encoding="utf-8") as f:
            return _json.load(f)
    else:
        return {}

def get_node_config():
    try:
        return asyncio.run(Client(ctx.obj['port']).config())
    except:
        return {}

def get_env_config(prefix="EGC_"):
    "Parse simple env vars into a default map."
    out = {}
    for key, value in os.environ.items():
        if not key.startswith(prefix):
            continue
        parts = key[len(prefix):].lower().split("_")
        if len(parts) < 3:
            continue
        group, command = parts[0], parts[1]
        option = "_".join(parts[2:])
        out.setdefault(group, {}).setdefault(command, {})[option] = value
    return out

def deep_merge(base: dict, override: dict) -> dict:
    "Merge options from env vars with options from config file."
    result = dict(base)
    for key, value in override.items():
        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(value, dict)
        ):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result

def deep_merge_all(*dicts: dict) -> dict:
    "Merge dicts left-to-right; later dicts override earlier ones."
    return functools.reduce(deep_merge, dicts, {})

def _peek_arg(args: list[str], flag: str) -> str | None:
    """Read --flag VALUE or --flag=VALUE from raw args without consuming them."""
    for i, arg in enumerate(args):
        if arg == flag and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith(f"{flag}="):
            return arg.split("=", 1)[1]
    return None


def _build_default_map(config_path: str | None, cli_role: str) -> dict:
    from_cfg  = get_cli_config(config_path)
    LOG.debug(f'from_cfg: {from_cfg}')
    from_env  = get_env_config()
    LOG.debug(f'from_env: {from_env}')
    from_node = get_node_config()
    LOG.debug(f'from_node: {from_node}')
    from_cli = {} if cli_role == 'any' else {"node":{"role": cli_role}}
    LOG.debug(f'from_cli: {from_cli}')
    dm = deep_merge_all(
        from_node,
        from_cfg,
        from_env,
        from_cli,
    )
    LOG.debug(f'final default map: {dm}')
    return dm


### role-aware group ###

# TODO remove 'any'?
# TODO enum type
# TODO funder?
# TODO move to core?
CLI_ROLES = ('any', 'admin', 'guardian', 'device', 'verifier', 'observer')

class RoleAwareGroup(cloup.Group):

    def make_context(
        self,
        info_name: str,
        args: list[str],
        parent: click.Context | None = None,
        **kwargs,
    ) -> click.Context:
        # Build default_map early at root so --help and eager options
        # see the correct role before the callback ever runs.
        if parent is None:
            config_path = _peek_arg(args, "--config")
            cli_role = _peek_arg(args, "--cli-role") or os.environ.get("CLI_ROLE", "any")
            kwargs.setdefault("default_map", _build_default_map(config_path, cli_role))
        return super().make_context(info_name, args, parent=parent, **kwargs)

    def _cli_role(self, ctx: click.Context) -> str:
        default_map = ctx.find_root().default_map or {}
        return default_map.get("node", {}).get("role", "any") # TODO cli_role?

    def _allowed(self, ctx: click.Context, cmd: click.Command) -> bool:
        cli_role = self._cli_role(ctx)
        if cli_role == "any":
            return True
        roles = getattr(cmd, "roles", frozenset())
        return not roles or cli_role in roles

    def _has_visible_descendant(self, ctx: click.Context, group: click.Group) -> bool:
        for name, cmd in group.commands.items():
            if isinstance(cmd, click.Group):
                if self._has_visible_descendant(ctx, cmd):
                    return True
            elif self._allowed(ctx, cmd):
                return True
        return False

    def list_commands(self, ctx: click.Context) -> list[str]:
        visible = []

        for name, cmd in list(self.commands.items()):
            if isinstance(cmd, click.Group):
                if self._has_visible_descendant(ctx, cmd):
                    visible.append(name)
            elif self._allowed(ctx, cmd):
                visible.append(name)

        return visible

    def get_command(self, ctx: click.Context, name: str):
        return self.commands.get(name)

    def resolve_command(self, ctx: click.Context, args: list[str]):
        cmd_name, cmd, remaining = super().resolve_command(ctx, args)
        if cmd is not None and not isinstance(cmd, click.Group) and not self._allowed(ctx, cmd):
            raise click.ClickException('Command not available from current role')
        return cmd_name, cmd, remaining

    def command(self, *args, roles=None, **kwargs):
        def decorator(f):
            cmd = cloup.command(*args, **kwargs)(f)
            cmd.roles = frozenset(roles or ())
            self.add_command(cmd)
            return cmd
        return decorator

    def group(self, *args, **kwargs):
        kwargs.setdefault("cls", type(self))

        def decorator(f):
            grp = cloup.group(*args, **kwargs)(f)
            self.add_command(grp)
            return grp
        return decorator

    def format_commands(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        rows = []
        for name in self.list_commands(ctx):  # list_commands already filters by role
            cmd = self.get_command(ctx, name)
            if cmd is None:
                continue
            rows.append((name, cmd.get_short_help_str()))

        if not rows:
            role = self._cli_role(ctx)
            formatter.write(f"\nNo {role} commands here.\n")
            return

        role = self._cli_role(ctx)
        label = f"{role.replace("any", "all").capitalize()} commands"
        with formatter.section(label):
            formatter.write_dl(rows)


def _parse_roles_and_args(first, rest, kwargs):
    if first is None:
        return frozenset(), rest
    if isinstance(first, (list, tuple, set, frozenset)):
        return frozenset(first), rest
    if "roles" in kwargs:
        return frozenset(kwargs.pop("roles") or ()), (first, *rest)
    return frozenset(), (first, *rest)


def role_command(first=None, /, *cmd_args, **cmd_kwargs):
    "Use this in place of click.command"

    roles, cmd_args = _parse_roles_and_args(first, cmd_args, cmd_kwargs)

    def deco(f):
        cmd = click.command(*cmd_args, **cmd_kwargs)(f)
        cmd.roles = roles
        return cmd

    return deco


def role_group(first=None, /, *grp_args, **grp_kwargs):
    "Use this in place of click.group"

    roles, grp_args = _parse_roles_and_args(first, grp_args, grp_kwargs)

    def deco(f):
        grp = click.group(*grp_args, cls=RoleAwareGroup, **grp_kwargs)(f)
        grp.roles = roles
        return grp

    return deco
