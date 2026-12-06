"""Check Pawn's repetition filter works through the UCI wrapper (run with Pawn's own Python).

Finds positions where `avoid_repetition` changes Pawn's move, then checks the wrapper plays the filtered move
when given the full move history (as lichess-bot sends it) and the unfiltered one when given only a FEN.
    .deps/pawn/.venv/bin/python tests/repetition_test.py
"""

import random
import sys
from pathlib import Path

import chess
import chess.engine

REPO = Path(__file__).resolve().parent.parent
PAWN = REPO / ".deps/pawn"
sys.path.insert(0, str(PAWN))
from pawn.engine import Engine  # noqa: E402
from pawn.model import load  # noqa: E402


def main() -> None:
    eng = Engine(load(str(PAWN / "weights/pawn-1m")))
    rng = random.Random(1)
    found = []
    for _ in range(60):
        b = chess.Board()
        for _ in range(rng.randint(2, 8)):
            b.push(rng.choice(list(b.legal_moves)))
        while not b.is_game_over(claim_draw=True) and b.ply() < 300 and len(found) < 8:
            off, on = eng.best_moves([b])[0], eng.best_moves([b], avoid_repetition=True)[0]
            if on != off:
                found.append((b.copy(), off, on))
            b.push(off)  # self-play without the filter, to provoke repetitions
        if len(found) >= 8:
            break
    assert found, "no positions found where the filter matters"
    uci = chess.engine.SimpleEngine.popen_uci([sys.executable, str(REPO / "engine/pawn_uci.py"), f"--pawn-dir={PAWN}"])
    for b, off, on in found:
        assert uci.play(b, chess.engine.Limit(time=1)).move == on, "history not used"
        assert uci.play(chess.Board(b.fen()), chess.engine.Limit(time=1)).move == off
    uci.quit()
    print(f"OK: {len(found)} positions; wrapper avoids repetition with full history and not without it")


if __name__ == "__main__":
    main()
