"""Typer command line interface."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from minilake import __version__
from minilake.catalog import Catalog
from minilake.config import Settings
from minilake.ingest import ingest_file
from minilake.transform import build_gold_summary, transform_latest

app = typer.Typer(name="minilake", help="A local-first medallion lakehouse.", no_args_is_help=True)
console = Console()


def _settings(home: Path | None) -> Settings:
    settings = Settings.load(home)
    settings.initialize()
    return settings


@app.command()
def version() -> None:
    """Print the installed version."""
    console.print(f"MiniLake {__version__}")


@app.command()
def init(home: Path | None = typer.Option(None, "--home")) -> None:
    """Initialize storage and the metadata catalog."""
    settings = _settings(home)
    Catalog(settings.catalog)
    console.print(f"[green]Initialized MiniLake at {settings.home}[/green]")


@app.command()
def ingest(
    source: Path = typer.Option(..., "--source", exists=True, readable=True),
    dataset: str = typer.Option(..., "--dataset"),
    home: Path | None = typer.Option(None, "--home"),
    force: bool = typer.Option(False, "--force"),
) -> None:
    """Copy a source dataset into immutable Bronze storage."""
    settings = _settings(home)
    try:
        result = ingest_file(source, dataset, settings, force)
    except (ValueError, OSError) as exc:
        console.print(f"[red]Ingestion failed: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print_json(result.model_dump_json(indent=2))


@app.command()
def run(
    dataset: str = typer.Option(..., "--dataset"), home: Path | None = typer.Option(None, "--home")
) -> None:
    """Transform latest Bronze batch into Silver and Gold."""
    settings = _settings(home)
    try:
        result = transform_latest(dataset, settings)
        gold = build_gold_summary(dataset, settings)
    except (ValueError, OSError) as exc:
        console.print(f"[red]Pipeline failed: {exc}[/red]")
        raise typer.Exit(1) from exc
    console.print_json(result.model_copy(update={"gold_path": str(gold)}).model_dump_json(indent=2))


@app.command()
def report(
    dataset: str | None = typer.Option(None, "--dataset"),
    home: Path | None = typer.Option(None, "--home"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Display catalog run history."""
    rows = Catalog(_settings(home).catalog).summary(dataset)
    if as_json:
        console.print_json(json.dumps(rows, default=str))
        return
    table = Table(title="MiniLake Catalog")
    columns = ("dataset", "batch_id", "row_count", "accepted_rows", "rejected_rows", "status")
    for column in columns:
        table.add_column(column)
    for row in rows:
        table.add_row(*[str(row.get(column) or "-") for column in columns])
    console.print(table)


@app.command()
def quality(
    dataset: str = typer.Option(..., "--dataset"), home: Path | None = typer.Option(None, "--home")
) -> None:
    """Show quality metrics for the latest batch."""
    settings = _settings(home)
    catalog = Catalog(settings.catalog)
    report = catalog.quality_report(dataset)
    batch_id = report.get("batch_id")
    if batch_id:
        report["issues"] = catalog.quality_issues(str(batch_id))
    console.print_json(json.dumps(report, default=str))
