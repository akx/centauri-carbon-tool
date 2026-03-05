from __future__ import annotations

import posixpath

import click
from rich.table import Table

from cc_tool.cli.common import Context, console
from cc_tool.models import TaskStatus

TASK_STATUS_STYLE = {
    TaskStatus.COMPLETED: "green",
    TaskStatus.ERROR: "red",
    TaskStatus.STOPPED: "yellow",
    TaskStatus.OTHER: "dim",
}


@click.command(name="history")
@click.pass_obj
def list_history(obj: Context) -> None:
    """List print history."""
    client = obj.client()
    task_ids = client.get_history_task_ids()
    if not task_ids:
        console.print("No history found.")
        return
    details = client.get_task_details(task_ids)
    details.sort(key=lambda t: t.begin_timestamp, reverse=True)
    table = Table(title="Print History")
    table.add_column("Started")
    table.add_column("Status")
    table.add_column("Layers", justify="right")
    table.add_column("Duration", justify="right")
    table.add_column("Name")
    for task in details:
        style = TASK_STATUS_STYLE.get(task.task_status, "")
        begin_str = (
            task.begin_time.strftime("%Y-%m-%d %H:%M") if task.begin_time else "?"
        )
        duration = str(task.duration) if task.duration is not None else ""
        name = posixpath.basename(task.task_name) or task.task_name
        table.add_row(
            begin_str,
            task.task_status.name.capitalize(),
            str(task.already_print_layer),
            duration,
            name,
            style=style,
        )
    console.print(table)
