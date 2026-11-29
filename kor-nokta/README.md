# Kör Nokta — Stockfish neyi anlamıyor?

"Anlayan motor" projesinin ilk adımı. Amaç, Stockfish'in **hesapla değil anlayışla**
yanıldığı pozisyonları veriyle bulmak.

## Nasıl çalışır?

1. **Aşama A:** Stockfish kendine karşı hızlı oynar ve her hamlede kanaatini
   (kazanma / beraberlik / kaybetme olasılığı) kaydeder.
2. Kanaati 16 yarım hamle içinde ciddi biçimde değişen anlar **aday** olur.
3. **Aşama B:** Her aday için:
   - aynı pozisyon çok daha derin aranır (**derin**),
   - güçlü ayarla oyun ilerletilir ve hattın sonu değerlendirilir (**gerçek**).
4. Sınıflandırma:
   - derin arama gerçeği bulursa → **ufuk hatası** (daha çok hesap çözüyor),
   - derin arama da yanılırsa → **kavramsal kör nokta** (asıl hedefimiz).
5. Kavramsal kör noktalar pozisyon tipine göre etiketlenir: kale adayı, feda/telafi,
   kilitli yapı, karşı renk fil, oyun sonu, geçer piyon.

## Kurulum

```bash
python3 -m venv .venv && .venv/bin/pip install chess
```

Stockfish yolu `SF_PATH` ortam değişkeniyle verilir (varsayılan `/home/user/engines/stockfish`).

## Kullanım

```bash
.venv/bin/python scanner.py --games 60 --workers 4 --out results/run1
```

```bash
.venv/bin/python report.py results/run1
```

Daha fazla oyun ve daha yüksek `--deep-nodes` değeri daha güvenilir sonuç verir.

## Bilinen sınırlamalar

- "Gerçek" de Stockfish'in kendi değerlendirmesi; sadece daha ileri bir noktada
  ve daha güçlü ayarla yapılıyor. Kesin doğru değil, daha iyi bir tahmin.
- Doğrulama hattındaki bir hata da yanlış pozitife yol açabilir.
- Kategoriler basit kurallarla atanıyor. İleride öğrenilen kavramlarla değiştirilecek.
