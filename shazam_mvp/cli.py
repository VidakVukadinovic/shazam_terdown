"""Command line: build a library from WAV files and identify clips.

    shazam-mvp add --db library.db --title "Song" --artist "Artist" song.wav
    shazam-mvp identify --db library.db clip.wav

Exit codes: 0 success, 1 no match, 2 error (missing library, duplicate track).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from datetime import date

from .engine import Catalog, DuplicateTrackError, Matcher, connect, load_audio


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="shazam-mvp")
    sub = p.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("add", help="add a track to the library")
    add.add_argument("wav")
    add.add_argument("--db", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--artist", required=True)
    add.add_argument("--release-date", type=date.fromisoformat)

    ident = sub.add_parser("identify", help="identify a clip")
    ident.add_argument("wav")
    ident.add_argument("--db", required=True)

    args = p.parse_args(argv)
    if args.cmd == "identify" and not Path(args.db).is_file():
        # connect() would quietly create an empty library and report "No match".
        print(f"Library not found: {args.db}", file=sys.stderr)
        return 2
    catalog = Catalog(connect(args.db))

    if args.cmd == "add":
        try:
            track = catalog.add(args.title, args.artist, load_audio(args.wav), release_date=args.release_date)
        except DuplicateTrackError as e:
            print(f"Not added: {e}", file=sys.stderr)
            return 2
        print(f"Added #{track.id}: {track.artist} - {track.title} ({catalog.index.count(track.id)} hashes)")
        return 0

    match = Matcher(catalog).identify(load_audio(args.wav))
    if match is None:
        print("No match")
        return 1
    print(
        f"{match.track.artist} - {match.track.title}"
        f" (score {match.score}, clip starts at {match.offset_seconds:.1f}s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
