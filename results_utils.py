from __future__ import annotations

from datetime import datetime
from pathlib import Path

RESULTS_ROOT = Path("results")


def default_tournament_name() -> str:
    date_string = datetime.today().strftime("%Y-%m-%d %H_%M_%S")
    return f"{date_string} Negotiation Tournament v2"


def create_tournament_run_dir(
    tournament_name: str | None = None,
    results_root: Path | str = RESULTS_ROOT,
) -> tuple[Path, str]:
    name = tournament_name or default_tournament_name()
    run_dir = Path(results_root) / name
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir, name


def tournament_csv_path(run_dir: Path, tournament_name: str) -> Path:
    return run_dir / f"{tournament_name}.csv"


def analysis_csv_path(run_dir: Path, tournament_name: str, section: str) -> Path:
    return run_dir / f"{tournament_name} - {section}.csv"


def agent_configs_csv_path(run_dir: Path, tournament_name: str) -> Path:
    return run_dir / f"{tournament_name} - agent_configs.csv"


def resolve_tournament_run(csv_file: str | Path) -> tuple[Path, Path, str]:
    """
    Resolve tournament run directory, CSV path, and tournament name.

    Accepts either:
      - path to the tournament CSV file
      - path to the run directory containing the tournament CSV
    """
    path = Path(csv_file)

    if path.is_dir():
        csv_files = sorted(path.glob("*.csv"))
        tournament_csvs = [
            csv_path
            for csv_path in csv_files
            if " - " not in csv_path.stem
        ]
        if len(tournament_csvs) != 1:
            raise ValueError(
                f"Expected exactly one tournament CSV in {path}, found {len(tournament_csvs)}."
            )
        csv_path = tournament_csvs[0]
        run_dir = path
        tournament_name = csv_path.stem
        return run_dir, csv_path, tournament_name

    if not path.is_file():
        raise FileNotFoundError(f"Tournament path not found: {path}")

    run_dir = path.parent
    tournament_name = path.stem
    return run_dir, path, tournament_name
