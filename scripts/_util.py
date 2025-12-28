"""Shared utilities for IoT discovery scripts."""

import json
import socket
from pathlib import Path
from rich.console import Console
from rich.table import Table

console = Console()

SECRETS_DIR = Path(__file__).parent.parent / "secrets"
SECRETS_DIR.mkdir(exist_ok=True)


def get_local_ip() -> str:
    """Get the local IP address of this machine."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()


def get_network_prefix() -> str:
    """Get the network prefix (e.g., '192.168.1') from local IP."""
    local_ip = get_local_ip()
    return ".".join(local_ip.split(".")[:-1])


def save_json(filename: str, data: dict) -> Path:
    """Save data to JSON file in secrets directory."""
    filepath = SECRETS_DIR / filename
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    console.print(f"[green]Saved to {filepath}[/green]")
    return filepath


def load_json(filename: str) -> dict | None:
    """Load data from JSON file in secrets directory."""
    filepath = SECRETS_DIR / filename
    if filepath.exists():
        with open(filepath) as f:
            return json.load(f)
    return None


def print_table(rows: list[dict], title: str = None):
    """Print a nice table using rich from list of dicts."""
    if not rows:
        console.print("[yellow]No data to display[/yellow]")
        return
    
    table = Table(title=title)
    
    # Get columns from first row
    columns = list(rows[0].keys())
    for col in columns:
        table.add_column(col)
    
    for row in rows:
        table.add_row(*[str(row.get(col, "")) for col in columns])
    
    console.print(table)
