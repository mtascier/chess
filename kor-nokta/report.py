"""blindspots.jsonl -> tek dosyalık HTML rapor."""
import argparse
import html
import json
from collections import Counter

import chess
import chess.svg

CAT_TR = {
    "kale-adayi": "Kale (fortress) adayı",
    "abartilmis-avantaj": "Abartılmış avantaj",
    "feda-telafi": "Feda / telafi",
    "kilitli-yapi": "Kilitli piyon yapısı",
    "karsi-renk-fil": "Karşı renk fil",
    "oyun-sonu": "Oyun sonu",
    "gecer-piyon": "Geçer piyon",
    "diger": "Diğer",
}
KIND_TR = {"kavramsal": "Kavramsal kör nokta", "ufuk": "Ufuk (hesap) hatası", "yanlis-alarm": "Yanlış alarm"}


def pct(e):
    return f"{e * 100:.0f}%"


def spark(tl, start, mark, horizon, w=260, h=56):
    if not tl:
        return ""
    n = len(tl)
    xs = [i * (w - 8) / max(1, n - 1) + 4 for i in range(n)]
    ys = [h - 4 - v * (h - 8) for v in tl]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    mi = mark - start
    mx = xs[mi] if 0 <= mi < n else None
    hi = mi + horizon
    hx = xs[hi] if 0 <= hi < n else xs[-1]
    mid = h - 4 - 0.5 * (h - 8)
    out = [f'<svg viewBox="0 0 {w} {h}" class="spark" role="img" aria-label="Değerlendirme zaman çizelgesi">',
           f'<line x1="4" x2="{w-4}" y1="{mid}" y2="{mid}" class="mid"/>']
    if mx is not None:
        out.append(f'<rect x="{mx:.1f}" y="2" width="{max(1, hx - mx):.1f}" height="{h-4}" class="win"/>')
        out.append(f'<line x1="{mx:.1f}" x2="{mx:.1f}" y1="2" y2="{h-2}" class="mark"/>')
    out.append(f'<polyline points="{pts}" class="line"/></svg>')
    return "".join(out)


def bar(label, e, cls):
    return (f'<div class="bar"><span class="bl">{label}</span>'
            f'<span class="track"><span class="fill {cls}" style="width:{e*100:.1f}%"></span>'
            f'<span class="half"></span></span><span class="bv">{pct(e)}</span></div>')


def pv_san(r):
    """Eski çıktılarda ilk hamle SAN, gerisi UCI olabilir; hepsini SAN'a çevir."""
    b = chess.Board(r["fen"])
    moves = []
    for i, tok in enumerate(r["deep_pv"]):
        try:
            mv = b.parse_san(tok) if i == 0 or not tok[:1].islower() or len(tok) not in (4, 5) else chess.Move.from_uci(tok)
            if mv not in b.legal_moves:
                mv = b.parse_san(tok)
        except ValueError:
            return " ".join(r["deep_pv"])
        moves.append(mv)
        b.push(mv)
    return chess.Board(r["fen"]).variation_san(moves)


def card(r, horizon):
    board = chess.Board(r["fen"])
    svg = chess.svg.board(board, size=280, flipped=board.turn == chess.BLACK,
                          colors={"square light": "#e9e3d5", "square dark": "#9c8f78"})
    chips = "".join(f'<span class="chip">{CAT_TR.get(c, c)}</span>' for c in r["categories"])
    turn = "Beyaz" if board.turn == chess.WHITE else "Siyah"
    move_no = board.fullmove_number
    link = "https://lichess.org/analysis/" + r["fen"].replace(" ", "_")
    err = abs(r["E_deep"] - r["E_truth"])
    f = r["features"]
    return f"""
<article class="card {r['kind']}">
  <div class="board">{svg}</div>
  <div class="info">
    <div class="kind">{KIND_TR[r['kind']]}<span class="err">derin hata {err*100:.0f} puan</span></div>
    <div class="meta">Oyun {r['game']} · {move_no}. hamle · sıra {turn}de · materyal {f['material']:+d}</div>
    <div class="chips">{chips}</div>
    {bar("Hızlı", r["E_fast"], "fast")}
    {bar("Derin", r["E_deep"], "deep")}
    {bar("Gerçek", r["E_truth"], "truth")}
    {spark(r["timeline"], r["timeline_start"], r["ply"], horizon)}
    <div class="line"><b>Derin aramanın planı:</b> {html.escape(pv_san(r))}</div>
    {('<div class="line"><b>Doğrulama hattı boyunca değerlendirme:</b></div>' + spark(r["verify_evals"], 0, -1, 0)) if r.get("verify_evals") else ""}
    <div class="line"><b>Doğrulama hattı:</b> {html.escape(" ".join(r["verify_line"]))}</div>
    <div class="fen"><code>{html.escape(r["fen"])}</code> <a href="{link}" target="_blank" rel="noopener">Lichess'te aç ↗</a></div>
  </div>
</article>"""


