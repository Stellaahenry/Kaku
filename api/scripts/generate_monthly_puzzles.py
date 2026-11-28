import argparse
import calendar
import random
from datetime import date

from api import db
from api.generator import generate_kakuro_grid, set_difficulty
from api.solver import generate_unique_puzzle
from api.serializer import puzzle_to_json


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _existing_dates(year: int, month: int) -> set[str]:
    start = f"{year}-{month:02d}-01"
    end = f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
    resp = (
        db.get_client()
        .table(db.PUZZLES_TABLE)
        .select("puzzle_date")
        .gte("puzzle_date", start)
        .lte("puzzle_date", end)
        .execute()
    )
    return {row["puzzle_date"] for row in resp.data or []}


def _generate_puzzle(year: int, month: int, day: int) -> dict:
    date_str = f"{year}-{month:02d}-{day:02d}"
    rng = random.Random(int(date(year, month, day).strftime("%Y%m%d")))

    while True:
        grid = generate_kakuro_grid(rng)
        if grid is None:
            continue

        result = generate_unique_puzzle(grid, rng)
        if result is None:
            continue

        grid.id = date_str
        grid.difficulty = set_difficulty(grid)
        return puzzle_to_json(grid, result)


def generate_and_store_month(year: int, month: int, overwrite: bool = False) -> int:
    """Generate and store puzzles for a month. Returns how many were written."""
    skip = set() if overwrite else _existing_dates(year, month)
    num_days = calendar.monthrange(year, month)[1]
    written = 0

    for day in range(1, num_days + 1):
        date_str = f"{year}-{month:02d}-{day:02d}"
        if date_str in skip:
            continue
        db.upsert_puzzles({date_str: _generate_puzzle(year, month, day)})
        written += 1

    print(f"{year}-{month:02d}: wrote {written} puzzle(s), {len(skip)} already existed.")
    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate daily puzzles. With no --year/--month, fills the current and next month."
    )
    parser.add_argument("--year", type=int)
    parser.add_argument("--month", type=int)
    parser.add_argument("--overwrite", action="store_true", help="Regenerate dates that already exist.")
    args = parser.parse_args()

    if (args.year is None) != (args.month is None):
        parser.error("--year and --month must be given together")

    if args.year is not None:
        targets = [(args.year, args.month)]
    else:
        today = date.today()
        targets = [(today.year, today.month), _next_month(today.year, today.month)]

    for year, month in targets:
        generate_and_store_month(year, month, overwrite=args.overwrite)
