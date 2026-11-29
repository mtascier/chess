# Chess — "anlayan" satranç motoru projesi

Amaç: Stockfish'i hesap gücüyle değil, **pozisyonun mantığını anlayarak** zorlayan bir motor.

## Klasörler

- `kor-nokta/` — Stockfish'in kör nokta tarayıcısı. Stockfish'in uzun düşünmesine rağmen
  yanıldığı (kavramsal) pozisyonları bulur ve kategorilere ayırır. Ayrıntılar klasördeki README'de.
- `engine/` — (yakında) Rust ile motorun kendisi.

## Yol haritası

1. Kör noktaları veriyle bulmak (kendi oyunlarımız + CCRL arşivi).
2. Desenleri doğrulamak (kale, karşı renk fil oyun sonları, kilitli yapılar...).
3. Rust ile temel motor (UCI, alpha-beta, NNUE).
4. Bulunan kavramları motorun değerlendirmesine ve aramasına eklemek.
