import click
from egc_app.cli.utils import RoleAwareGroup

@click.group(cls=RoleAwareGroup)
def ballot() -> None:
    "Create, submit, and cast/spoil ballots."


# @ballot.command(roles=['device'])
# def create():
    # raise NotImplementedError


# TODO i guess this also needs a schema to transfer -> server?
@ballot.command(roles=['device'])
@multi_load('ballot', BallotConfig, ['json']) # TODO move to core I guess?
@multi_save_arg("token", ["cam", "png", "txt", "json"])
def submit(ballot: BallotConfig, token: MultiIOArg):
    "Note that this only saves the file. You need to `egc records post` to post a batch."
    raise NotImplementedError


# TODO make a token type and put in same module as ballot config for now?
# TODO i guess this also needs a schema to transfer -> server?
# TODO and this one will need to/from qr str eventually; might as well be now
@ballot.command(roles=['device'])
@multi_load("token", Token, ["cam", "png", "txt", "json"]) # TODO core or cli app? elsewhere?
def cast(token: Token):
    raise NotImplementedError


@ballot.command(roles=['device'])
@multi_load("token", Token, ["cam", "png", "txt", "json"]) # TODO core or cli app? elsewhere?
def spoil(token: Token):
    raise NotImplementedError
