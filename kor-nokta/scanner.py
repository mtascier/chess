"""Kör nokta tarayıcısı.

Aşama A (ucuz):  Stockfish kendine karşı hızlı oynar (az node), her hamlede
                 değerlendirmesini kaydeder. Değerlendirmenin H yarım hamle
                 sonra ciddi biçimde değiştiği anlar "aday" olarak işaretlenir.
Aşama B (pahalı): Her aday için
                  1) derin arama (çok node) ile pozisyon tekrar değerlendirilir,
                  2) daha güçlü ayarla H yarım hamlelik bir doğrulama hattı
                     oynanır ve hattın sonu derin değerlendirilir (= "gerçek").
                 Sonuç:
                  - derin arama gerçeği buluyorsa  -> UFUK (hesap) hatası
                  - derin arama da yanılıyorsa     -> KAVRAMSAL kör nokta

Tüm değerlendirmeler Stockfish'in kendi WDL çıktısından hesaplanan beklenen
skordur (beyaz açısından, 0 = siyah kazanır, 0.5 = berabere, 1 = beyaz kazanır).
"""
import argparse
import json
import os
import random
import time
from multiprocessing import Pool

import chess
import chess.engine

import features

ENGINE_PATH = os.environ.get("SF_PATH", "/home/user/engines/stockfish")

# Çeşitlilik için açılışlar. Kapalı yapılar (Fransız, Şah Hint, Hollanda...)
# bilerek fazla tutuldu; uzun vadeli plan gerektiren pozisyonlar üretirler.
OPENINGS = [
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",          # İspanyol
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3",               # İtalyan
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6",          # Najdorf
    "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 e5 Nb5 d6",          # Sveshnikov
    "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6",              # Fransız ilerleme (kilitli)
    "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3",       # Fransız Winawer
    "e4 c6 d4 d5 e5 Bf5 Nf3 e6",                     # Caro-Kann ilerleme
    "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7",  # Şah Hint (kilitli)
    "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3 e5 d5",   # Şah Hint Sämisch
    "d4 f5 c4 Nf6 g3 e6 Bg2 d5 Nf3 c6",              # Hollanda Stonewall
    "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O",            # Vezir Gambiti Reddi
    "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7",            # Yarı Slav
    "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5",            # Nimzo-Hint
    "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6",           # Modern Benoni
    "d4 Nf6 c4 c5 d5 b5 cxb5 a6",                    # Benko Gambiti (feda)
    "c4 e5 Nc3 Nf6 g3 d5 cxd5 Nxd5 Bg2",             # İngiliz
    "Nf3 d5 g3 Nf6 Bg2 e6 O-O Be7 d3",               # Reti / KİA
    "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ne5",                # Şah Gambiti (feda)
    "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3",              # Evans Gambiti (feda)
    "d4 d5 e4 dxe4 Nc3 Nf6 f3 exf3 Nxf3",            # Blackmar-Diemer (feda)
    "e4 d6 d4 Nf6 Nc3 g6 f4 Bg7 Nf3",                # Pirc Avusturya
    "e4 c5 c3 d5 exd5 Qxd5 d4 Nf6 Nf3",              # Alapin
    "d4 Nf6 Bg5 Ne4 Bf4 c5 f3",                      # Trompowsky
    "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5",          # Petrov
]


_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = chess.engine.SimpleEngine.popen_uci(ENGINE_PATH)
        _engine.configure({"UCI_ShowWDL": True, "Threads": 1, "Hash": 128})
    return _engine


def expected(info) -> float:
    """Beyaz açısından beklenen skor (0..1)."""
    wdl = info.get("wdl")
    if wdl is not None:
        return wdl.white().expectation()
    return info["score"].white().wdl(model="sf").expectation()


