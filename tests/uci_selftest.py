"""Engine self-test, no Lichess needed: UCI handshake, a mate-in-one, then games against a random mover.

Every Pawn move must be legal (python-chess raises on an illegal bestmove; we also assert it).
    .deps/lichess-bot/venv/bin/python tests/uci_selftest.py --games 10
"""

import argparse
import collections
import random
import time
from pathlib import Path

import chess
import chess.engine

REPO = Path(__file__).resolve().parent.parent
DEPS = REPO / ".deps"
CMD = [str(DEPS / "pawn/.venv/bin/python"), str(REPO / "engine/pawn_uci.py"), f"--pawn-dir={DEPS / 'pawn'}"]
STARTS = [chess.STARTING_FEN, "4k3/PPPPPPPP/8/8/8/8/pppppppp/4K3 w - - 0 1", "8/3k4/8/8/8/8/3K4/Q7 w - - 0 1"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=10)
    n = ap.parse_args().games
    rng = random.Random(0)
    eng = chess.engine.SimpleEngine.popen_uci(CMD)
    assert eng.id.get("name") == "Pawn", eng.id
    eng.configure({"AvoidRepetition": True})
    mate = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4")
    assert eng.play(mate, chess.engine.Limit(time=1)).move == chess.Move.from_uci("f3f7"), "missed mate in one"
    results, moves, promos, t0 = collections.Counter(), 0, 0, time.time()
    for g in range(n):
        board = chess.Board(STARTS[g % 3])
        pawn_white = g % 2 == 0
        while not board.is_game_over(claim_draw=False) and board.ply() < 600:
            if board.turn == (chess.WHITE if pawn_white else chess.BLACK):
                mv = eng.play(board, chess.engine.Limit(time=1)).move
                assert mv in board.legal_moves, (board.fen(), mv)
                moves += 1
                promos += bool(mv.promotion)
            else:
                mv = rng.choice(list(board.legal_moves))
            board.push(mv)
        out = board.outcome(claim_draw=False)
        results["unfinished" if out is None else "draw" if out.winner is None
                else "pawn won" if out.winner == pawn_white else "random won"] += 1
    eng.quit()
    print(f"OK: handshake, mate-in-one, {n} games vs random: {moves} Pawn moves all legal, {promos} promotions, "
          f"{(time.time() - t0) / max(moves, 1) * 1000:.0f} ms/move; {dict(results)}")


if __name__ == "__main__":
    main()
