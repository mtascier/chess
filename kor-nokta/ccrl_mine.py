"""CCRL yorumlu PGN'lerinden kör nokta madenciliği (aşama A'nın bedava hâli).

CCRL oyunları uzun sürede (40/15) oynanır ve her hamlede motorun kendi
değerlendirmesi yorum olarak kaydedilir: {(Nc6) -0.21/42 61s}
= hamleyi yapan taraf açısından -0.21 piyon, derinlik 42.

Neden sadece "abartma"?
  Stockfish'in kazandığı bir oyunda değerlendirmesinin sonradan yükselmesi çoğu zaman
  RAKİBİN hatasıdır, Stockfish'in kör noktası değil. Ama Stockfish kendi pozisyonunu
  gerçekte olduğundan İYİ sanmışsa (ör. +1.5 der, oyun berabere biter) bunu rakibin
  hatası açıklayamaz: rakibin hatası sonucu Stockfish lehine değiştirirdi.
  Bu yüzden şu koşulu arıyoruz:
      Stockfish'in kendi beklenen skoru - oyunun Stockfish için gerçek sonucu >= eşik

Kalan adaylar scanner.verify_position() ile güncel Stockfish'e karşı doğrulanır.

Kullanım (arşivi diske açmadan, akış hâlinde):
    7z x -so CCRL-4040-commented.pgn.7z | python ccrl_mine.py - --out adaylar.jsonl
"""
import argparse
import io
import json
import re
import sys
import time

import chess
import chess.engine
import chess.pgn

EVAL_RE = re.compile(r"([+-]?)(M?)(\d+(?:\.\d+)?)/(\d+)")


def parse_eval(comment: str):
    """'(Nc6) -0.21/42 61s' -> (PovScore benzeri skor, derinlik); hamleyi yapan açısından."""
    m = EVAL_RE.search(comment or "")
    if not m:
        return None
    sign, mate, num, depth = m.groups()
    depth = int(depth)
    if depth <= 1:  # kitap hamlesi
        return None
    neg = sign == "-"
    if mate:
        n = int(float(num))
        return chess.engine.Mate(-n if neg else n), depth
    cp = round(float(num) * 100)
    return chess.engine.Cp(-cp if neg else cp), depth


def expected(score, ply):
    return score.wdl(model="sf", ply=ply).expectation()


def score_str(score):
    m = score.mate()
    return f"M{m}" if m is not None else f"{score.score() / 100:+.2f}"


def mine_game(game, target_re, thr, min_ply):
    h = game.headers
    white, black = h.get("White", ""), h.get("Black", "")
    tw, tb = bool(target_re.search(white)), bool(target_re.search(black))
    if tw == tb:  # hedef yok ya da iki taraf da hedef
        return []
    res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(h.get("Result"))
    if res is None:
        return []
    R = res if tw else 1 - res  # hedefin gerçek skoru
    board = game.board()
    rows = []
    for node in game.mainline():
        ev = parse_eval(node.comment)
        mover_is_target = (board.turn == chess.WHITE) == tw
        if ev is not None and board.ply() >= min_ply:
            sc, depth = ev
            rows.append((board.ply(), board.fen(), mover_is_target, sc, depth))
        board.push(node.move)

    out = []
    for i, (ply, fen, is_t, sc, depth) in enumerate(rows):
        if not is_t:
            continue
        S = expected(sc, ply)
        if S - R >= thr:
            # rakibin aynı andaki kanaati (bir sonraki yarım hamle, hedef açısından)
            opp = next(((p, s) for p, _, t, s, _ in rows[i + 1:i + 2] if not t), None)
            S_opp = 1 - expected(opp[1], opp[0]) if opp else None
            out.append({
                "target": white if tw else black, "opponent": black if tw else white,
                "target_white": tw, "result": h.get("Result"), "R_target": R,
                "date": h.get("Date"), "event": h.get("Event"),
                "ply": ply, "fen": fen, "eval": score_str(sc), "depth": depth,
                "S_target": round(S, 3), "S_opp_view": round(S_opp, 3) if S_opp is not None else None,
                "opp_eval": score_str(opp[1]) if opp else None,
                "plies_total": len(rows) and rows[-1][0],
            })
            break  # oyun başına ilk yanılma anı yeter
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pgn", help="PGN dosyası ya da - (stdin)")
    ap.add_argument("--target", default=r"^Stockfish", help="hedef motor adı (regex)")
    ap.add_argument("--threshold", type=float, default=0.3)
    ap.add_argument("--min-ply", type=int, default=16)
    ap.add_argument("--out", default="-")
    a = ap.parse_args()
    target_re = re.compile(a.target)
    src = io.TextIOWrapper(sys.stdin.buffer, errors="replace") if a.pgn == "-" else open(a.pgn, errors="replace")
    out = sys.stdout if a.out == "-" else open(a.out, "w")
    t0, n_all, n_target, n_cand = time.time(), 0, 0, 0
    while True:
        # Önce sadece başlıkları oku; hedef yoksa hamleleri ayrıştırmadan atla (çok daha hızlı)
        pos_game = chess.pgn.read_game(src, Visitor=_HeaderGate.factory(target_re))
        if pos_game is None:  # dosya sonu
            break
        n_all += 1
        if pos_game is _SKIP:
            continue
        n_target += 1
        for r in mine_game(pos_game, target_re, a.threshold, a.min_ply):
            n_cand += 1
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
        if n_all % 100_000 == 0:
            out.flush()
            print(f"{n_all:,} oyun, {n_target:,} hedef oyun, {n_cand:,} aday, {time.time()-t0:.0f}s",
                  file=sys.stderr, flush=True)
    out.flush()
    print(f"Bitti: {n_all:,} oyun, {n_target:,} hedef oyun, {n_cand:,} aday, {time.time()-t0:.0f}s",
          file=sys.stderr)


_SKIP = object()


class _HeaderGate(chess.pgn.GameBuilder):
    """Başlıklarda hedef motor yoksa oyunun hamlelerini ayrıştırmadan atlar."""

    @classmethod
    def factory(cls, target_re):
        def make():
            v = cls()
            v.target_re = target_re
            v.skip = False
            return v
        return make

    def end_headers(self):
        h = self.game.headers
        if not (self.target_re.search(h.get("White", "")) or self.target_re.search(h.get("Black", ""))):
            self.skip = True
            return chess.pgn.SKIP
        return None

    def result(self):
        return _SKIP if self.skip else self.game


if __name__ == "__main__":
    main()
