"""Habit Tracker — terminal-based daily habit tracker with Rich UI."""

from __future__ import annotations

import calendar as cal
import csv
import json
import random
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

app = typer.Typer(help="Terminal-based habit tracker.")
console = Console()

DATA_FILE = Path(__file__).parent / "data.json"


# ── Data helpers ─────────────────────────────────────────────────────────────


def _load() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {"habits": []}


def _save(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, indent=2) + "\n")


def _find_habit(data: dict, name: str) -> dict | None:
    for h in data["habits"]:
        if h["name"].lower() == name.lower():
            return h
    return None


def _today() -> str:
    return date.today().isoformat()


# ── Streak / stats helpers ───────────────────────────────────────────────────


def _current_streak(checkins: dict) -> int:
    d = date.today()
    streak = 0
    while d.isoformat() in checkins:
        streak += 1
        d -= timedelta(days=1)
    return streak


def _best_streak(checkins: dict) -> int:
    if not checkins:
        return 0
    dates = sorted(date.fromisoformat(d) for d in checkins)
    best = current = 1
    for i in range(1, len(dates)):
        if dates[i] - dates[i - 1] == timedelta(days=1):
            current += 1
            best = max(best, current)
        else:
            current = 1
    return best


def _completion_rate(checkins: dict, days: int) -> float:
    today = date.today()
    count = sum(
        1
        for d in checkins
        if today - date.fromisoformat(d) < timedelta(days=days)
    )
    return (count / days) * 100 if days else 0


# ── Commands ─────────────────────────────────────────────────────────────────


