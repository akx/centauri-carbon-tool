from __future__ import annotations

import posixpath

import click
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, Label

from cc_tool.cli.common import Context, console, fmt_size


class FileManagerApp(App[list[str] | None]):
    TITLE = "cc-tool file manager"
    BINDINGS = [
        Binding("space", "toggle_select", "Toggle select"),
        Binding("a", "select_all", "Select all"),
        Binding("n", "select_none", "Select none"),
        Binding("d", "confirm_delete", "Delete selected"),
        Binding("q", "quit_app", "Quit"),
    ]

    CSS = """
    #status {
        dock: bottom;
        height: 1;
        padding: 0 1;
        background: $accent;
        color: $text;
    }
    DataTable {
        height: 1fr;
    }
    """

    def __init__(self, entries: list, path: str) -> None:
        super().__init__()
        self._entries = entries
        self._path = path
        self._selected: set[str] = set()
        self._check_col_key = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(cursor_type="row")
        yield Label("0 selected", id="status")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        col_keys = table.add_columns(" ", "Name", "Size", "Layers", "Created")
        self._check_col_key = col_keys[0]
        for entry in self._entries:
            name = posixpath.basename(entry.name) or entry.name
            size = fmt_size(entry.file_size) if entry.file_size else ""
            layers = str(entry.total_layers) if entry.total_layers else ""
            created = (
                entry.create_time.strftime("%Y-%m-%d %H:%M")
                if entry.create_time
                else ""
            )
            table.add_row(" ", name, size, layers, created, key=entry.name)

    def _update_status(self) -> None:
        n = len(self._selected)
        label = self.query_one("#status", Label)
        label.update(
            f"{n} selected — press [bold]d[/bold] to delete, [bold]q[/bold] to quit",
        )

    def _toggle_entry(self, row_key: str) -> None:
        table = self.query_one(DataTable)
        if row_key in self._selected:
            self._selected.discard(row_key)
            table.update_cell(row_key, self._check_col_key, " ")
        else:
            self._selected.add(row_key)
            table.update_cell(row_key, self._check_col_key, "X")
        self._update_status()

    def action_toggle_select(self) -> None:
        table = self.query_one(DataTable)
        row_key = table.cursor_row
        if row_key < len(self._entries):
            key = self._entries[row_key].name
            self._toggle_entry(key)

    def action_select_all(self) -> None:
        table = self.query_one(DataTable)
        for entry in self._entries:
            if entry.name not in self._selected:
                self._selected.add(entry.name)
                table.update_cell(entry.name, self._check_col_key, "X")
        self._update_status()

    def action_select_none(self) -> None:
        table = self.query_one(DataTable)
        for name in list(self._selected):
            self._selected.discard(name)
            table.update_cell(name, self._check_col_key, " ")
        self._update_status()

    def action_confirm_delete(self) -> None:
        if self._selected:
            self.exit(sorted(self._selected))

    def action_quit_app(self) -> None:
        self.exit(None)


@click.command(name="manage")
@click.argument("path", default="/local/")
@click.pass_obj
def manage_files(obj: Context, path: str) -> None:
    """Interactive TUI for selecting and deleting files."""
    client = obj.client()
    entries = client.get_file_list(path)
    files = [e for e in entries if not e.is_folder]
    if not files:
        console.print("No files found.")
        return
    files.sort(key=lambda e: e.create_timestamp, reverse=True)

    app = FileManagerApp(files, path)
    to_delete = app.run()

    if not to_delete:
        console.print("Nothing deleted.")
        return

    names = [posixpath.basename(p) for p in to_delete]
    console.print(f"Deleting {len(to_delete)} file(s): {', '.join(names)}")
    if not click.confirm("Proceed?"):
        console.print("Aborted.")
        return

    client.delete_files(to_delete)
    console.print(f"[green]Deleted {len(to_delete)} file(s).[/green]")