def result_value(board: chess.Board):
    res = board.result(claim_draw=True)
    return {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(res)


def opening_board(rng: random.Random, eng) -> chess.Board:
    board = chess.Board()
    for san in rng.choice(OPENINGS).split():
        board.push_san(san)
    # Rastgele ama makul sapma: en iyiye 50 cp yakın hamlelerden biri
    for _ in range(rng.randint(3, 6)):
        if board.is_game_over():
            break
        infos = eng.analyse(board, chess.engine.Limit(nodes=40_000), multipv=4)
        best = infos[0]["score"].relative.score(mate_score=10_000)
        ok = [i["pv"][0] for i in infos
              if "pv" in i and best - i["score"].relative.score(mate_score=10_000) <= 50]
        board.push(rng.choice(ok))
    return board


# ---------------------------------------------------------------- Aşama A
def play_game(args):
    game_id, seed, fast_nodes, max_plies = args
    rng = random.Random(seed)
    eng = _get_engine()
    board = opening_board(rng, eng)
    start_fen = board.fen()
    plies = []  # her eleman: fen, E (hızlı değerlendirme), oynanan hamle
    while not board.is_game_over(claim_draw=True) and len(plies) < max_plies:
        info = eng.analyse(board, chess.engine.Limit(nodes=fast_nodes), game=("A", game_id))
        move = info["pv"][0]
        plies.append({"fen": board.fen(), "E": round(expected(info), 4), "move": move.uci()})
        board.push(move)
    return {
        "id": game_id,
        "start_fen": start_fen,
        "plies": plies,
        "result": result_value(board) if board.is_game_over(claim_draw=True) else None,
        "final_fen": board.fen(),
    }


def find_candidates(game, horizon, threshold):
    """Değerlendirmenin `horizon` yarım hamle içinde `threshold`dan fazla değiştiği,
    her kümenin ilk anı (motorun yanılmaya başladığı yer)."""
    E = [p["E"] for p in game["plies"]]
    n = len(E)
    flagged = []
    for t in range(n):
        if t + horizon < n:
            future = E[t + horizon]
        elif game["result"] is not None:
            future = game["result"]
        else:
            continue
        if abs(future - E[t]) >= threshold:
            flagged.append(t)
    picks, last = [], -10**9
    for t in flagged:
        if t - last > horizon:
            picks.append(t)
        last = t
    return picks


# ---------------------------------------------------------------- Aşama B
def verify_position(fen, e_fast, horizon, deep_nodes, verify_nodes, early_plies=8, early_tol=0.08, tag=None):
    """Tek bir pozisyonu derin arama + doğrulama hattıyla sınar.

    Erken durdurma: doğrulama hattının ilk `early_plies` yarım hamlesinde değerlendirme
    derin aramadan `early_tol`dan fazla sapmıyorsa hat kesilir (derin arama zaten
    doğru kabul edilir). 300 oyunluk veride bu ~%40 zaman kazandırdı.
    """
    eng = _get_engine()
    board = chess.Board(fen)
    deep = eng.analyse(board, chess.engine.Limit(nodes=deep_nodes), game=tag)
    e_deep = expected(deep)

    line = board.copy()
    vline, vevals = [], []
    stopped_early = False
    for i in range(horizon):
        if line.is_game_over(claim_draw=True):
            break
        vi = eng.analyse(line, chess.engine.Limit(nodes=verify_nodes), game=tag)
        mv = vi["pv"][0]
        vevals.append(round(expected(vi), 3))
        vline.append(line.san(mv))
        line.push(mv)
        if early_plies and i + 1 == early_plies and all(abs(v - e_deep) < early_tol for v in vevals):
            stopped_early = True
            break
    if stopped_early:
        e_truth = vevals[-1]
    elif line.is_game_over(claim_draw=True):
        e_truth = result_value(line)
    else:
        e_truth = expected(eng.analyse(line, chess.engine.Limit(nodes=deep_nodes), game=tag))

    feat = features.describe(board)
    kind = "ufuk" if abs(e_deep - e_truth) < 0.12 else "kavramsal"
    real = abs(e_fast - e_truth) >= 0.2 or abs(e_deep - e_truth) >= 0.2
    return {
        "fen": fen,
        "E_fast": round(e_fast, 3), "E_deep": round(e_deep, 3), "E_truth": round(e_truth, 3),
        "kind": kind if real else "yanlis-alarm",
        "categories": features.categorize(feat, e_deep, e_truth) if real else [],
        "features": feat,
        "deep_pv": board.variation_san(deep.get("pv", [])[:8]).split(),
        "verify_line": vline,
        "verify_evals": vevals,
        "stopped_early": stopped_early,
    }


def verify(args):
    game, t, horizon, deep_nodes, verify_nodes, early_plies, early_tol = args
    p = game["plies"][t]
    r = verify_position(p["fen"], p["E"], horizon, deep_nodes, verify_nodes,
                        early_plies, early_tol, tag=("B", game["id"], t))
    r.update({
        "game": game["id"], "ply": t,
        "timeline": [g["E"] for g in game["plies"][max(0, t - 10): t + horizon + 10]],
        "timeline_start": max(0, t - 10),
    })
    return r


def main():
    ap = argparse.ArgumentParser(description="Stockfish kör nokta tarayıcısı")
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--fast-nodes", type=int, default=60_000)
    ap.add_argument("--verify-nodes", type=int, default=3_000_000)
    ap.add_argument("--deep-nodes", type=int, default=3_000_000)
    ap.add_argument("--horizon", type=int, default=16, help="yarım hamle")
    ap.add_argument("--threshold", type=float, default=0.25)
    ap.add_argument("--max-plies", type=int, default=240)
    ap.add_argument("--early-plies", type=int, default=8, help="erken durdurma kontrolü (0 = kapalı)")
    ap.add_argument("--early-tol", type=float, default=0.08)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="results/run1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()

    with Pool(a.workers) as pool:
        jobs = [(i, a.seed * 100_000 + i, a.fast_nodes, a.max_plies) for i in range(a.games)]
        games = []
        with open(f"{a.out}/games.jsonl", "w") as f:
            for g in pool.imap_unordered(play_game, jobs):
                games.append(g)
                f.write(json.dumps(g) + "\n")
                f.flush()
                print(f"[A] oyun {len(games)}/{a.games} bitti ({len(g['plies'])} yarım hamle, "
                      f"sonuç {g['result']}) {time.time()-t0:.0f}s", flush=True)

        cands, seen = [], set()
        for g in games:
            for t in find_candidates(g, a.horizon, a.threshold):
                key = " ".join(g["plies"][t]["fen"].split()[:4])  # aynı pozisyonu iki kez test etme
                if key not in seen:
                    seen.add(key)
                    cands.append((g, t, a.horizon, a.deep_nodes, a.verify_nodes, a.early_plies, a.early_tol))
        print(f"[A] {len(cands)} aday bulundu", flush=True)

        n = 0
        with open(f"{a.out}/blindspots.jsonl", "w") as f:
            for r in pool.imap_unordered(verify, cands):
                n += 1
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                print(f"[B] {n}/{len(cands)} {r['kind']:<12} {','.join(r['categories'])} "
                      f"fast={r['E_fast']} deep={r['E_deep']} gercek={r['E_truth']} "
                      f"{time.time()-t0:.0f}s", flush=True)

    json.dump(vars(a), open(f"{a.out}/config.json", "w"), indent=2)
    print(f"Bitti: {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
