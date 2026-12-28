"""Command line: build a library from WAV files and identify clips.

    shazam-mvp add --db library.db --title "Song" --artist "Artist" song.wav
    shazam-mvp identify --db library.db clip.wav
    shazam-mvp eval --preset quick            # F04 evaluation harness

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

    ev = sub.add_parser("eval", help="run the F04 evaluation harness on generated audio")
    ev.add_argument("--preset", choices=("quick", "full"), default="quick")
    ev.add_argument("--out", help="results folder (default: eval/results/<preset>_<date>)")
    ev.add_argument("--seed", type=int, default=0, help="master seed (default: 0)")

    args = p.parse_args(argv)
    if args.cmd == "eval":
        return _eval(args)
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


def _eval(args) -> int:
    # Imported here so `add`, `identify` and --help don't pay for the harness.
    import time

    from .eval.report import default_out_dir, git_state, write_run
    from .eval.runner import run

    git = git_state()  # before the run creates any output, so its own folder can't mark the tree dirty
    t0 = time.perf_counter()
    res = run(args.preset, args.seed, progress=lambda msg: print(msg, file=sys.stderr))
    out = write_run(res, args.out or default_out_dir(args.preset), time.perf_counter() - t0, git)
    print(f"Wrote {out} in {time.perf_counter() - t0:.0f} s (on generated audio)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
