"""Offline end-to-end checks through lichess-bot itself: config, challenge filter, and a full game
against lichess-bot's mocked lichess.org (random mover as White). Run from .deps/lichess-bot:

    cd .deps/lichess-bot && venv/bin/python -m pytest -q -s -p no:cacheprovider ../../tests/test_lichess_bot_e2e.py
"""
import logging, os, random, threading
from pathlib import Path
from collections import Counter, defaultdict
from multiprocessing import Manager
from types import SimpleNamespace
import chess
import test_bot.lichess
from lib import config, lichess_bot, model
from lib.blocklist import OnlineBlocklist
from lib.timer import seconds

ME = None
CONFIG = str(Path(__file__).resolve().parent.parent / ".deps/config.yml")
os.environ.pop("LICHESS_BOT_TOKEN", None)


def load_cfg():
    cfg = config.load_config(CONFIG)
    global ME
    ME = cfg.config["challenge"]["allow_list"][0]
    return config.Configuration(cfg.config)


def challenge(name=None, rated=False, variant="standard", speed="blitz", limit=300, inc=3, title=None, tc=None):
    name = name or ME
    return {"id": "c1", "rated": rated, "variant": {"key": variant}, "perf": {"name": speed}, "speed": speed,
            "timeControl": tc or {"type": "clock", "limit": limit, "increment": inc},
            "challenger": {"name": name, "id": name.lower(), "title": title, "rating": 1500},
            "destUser": {"name": "PawnBot", "id": "pawnbot", "title": "BOT"},
            "color": "random", "finalColor": "white"}


def test_challenge_filter():
    cfg = load_cfg()
    assert cfg.engine.protocol == "uci" and not cfg.engine.ponder
    assert cfg.engine.uci_options.config == {"AvoidRepetition": True}
    assert cfg.challenge.modes == ["casual"] and cfg.challenge.variants == ["standard"]
    assert cfg.challenge.time_controls == ["bullet", "blitz", "rapid", "classical", "correspondence"]
    assert not cfg.matchmaking.allow_matchmaking
    assert cfg.abort_time > cfg.correspondence.disconnect_time  # or slow first moves abort correspondence games
    profile = {"username": "PawnBot", "perfs": {}}
    def check(**kw):
        c = model.Challenge(challenge(**kw), profile)
        return c.is_supported(cfg.challenge, defaultdict(list), Counter(), OnlineBlocklist([]), profile)
    cases = {
        "you, casual 5+3 blitz":            (check(), True),
        "you, casual 15+10 rapid":          (check(speed="rapid", limit=900, inc=10), True),
        "you, RATED blitz":                 (check(rated=True), False),
        "you, bullet 1+0":                  (check(speed="bullet", limit=60, inc=0), True),
        "you, classical 30+20":             (check(speed="classical", limit=1800, inc=20), True),
        "you, longest clock 180+180":       (check(speed="classical", limit=10800, inc=180), True),
        "you, correspondence 3 days":       (check(speed="correspondence", tc={"type": "correspondence", "daysPerTurn": 3}), True),
        "you, unlimited":                   (check(speed="correspondence", tc={"type": "unlimited"}), True),
        "you, ultrabullet (not for bots)":  (check(speed="ultraBullet", limit=15, inc=0), False),
        "you, RATED bullet":                (check(rated=True, speed="bullet", limit=60, inc=0), False),
        "someone else, casual bullet":      (check(name="Stranger", speed="bullet", limit=60, inc=0), False),
        "you, chess960":                    (check(variant="chess960"), False),
        "someone else, casual blitz":       (check(name="Stranger"), False),
        "your name, different case":        (check(name=ME.upper()), False),
        "a BOT, casual blitz":              (check(name="SomeBot", title="BOT"), False),
    }
    for label, ((ok, reason), want) in cases.items():
        print(f"  {label:32s} -> {'accept' if ok else 'decline (' + reason + ')'}")
        assert ok == want, label


def test_takebacks():
    assert load_cfg().max_takebacks_accepted == 5
    game = SimpleNamespace(id="testgame", state={"status": "mate"})
    lichess_bot.record_takeback(game, 3)  # fails if setup.sh didn't make the folder
    assert lichess_bot.read_takeback_record(game) == 3
    lichess_bot.delete_takeback_record(game)
    assert lichess_bot.read_takeback_record(game) == 0


def random_white(move_queue, board_queue, clock_queue, results):
    """Mock lichess.org: random mover as White, the bot under test as Black; checks bot moves are legal."""
    rng, board, t, inc = random.Random(7), chess.Board(), seconds(180), seconds(2)
    illegal = []
    while not board.is_game_over(claim_draw=True) and board.ply() < 400:
        if board.turn == chess.WHITE:
            board.push(rng.choice(list(board.legal_moves)))
            board_queue.put(board); clock_queue.put((t, t, inc))
        else:
            while (mv := move_queue.get()) is None:
                board_queue.put(board); clock_queue.put((t, t, inc)); move_queue.task_done()
            if mv not in board.legal_moves:
                illegal.append((board.fen(), mv))
            board.push(mv); move_queue.task_done()
    board_queue.put(board); clock_queue.put((t, t, inc))
    results.put((board.ply(), board.outcome(claim_draw=True), illegal, chess.Board().variation_san(board.move_stack)))


def test_full_game_through_lichess_bot():
    cfg = load_cfg()
    lichess_bot.logging_configurer(logging.INFO, None, True)
    m = Manager()
    bq, cq, mq, res = m.Queue(), m.Queue(), m.Queue(), m.Queue()
    li = test_bot.lichess.Lichess(mq, bq, cq)
    lichess_bot.disable_restart()
    thr = threading.Thread(target=random_white, args=[mq, bq, cq, res]); thr.start()
    lichess_bot.start(li, li.get_profile(), cfg, logging.INFO, None, True, one_game=True)
    plies, outcome, illegal, san = res.get(); thr.join()
    print(f"\n  game: {plies} plies, {outcome.termination.name if outcome else 'cap'}, "
          f"winner={'Pawn (Black)' if outcome and outcome.winner is chess.BLACK else outcome and outcome.winner}")
    print("  " + san[:300] + ("..." if len(san) > 300 else ""))
    assert not illegal, illegal
    assert outcome is not None
