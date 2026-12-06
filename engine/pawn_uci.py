"""Minimal UCI wrapper around Pawn (https://github.com/d3xvn/pawn) for lichess-bot.

Run it with Pawn's own Python environment, so lichess-bot's environment stays separate:

    /path/to/pawn/.venv/bin/python pawn_uci.py --pawn-dir=/path/to/pawn

Pawn has no search: every `go` is one forward pass, so clock parameters are ignored.
The whole game from `position startpos moves ...` is replayed onto a python-chess board,
so Pawn's repetition filter (`Engine.best_moves(..., avoid_repetition=True)`) sees the history.
"""

import argparse
import sys
from pathlib import Path

import chess


def parse_position(tokens: list[str]) -> chess.Board:
    """tokens after 'position': 'startpos [moves ...]' or 'fen <6 fields> [moves ...]'."""
    if "moves" in tokens:
        i = tokens.index("moves")
        spec, moves = tokens[:i], tokens[i + 1 :]
    else:
        spec, moves = tokens, []
    board = chess.Board() if spec[0] == "startpos" else chess.Board(" ".join(spec[1:]))
    for mv in moves:
        board.push_uci(mv)
    return board


def parse_setoption(tokens: list[str]) -> tuple[str, str]:
    """tokens after 'setoption': 'name <words> [value <words>]'."""
    i = tokens.index("value") if "value" in tokens else len(tokens)
    return " ".join(tokens[1:i]), " ".join(tokens[i + 1 :])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pawn-dir", required=True, help="path to the cloned Pawn repo")
    ap.add_argument("--weights", default="weights/pawn-1m", help="checkpoint (no extension), relative to --pawn-dir")
    args = ap.parse_args()

    pawn_dir = Path(args.pawn_dir).resolve()
    sys.path.insert(0, str(pawn_dir))
    from pawn.engine import Engine
    from pawn.model import load

    engine = None
    board = chess.Board()
    avoid_repetition = True

    def send(line: str) -> None:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()

    def get_engine():
        nonlocal engine
        if engine is None:
            engine = Engine(load(str(pawn_dir / args.weights)))
            engine.best_moves([chess.Board()])  # warm-up: the first MLX call is slow
        return engine

    for line in sys.stdin:
        tokens = line.split()
        if not tokens:
            continue
        cmd = tokens[0]
        if cmd == "uci":
            send("id name Pawn")
            send("id author Deven Joshi")
            send("option name AvoidRepetition type check default true")
            send("uciok")
        elif cmd == "isready":
            get_engine()
            send("readyok")
        elif cmd == "setoption":
            name, value = parse_setoption(tokens[1:])
            if name.lower() == "avoidrepetition":
                avoid_repetition = value.lower() == "true"
        elif cmd == "ucinewgame":
            board = chess.Board()
        elif cmd == "position":
            board = parse_position(tokens[1:])
        elif cmd == "go":
            if not any(board.legal_moves):
                send("bestmove 0000")
                continue
            move = get_engine().best_moves([board], avoid_repetition=avoid_repetition)[0]
            send(f"bestmove {move.uci()}")
        elif cmd == "quit":
            break
        # 'stop' and 'ponderhit' need nothing: moves are returned immediately and Pawn never ponders.


if __name__ == "__main__":
    main()
