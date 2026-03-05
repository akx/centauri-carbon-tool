from __future__ import annotations

import fnmatch
import pathlib
import posixpath
import shutil
import subprocess

import click
import httpx
from rich.progress import DownloadColumn, Progress, TransferSpeedColumn
from rich.table import Table

from cc_tool.cli.common import Context, console, fmt_size
from cc_tool.models import FileEntry

FILE_SORT_KEYS = {
    "name": lambda e: posixpath.basename(e.name).lower(),
    "size": lambda e: e.file_size,
    "date": lambda e: e.create_timestamp,
    "layers": lambda e: e.total_layers,
}


def _file_exists(dest_dir: pathlib.Path, filename: str, compress: bool) -> bool:
    if (dest_dir / filename).exists():
        return True
    if compress and (dest_dir / f"{filename}.zst").exists():
        return True
    return False


def _download_file(
    host: str,
    entry: FileEntry,
    dest_dir: pathlib.Path,
    progress: Progress,
    completed_tasks: list[int],
) -> pathlib.Path:
    filename = posixpath.basename(entry.name)
    dest = dest_dir / filename
    partial = dest.with_suffix(f"{dest.suffix}.partial")
    url = f"http://{host}{entry.name}"
    task = progress.add_task(filename, total=entry.file_size or None)
    try:
        with httpx.stream("GET", url, timeout=300) as resp:
            resp.raise_for_status()
            with partial.open("wb") as f:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    f.write(chunk)
                    progress.update(task, advance=len(chunk))
        partial.rename(dest)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    progress.update(task, description=f"[green]{filename}[/green]")
    completed_tasks.append(task)
    while len(completed_tasks) > _MAX_VISIBLE_TASKS:
        progress.remove_task(completed_tasks.pop(0))
    return dest


def _compress_file(path: pathlib.Path) -> pathlib.Path:
    subprocess.run(
        ["zstdmt", "--rm", "-q", str(path)],
        check=True,
    )
    return path.with_suffix(f"{path.suffix}.zst")


@click.command(name="files")
@click.argument("path", default="/local/")
@click.option(
    "--sort",
    "sort_key",
    type=click.Choice(list(FILE_SORT_KEYS)),
    default="date",
    help="Sort files by this field.",
)
@click.option("--desc/--asc", "descending", default=False, help="Sort descending.")
@click.pass_obj
def list_files(obj: Context, path: str, sort_key: str, descending: bool) -> None:
    """List files on the printer."""
    entries = obj.client().get_file_list(path)
    if not entries:
        console.print("No files found.")
        return
    entries.sort(key=FILE_SORT_KEYS[sort_key], reverse=descending)
    table = Table(title=f"Files in {path}")
    table.add_column("Type", style="dim")
    table.add_column("Name")
    table.add_column("Size", justify="right")
    table.add_column("Layers", justify="right")
    table.add_column("Created")
    for entry in entries:
        kind = "DIR" if entry.is_folder else "FILE"
        name = posixpath.basename(entry.name) or entry.name
        size = fmt_size(entry.file_size) if entry.file_size else ""
        layers = str(entry.total_layers) if entry.total_layers else ""
        created = (
            entry.create_time.strftime("%Y-%m-%d %H:%M") if entry.create_time else ""
        )
        table.add_row(kind, name, size, layers, created)
    console.print(table)


@click.command(name="download")
@click.argument("dest", type=click.Path(path_type=pathlib.Path))
@click.option(
    "--path",
    "remote_path",
    default="/local/",
    help="Remote directory to list.",
)
@click.option(
    "--glob",
    "pattern",
    default=None,
    help="Only download files matching this glob pattern.",
)
@click.option("--compress", is_flag=True, help="Compress downloaded files with zstdmt.")
@click.pass_obj
def download_files(
    obj: Context,
    dest: pathlib.Path,
    remote_path: str,
    pattern: str | None,
    compress: bool,
) -> None:
    """Download files from the printer to a local directory."""
    if compress and not shutil.which("zstdmt"):
        console.print("[red]zstdmt not found on PATH.[/red]")
        raise SystemExit(1)
    entries = obj.client().get_file_list(remote_path)
    files = [e for e in entries if not e.is_folder]
    if pattern:
        files = [
            e for e in files if fnmatch.fnmatch(posixpath.basename(e.name), pattern)
        ]
    if not files:
        console.print("No matching files found.")
        return
    dest.mkdir(parents=True, exist_ok=True)
    skipped = 0
    to_download = []
    for entry in files:
        filename = posixpath.basename(entry.name)
        if _file_exists(dest, filename, compress):
            skipped += 1
        else:
            to_download.append(entry)
    if skipped:
        console.print(f"Skipping {skipped} already downloaded file(s).")
    if not to_download:
        console.print("Nothing to download.")
        return
    console.print(f"Downloading {len(to_download)} file(s) to {dest}")
    completed_tasks: list[int] = []
    with Progress(
        *Progress.get_default_columns(),
        DownloadColumn(),
        TransferSpeedColumn(),
        console=console,
    ) as progress:
        for entry in to_download:
            downloaded = _download_file(
                obj.host,
                entry,
                dest,
                progress,
                completed_tasks,
            )
            if compress:
                _compress_file(downloaded)
    console.print(f"[green]Done. {len(to_download)} file(s) downloaded.[/green]")


@click.command(name="delete")
@click.argument("paths", nargs=-1, required=True)
@click.option("--folder", "-d", multiple=True, help="Folder paths to delete.")
@click.confirmation_option(
    prompt="Are you sure you want to delete the specified files?",
)
@click.pass_obj
def delete_files(obj: Context, paths: tuple[str, ...], folder: tuple[str, ...]) -> None:
    """Delete files (and optionally folders) from the printer."""
    obj.client().delete_files(list(paths), list(folder) or None)
    console.print("[green]Deleted successfully.[/green]")


_MAX_VISIBLE_TASKS = 10
