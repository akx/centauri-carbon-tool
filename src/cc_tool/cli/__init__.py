from __future__ import annotations

import click

from cc_tool.cli import file_commands, task_commands
from cc_tool.cli.common import Context


@click.group()
@click.option(
    "--host",
    default="192.168.1.121",
    envvar="CC_HOST",
    help="Printer IP address.",
)
@click.option(
    "--mainboard-id",
    default="",
    envvar="CC_MAINBOARD_ID",
    help="Mainboard ID (can be empty).",
)
@click.pass_context
def main(ctx: click.Context, host: str, mainboard_id: str) -> None:
    ctx.obj = Context(host=host, mainboard_id=mainboard_id)


main.add_command(file_commands.delete_files)
main.add_command(file_commands.download_files)
main.add_command(file_commands.list_files)
main.add_command(task_commands.list_history)

try:
    from cc_tool.cli import thumbnail_commands

    main.add_command(thumbnail_commands.extract_thumbnails_cmd)
except ImportError:
    pass

try:
    from cc_tool.cli import tui

    main.add_command(tui.manage_files)
except ImportError:
    pass
