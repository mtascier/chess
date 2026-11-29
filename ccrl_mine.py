"""CCRL yorumlu PGN'lerinden kör nokta madenciliği (aşama A'nın bedava hâli).

CCRL oyunları uzun sürede (40/15) ve her hamlede motorun kendi değerlendirmesiyle
({+0.34/24 11s} = hamleyi yapan tarafın açısından +0.34, derinlik 24) kaydedilir.
Kendi hızlı oyunlarımızı oynamak yerine bu değerlendirmeleri kullanırız.

İki tür sinyal:
  1) SAPMA: hedef motorun değerlendirmesi birkaç hamle sonra ciddi değişti.
  2) ANLAŞMAZLIK: hedef motorla rakip motor aynı anda farklı düşünüyordu ve oyunun
     sonucu rakibi haklı çıkardı. ("Rakip motor neyi anlamış da Stockfish anlamamış?")

Çıktı, scanner.py'nin aşama B'sine (derin doğrulama) verilebilecek aday listesidir.
"""
import argparse
import json
import math
import re
import sys

import chess
import chess.pgn

EVAL_RE = re.compile(r"([+-]?)(M?)(\d+(?:\.\d+)?)/(\d+)")


def parse_eval(comment: str):
    """'(Nc6) -0.21/42 61s' -> (cp, derinlik) hamleyi yapan taraf açısından."""
    m = EVAL_RE.search(comment)
    if not m:
        return None
    sign, mate, num, depth = m.groups()
    depth = int(depth)
    if depth <= 1:  # kitap hamlesi
        return None
    if mate:
        cp = 10_000 - int(float(num))
    else:
        cp = round(float(num) * 100)
    return (-cp if sign == "-" else cp), depth


def exp_score(cp_white: float) -> float:
    """Kaba cp -> beklenen skor dönüşümü (beyaz açısından)."""
    return 1 / (1 + math.exp(-cp_white / 120))


def mine(path, target, horizon, threshold, disagree):
    out = []
    with open(path, errors="replace") as f:
        while True:
            game = chess.pgn.read_game(f)
            if game is None:
                break
            h = game.headers
            if target not in h.get("White", "") + h.get("Black", ""):
                continue
            target_white = target in h.get("White", "")
            res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(h.get("Result"))
            if res is None:
                continue
            board = game.board()
            rows = []  # her yarım hamle: fen (hamleden önce), kim, E (beyaz açısından)
            for node in game.mainline():
                mover_white = board.turn == chess.WHITE
                ev = parse_eval(node.comment or "")
                if ev is not None:
                    cp, depth = ev
                    cpw = cp if mover_white else -cp
                    rows.append({"fen": board.fen(), "ply": board.ply(), "by_target": mover_white == target_white,
                                 "E": exp_score(cpw), "cp": cpw, "depth": depth})
                board.push(node.move)

            tgt = [r for r in rows if r["by_target"]]
            opp = {r["ply"]: r for r in rows if not r["by_target"]}
            last_pick = -999
            for i, r in enumerate(tgt):
                # gelecek: hedef motorun ~horizon yarım hamle sonraki kanaati, yoksa sonuç
                fut = next((x for x in tgt[i + 1:] if x["ply"] >= r["ply"] + horizon), None)
                future = fut["E"] if fut else res
                o = opp.get(r["ply"] + 1) or opp.get(r["ply"] - 1)
                kind = None
                if abs(future - r["E"]) >= threshold and abs(res - r["E"]) >= threshold:
                    kind = "sapma"
                if o is not None and abs(o["E"] - r["E"]) >= disagree and abs(res - o["E"]) < abs(res - r["E"]) - 0.2:
                    kind = "anlasmazlik"
                if kind and r["ply"] - last_pick > horizon:
                    last_pick = r["ply"]
                    out.append({
                        "white": h["White"], "black": h["Black"], "result": h["Result"], "date": h.get("Date"),
                        "ply": r["ply"], "fen": r["fen"], "kind": kind,
                        "E_target": round(r["E"], 3), "cp_target": r["cp"], "depth": r["depth"],
                        "E_opp": round(o["E"], 3) if o else None, "cp_opp": o["cp"] if o else None,
                        "E_future": round(future, 3), "result_value": res,
                    })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pgn")
    ap.add_argument("--target", default="Stockfish")
    ap.add_argument("--horizon", type=int, default=20)
    ap.add_argument("--threshold", type=float, default=0.25)
    ap.add_argument("--disagree", type=float, default=0.25)
    ap.add_argument("--out", default="-")
    a = ap.parse_args()
    rows = mine(a.pgn, a.target, a.horizon, a.threshold, a.disagree)
    f = sys.stdout if a.out == "-" else open(a.out, "w")
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} aday", file=sys.stderr)


if __name__ == "__main__":
    main()