@app.command()
def add(
    name: str,
    desc: str = typer.Option("", "--desc", help="Short description"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Comma-separated tags"),
):
    """Create a new habit."""
    data = _load()
    if _find_habit(data, name):
        console.print(f"[red]Habit '{name}' already exists.[/red]")
        raise typer.Exit(1)
    habit = {
        "id": uuid.uuid4().hex[:8],
        "name": name,
        "description": desc,
        "tags": [t.strip() for t in tags.split(",")] if tags else [],
        "created_at": _today(),
        "checkins": {},
    }
    data["habits"].append(habit)
    _save(data)
    console.print(f"[green]✓[/green] Habit [bold]{name}[/bold] created.")


@app.command("list")
def list_habits():
    """Show all habits with streak and 7-day rate."""
    data = _load()
    if not data["habits"]:
        console.print("[dim]No habits yet. Run [bold]habits add <name>[/bold] to create one.[/dim]")
        return
    table = Table(title="Habits", show_lines=True)
    table.add_column("Name", style="bold cyan")
    table.add_column("Description")
    table.add_column("Tags")
    table.add_column("Streak", justify="right")
    table.add_column("7d Rate", justify="right")
    table.add_column("Check-ins", justify="right")
    for h in data["habits"]:
        ci = h["checkins"]
        streak = _current_streak(ci)
        rate = _completion_rate(ci, 7)
        table.add_row(
            h["name"],
            h["description"],
            ", ".join(h["tags"]) if h["tags"] else "—",
            f"{streak}d",
            f"{rate:.0f}%",
            str(len(ci)),
        )
    console.print(table)


@app.command()
def checkin(
    name: str,
    date_str: Optional[str] = typer.Option(None, "--date", help="Date (YYYY-MM-DD), defaults to today"),
    note: str = typer.Option("", "--note", help="Optional note"),
):
    """Mark a habit as done for a given date."""
    data = _load()
    habit = _find_habit(data, name)
    if not habit:
        console.print(f"[red]Habit '{name}' not found.[/red]")
        raise typer.Exit(1)
    d = date_str or _today()
    habit["checkins"][d] = {"note": note}
    _save(data)
    console.print(f"[green]✓[/green] Checked in [bold]{habit['name']}[/bold] for {d}.")


@app.command("calendar")
def calendar_view(
    name: str,
    month: Optional[int] = typer.Option(None, "--month", help="Month number (1-12)"),
    year: Optional[int] = typer.Option(None, "--year", help="Year (e.g. 2026)"),
):
    """Show a month calendar for a habit."""
    data = _load()
    habit = _find_habit(data, name)
    if not habit:
        console.print(f"[red]Habit '{name}' not found.[/red]")
        raise typer.Exit(1)

    today = date.today()
    m = month or today.month
    y = year or today.year
    created = date.fromisoformat(habit["created_at"])
    checkins = habit["checkins"]

    table = Table(
        title=f"{habit['name']} — {cal.month_name[m]} {y}",
        show_lines=True,
    )
    for day_name in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
        table.add_column(day_name, justify="center", width=5)

    for week in cal.Calendar().monthdayscalendar(y, m):
        cells: list[str] = []
        for day in week:
            if day == 0:
                cells.append("")
                continue
            d = date(y, m, day)
            iso = d.isoformat()
            if iso in checkins:
                cells.append("[green]✓[/green]")
            elif d == today:
                cells.append("[yellow]·[/yellow]")
            elif d > today or d < created:
                cells.append(str(day))
            else:
                cells.append("[red]✗[/red]")
        table.add_row(*cells)

    console.print(table)


@app.command()
def stats():
    """Show a dashboard with rates, streaks, and top habits."""
    data = _load()
    if not data["habits"]:
        console.print("[dim]No habits yet.[/dim]")
        return

    rows: list[tuple[str, float, float, int, int, int]] = []
    for h in data["habits"]:
        ci = h["checkins"]
        rows.append((
            h["name"],
            _completion_rate(ci, 7),
            _completion_rate(ci, 30),
            _current_streak(ci),
            _best_streak(ci),
            len(ci),
        ))

    table = Table(title="Stats Dashboard", show_lines=True)
    table.add_column("Habit", style="bold cyan")
    table.add_column("7d Rate", justify="right")
    table.add_column("30d Rate", justify="right")
    table.add_column("Current Streak", justify="right")
    table.add_column("Best Streak", justify="right")
    table.add_column("Total Check-ins", justify="right")

    # Sort by 7-day rate descending
    for name, r7, r30, cs, bs, total in sorted(rows, key=lambda r: r[1], reverse=True):
        table.add_row(
            name,
            f"{r7:.0f}%",
            f"{r30:.0f}%",
            f"{cs}d",
            f"{bs}d",
            str(total),
        )

    console.print(table)


@app.command()
def edit(
    name: str,
    new_name: Optional[str] = typer.Option(None, "--name", help="New name"),
    desc: Optional[str] = typer.Option(None, "--desc", help="New description"),
    tags: Optional[str] = typer.Option(None, "--tags", help="New comma-separated tags"),
):
    """Edit an existing habit's properties."""
    data = _load()
    habit = _find_habit(data, name)
    if not habit:
        console.print(f"[red]Habit '{name}' not found.[/red]")
        raise typer.Exit(1)
    if new_name is not None:
        habit["name"] = new_name
    if desc is not None:
        habit["description"] = desc
    if tags is not None:
        habit["tags"] = [t.strip() for t in tags.split(",")]
    _save(data)
    console.print(f"[green]✓[/green] Habit updated.")


@app.command()
def delete(
    name: str,
    force: bool = typer.Option(False, "--force", help="Skip confirmation"),
):
    """Delete a habit."""
    data = _load()
    habit = _find_habit(data, name)
    if not habit:
        console.print(f"[red]Habit '{name}' not found.[/red]")
        raise typer.Exit(1)
    if not force:
        confirm = typer.confirm(f"Delete habit '{habit['name']}' and all its data?")
        if not confirm:
            console.print("Cancelled.")
            raise typer.Exit()
    data["habits"] = [h for h in data["habits"] if h["id"] != habit["id"]]
    _save(data)
    console.print(f"[green]✓[/green] Habit [bold]{habit['name']}[/bold] deleted.")


@app.command("export")
def export_csv(
    output: str = typer.Option("habits_export.csv", "--output", help="Output CSV file path"),
):
    """Export all check-ins to CSV."""
    data = _load()
    rows = []
    for h in data["habits"]:
        for d, info in sorted(h["checkins"].items()):
            rows.append({
                "habit": h["name"],
                "date": d,
                "note": info.get("note", ""),
                "tags": ", ".join(h["tags"]),
            })
    if not rows:
        console.print("[dim]No check-ins to export.[/dim]")
        return
    with open(output, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["habit", "date", "note", "tags"])
        writer.writeheader()
        writer.writerows(rows)
    console.print(f"[green]✓[/green] Exported {len(rows)} check-ins to [bold]{output}[/bold].")


@app.command()
def demo():
    """Seed 4 demo habits with ~30 days of realistic check-in data."""
    habits_spec = [
        ("Exercise", "30 min workout", ["health", "fitness"], 0.85),
        ("Reading", "Read for 20 minutes", ["learning"], 0.75),
        ("Meditation", "10 min mindfulness", ["health", "mindfulness"], 0.90),
        ("Coding", "Work on side project", ["learning", "tech"], 0.70),
    ]
    today = date.today()
    data = {"habits": []}
    for name, desc, tags, hit_rate in habits_spec:
        created = today - timedelta(days=35)
        checkins: dict[str, dict] = {}
        notes_pool = [
            "",
            "Good session",
            "Quick one today",
            "Felt great",
            "Pushed through",
            "Light day",
        ]
        for i in range(35):
            d = created + timedelta(days=i)
            if d > today:
                break
            if random.random() < hit_rate:
                checkins[d.isoformat()] = {"note": random.choice(notes_pool)}
        data["habits"].append({
            "id": uuid.uuid4().hex[:8],
            "name": name,
            "description": desc,
            "tags": tags,
            "created_at": created.isoformat(),
            "checkins": checkins,
        })
    _save(data)
    console.print(
        Panel(
            f"[green]✓[/green] Created {len(data['habits'])} demo habits with ~35 days of data.\n"
            "Run [bold]habits list[/bold] or [bold]habits stats[/bold] to explore.",
            title="Demo data loaded",
        )
    )


if __name__ == "__main__":
    app()
