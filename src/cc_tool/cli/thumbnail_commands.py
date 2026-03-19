from __future__ import annotations

import base64
import io
import pathlib
import re
import subprocess

import click
from PIL import Image

from cc_tool.cli.common import console

THUMBNAIL_RE = re.compile(
    r"^; thumbnail begin (\d+)x(\d+) (\d+)\s*$",
)


def _open_gcode(path: pathlib.Path) -> io.TextIOWrapper | io.StringIO:
    if path.suffix == ".zst":
        proc = subprocess.run(
            ["zstd", "-dcq", str(path)],
            capture_output=True,
            check=True,
        )
        return io.StringIO(proc.stdout.decode("utf-8", errors="replace"))
    return path.open()


def extract_thumbnails(path: pathlib.Path) -> list[tuple[int, int, bytes]]:
    """Extract (width, height, png_bytes) tuples from a gcode file."""
    results: list[tuple[int, int, bytes]] = []
    with _open_gcode(path) as f:
        for line in f:
            m = THUMBNAIL_RE.match(line)
            if not m:
                continue
            w, h = int(m.group(1)), int(m.group(2))
            b64_lines: list[str] = []
            for data_line in f:
                stripped = data_line.strip()
                if stripped == "; thumbnail end":
                    break
                if stripped.startswith("; "):
                    b64_lines.append(stripped[2:])
            png_bytes = base64.b64decode("".join(b64_lines))
            results.append((w, h, png_bytes))
    return results


def _gcode_stem(path: pathlib.Path) -> str:
    """Return the stem without .gcode and .zst suffixes."""
    name = path.name
    for suffix in (".zst", ".gcode"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    return name


@click.command(name="thumbnails")
@click.argument(
    "directory",
    type=click.Path(exists=True, file_okay=False, path_type=pathlib.Path),
)
@click.option(
    "--overwrite",
    is_flag=True,
    help="Overwrite existing thumbnail files.",
)
@click.option(
    "--quality",
    default=90,
    show_default=True,
    help="WebP quality (1-100).",
)
def extract_thumbnails_cmd(
    directory: pathlib.Path,
    overwrite: bool,
    quality: int,
) -> None:
    """Extract embedded thumbnails from .gcode(.zst) files as .webp sidecar files."""
    gcode_files = sorted(
        [
            *directory.glob("*.gcode"),
            *directory.glob("*.gcode.zst"),
        ],
    )
    if not gcode_files:
        console.print("No .gcode(.zst) files found.")
        return

    total_extracted = 0
    for gcode_path in gcode_files:
        stem = _gcode_stem(gcode_path)
        try:
            thumbnails = extract_thumbnails(gcode_path)
        except Exception as e:
            console.print(f"[red]Error reading {gcode_path.name}: {e}[/red]")
            continue
        if not thumbnails:
            console.print(f"[dim]{gcode_path.name}: no thumbnails[/dim]")
            continue
        for i, (w, h, png_bytes) in enumerate(thumbnails):
            suffix = f"_{i}" if len(thumbnails) > 1 else ""
            dest = directory / f"{stem}{suffix}.webp"
            if dest.exists() and not overwrite:
                console.print(f"[dim]{dest.name}: already exists, skipping[/dim]")
                continue
            img = Image.open(io.BytesIO(png_bytes))
            img.save(dest, "WEBP", quality=quality)
            console.print(
                f"[green]{dest.name}[/green] ({w}x{h}) from {gcode_path.name}",
            )
            total_extracted += 1

    console.print(f"\n[bold]{total_extracted} thumbnail(s) extracted.[/bold]")
