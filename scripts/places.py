"""Manage the local place directory and explicit album links."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.app.places import create_place, link_album, list_places, set_pin
from chromantis.db.repository import Repository


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("name")
    create.add_argument("--latitude", type=float)
    create.add_argument("--longitude", type=float)
    listing = commands.add_parser("list")
    listing.add_argument("--after", type=int, default=0)
    pin = commands.add_parser("pin")
    pin.add_argument("place_id", type=int)
    pin.add_argument("latitude", type=float)
    pin.add_argument("longitude", type=float)
    unpin = commands.add_parser("unpin")
    unpin.add_argument("place_id", type=int)
    link = commands.add_parser("link")
    link.add_argument("place_id", type=int)
    link.add_argument("album", help="Exact indexed path, e.g. 2003(2)/Viaje a Madrid")
    unlink = commands.add_parser("unlink")
    unlink.add_argument("album")
    args = parser.parse_args()
    try:
        if not args.database.is_file():
            raise ValueError("Select an existing SQLite index.")
        if hasattr(args, "place_id") and not 1 <= args.place_id < 2**63:
            raise ValueError("Invalid place ID.")
        repository = Repository(str(args.database))
        if args.command == "create":
            print(create_place(repository, args.name, args.latitude, args.longitude))
        elif args.command == "list":
            print(json.dumps(list_places(repository, after=args.after), indent=2, ensure_ascii=True))
        elif args.command in {"pin", "unpin"}:
            set_pin(repository, args.place_id, getattr(args, "latitude", None), getattr(args, "longitude", None))
        else:
            link_album(repository, args.album, getattr(args, "place_id", None))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Places: {error}\n")


if __name__ == "__main__":
    main()