CSS = """
:root{--bg:#f7f5f0;--card:#fff;--ink:#1d1b18;--mute:#6b665d;--line:#e3ded3;
--fast:#b9b1a2;--deep:#3d6fb6;--truth:#c2662d;--concept:#8a3ffc;--horizon:#2f8f6b;--chip:#efeae0}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#16150f;--card:#211f19;--ink:#ece8df;
--mute:#a39d90;--line:#36332b;--fast:#6d675c;--deep:#6f9be0;--truth:#e58b52;--concept:#b48cff;--horizon:#5cc39a;--chip:#2c2a23}}
:root[data-theme="dark"]{--bg:#16150f;--card:#211f19;--ink:#ece8df;--mute:#a39d90;--line:#36332b;--fast:#6d675c;
--deep:#6f9be0;--truth:#e58b52;--concept:#b48cff;--horizon:#5cc39a;--chip:#2c2a23}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1060px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 12px}
.sub{color:var(--mute);margin:0 0 24px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.stat b{display:block;font-size:26px;font-variant-numeric:tabular-nums}.stat span{color:var(--mute);font-size:13px}
.stat.c b{color:var(--concept)}.stat.h b{color:var(--horizon)}
.cats{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.crow{display:grid;grid-template-columns:180px 1fr 60px;gap:10px;align-items:center;margin:6px 0;font-size:14px}
.ctrack{height:12px;background:var(--chip);border-radius:6px;display:flex;overflow:hidden}
.ctrack i{display:block;height:100%}.ctrack .k{background:var(--concept)}.ctrack .u{background:var(--horizon)}
.legend{font-size:13px;color:var(--mute);margin-top:8px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 12px}
.explain{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;color:var(--ink)}
.explain p{margin:6px 0}
.card{display:grid;grid-template-columns:280px 1fr;gap:20px;background:var(--card);border:1px solid var(--line);
border-left:4px solid var(--horizon);border-radius:10px;padding:16px;margin:14px 0}
.card.kavramsal{border-left-color:var(--concept)}
.board svg{width:100%;height:auto;display:block;border-radius:4px}
.kind{font-weight:600;font-size:16px;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
.kavramsal .kind{color:var(--concept)}.ufuk .kind{color:var(--horizon)}
.err{color:var(--mute);font-weight:400;font-size:13px}
.meta{color:var(--mute);font-size:13px;margin:2px 0 8px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
.chip{background:var(--chip);border-radius:999px;padding:2px 10px;font-size:12px}
.bar{display:grid;grid-template-columns:56px 1fr 44px;gap:8px;align-items:center;font-size:13px;margin:3px 0}
.track{position:relative;height:10px;background:var(--chip);border-radius:5px;overflow:hidden}
.fill{position:absolute;inset:0 auto 0 0;border-radius:5px}.fill.fast{background:var(--fast)}
.fill.deep{background:var(--deep)}.fill.truth{background:var(--truth)}
.half{position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--mute);opacity:.6}
.bv{text-align:right;font-variant-numeric:tabular-nums}
.spark{width:100%;max-width:420px;height:56px;margin:8px 0 4px;display:block}
.spark .line{fill:none;stroke:var(--deep);stroke-width:2}.spark .mid{stroke:var(--line);stroke-dasharray:3 3}
.spark .win{fill:var(--truth);opacity:.12}.spark .mark{stroke:var(--truth);stroke-width:1.5}
.line{font-size:13px;margin:4px 0;word-break:break-word}
.fen{font-size:12px;color:var(--mute);margin-top:8px;word-break:break-all}.fen a{color:var(--deep)}
code{font-family:ui-monospace,Menlo,monospace}
@media (max-width:680px){.card{grid-template-columns:1fr}.crow{grid-template-columns:120px 1fr 44px}}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", help="results/run1 gibi klasör")
    ap.add_argument("--max-cards", type=int, default=40)
    a = ap.parse_args()
    cfg = json.load(open(f"{a.run}/config.json"))
    rows = [json.loads(l) for l in open(f"{a.run}/blindspots.jsonl")]
    games = [json.loads(l) for l in open(f"{a.run}/games.jsonl")]
    positions = sum(len(g["plies"]) for g in games)
    kinds = Counter(r["kind"] for r in rows)
    real = [r for r in rows if r["kind"] != "yanlis-alarm"]
    real.sort(key=lambda r: (r["kind"] != "kavramsal", -abs(r["E_deep"] - r["E_truth"])))

    cat_k, cat_u = Counter(), Counter()
    for r in real:
        for c in r["categories"]:
            (cat_k if r["kind"] == "kavramsal" else cat_u)[c] += 1
    allc = sorted(set(cat_k) | set(cat_u), key=lambda c: -(cat_k[c] + cat_u[c]))
    mx = max([cat_k[c] + cat_u[c] for c in allc] or [1])
    crow = "".join(
        f'<div class="crow"><span>{CAT_TR.get(c, c)}</span><span class="ctrack">'
        f'<i class="k" style="width:{cat_k[c]/mx*100:.1f}%"></i><i class="u" style="width:{cat_u[c]/mx*100:.1f}%"></i>'
        f'</span><span>{cat_k[c]} / {cat_u[c]}</span></div>' for c in allc)

    cards = "".join(card(r, cfg["horizon"]) for r in real[: a.max_cards])
    out = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Stockfish Kör Noktaları</title>
<style>{CSS}</style></head><body><main>
<h1>Stockfish kör nokta taraması</h1>
<p class="sub">{len(games)} kendi-kendine oyun · {positions:,} pozisyon · hızlı {cfg['fast_nodes']:,} node,
derin {cfg['deep_nodes']:,} node, doğrulama {cfg['verify_nodes']:,} node/hamle, ufuk {cfg['horizon']} yarım hamle</p>
<div class="stats">
 <div class="stat"><b>{len(rows)}</b><span>aday an (değerlendirme sonradan değişti)</span></div>
 <div class="stat c"><b>{kinds['kavramsal']}</b><span>kavramsal kör nokta: derin arama da yanıldı</span></div>
 <div class="stat h"><b>{kinds['ufuk']}</b><span>ufuk hatası: derin arama düzeltti</span></div>
 <div class="stat"><b>{kinds['yanlis-alarm']}</b><span>yanlış alarm: hızlı oyunun hatası</span></div>
</div>
<h2>Nasıl okunur?</h2>
<div class="explain">
<p>Çubuklar beyaz açısından <b>beklenen skoru</b> gösterir: %0 siyah kazanır, %50 berabere, %100 beyaz kazanır.</p>
<p><b>Hızlı</b>: oyunu oynayan az hesaplı Stockfish'in o anki kanaati. <b>Derin</b>: aynı pozisyonda çok daha uzun düşünen Stockfish.
<b>Gerçek</b>: güçlü ayarla oyun {cfg['horizon']} yarım hamle ilerletilince ortaya çıkan durum.</p>
<p><b>Kavramsal kör nokta</b> = derin arama bile gerçeği göremedi. Daha çok hesap çözmüyor; pozisyonun <i>mantığı</i> anlaşılmamış. Hedeflediğimiz alan bu.</p>
</div>
<h2>Kategoriler</h2>
<div class="cats">{crow or '<p>Henüz veri yok.</p>'}
<div class="legend"><i style="background:var(--concept)"></i>kavramsal<i style="background:var(--horizon)"></i>ufuk</div></div>
<h2>Bulunan pozisyonlar</h2>
{cards or '<p>Gerçek kör nokta bulunamadı.</p>'}
</main></body></html>"""
    path = f"{a.run}/report.html"
    open(path, "w").write(out)
    print(path)


if __name__ == "__main__":
    main()
