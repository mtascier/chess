"""Pozisyon özellikleri: bir pozisyonun "ne tür" bir pozisyon olduğunu tarif eder.

Bu özellikler kör noktaları kategorilere ayırmak için kullanılır
(kilitli yapı, kale adayı, feda, karşı renk fil vb.).
"""
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def material(board: chess.Board, color: bool) -> int:
    return sum(len(board.pieces(p, color)) * v for p, v in VALUES.items())


def material_balance(board: chess.Board) -> int:
    """Beyaz açısından materyal farkı (piyon birimi)."""
    return material(board, chess.WHITE) - material(board, chess.BLACK)


def locked_pawns(board: chess.Board) -> int:
    """Önü karşı piyonla tıkalı beyaz piyon sayısı (= kilitli piyon çifti)."""
    n = 0
    for sq in board.pieces(chess.PAWN, chess.WHITE):
        front = sq + 8
        if front < 64 and board.piece_at(front) == chess.Piece(chess.PAWN, chess.BLACK):
            n += 1
    return n


def passed_pawns(board: chess.Board, color: bool) -> int:
    n = 0
    enemy = board.pieces(chess.PAWN, not color)
    for sq in board.pieces(chess.PAWN, color):
        f, r = chess.square_file(sq), chess.square_rank(sq)
        blocked = False
        for e in enemy:
            ef, er = chess.square_file(e), chess.square_rank(e)
            if abs(ef - f) <= 1 and ((er > r) if color == chess.WHITE else (er < r)):
                blocked = True
                break
        n += not blocked
    return n


def opposite_bishops(board: chess.Board) -> bool:
    wb, bb = board.pieces(chess.BISHOP, chess.WHITE), board.pieces(chess.BISHOP, chess.BLACK)
    if len(wb) != 1 or len(bb) != 1:
        return False
    w, b = next(iter(wb)), next(iter(bb))
    return (chess.square_file(w) + chess.square_rank(w)) % 2 != (chess.square_file(b) + chess.square_rank(b)) % 2


def non_pawn_material(board: chess.Board) -> int:
    return sum(len(board.pieces(p, c)) * VALUES[p]
               for p in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
               for c in (chess.WHITE, chess.BLACK))


def describe(board: chess.Board) -> dict:
    return {
        "material": material_balance(board),
        "locked_pawns": locked_pawns(board),
        "passed_w": passed_pawns(board, chess.WHITE),
        "passed_b": passed_pawns(board, chess.BLACK),
        "opposite_bishops": opposite_bishops(board),
        "non_pawn_material": non_pawn_material(board),
        "pieces": len(board.piece_map()),
    }


def categorize(feat: dict, e_engine: float, e_truth: float) -> list[str]:
    """Kör noktayı kavramsal kategorilere ayırır.

    e_engine: motorun o anki beklenen skoru (beyaz açısından, 0..1)
    e_truth : gerçeğe yakın beklenen skor (sonradan görülen)
    """
    cats = []
    mat = feat["material"]
    # Motor bir tarafı kazanıyor sanıyor, gerçek beraberlik -> kale (fortress) adayı
    if abs(e_engine - 0.5) > 0.2 and abs(e_truth - 0.5) < 0.12:
        side_ahead_mat = (mat >= 2 and e_engine > 0.5) or (mat <= -2 and e_engine < 0.5)
        cats.append("kale-adayi" if side_ahead_mat else "abartilmis-avantaj")
    # Materyalce geride olan taraf aslında daha iyi -> feda/telafi anlaşılmamış
    if (mat <= -2 and e_truth > e_engine + 0.2) or (mat >= 2 and e_truth < e_engine - 0.2):
        cats.append("feda-telafi")
    if feat["locked_pawns"] >= 3:
        cats.append("kilitli-yapi")
    if feat["opposite_bishops"]:
        cats.append("karsi-renk-fil")
    if feat["non_pawn_material"] <= 26:
        cats.append("oyun-sonu")
    if feat["passed_w"] + feat["passed_b"] >= 2:
        cats.append("gecer-piyon")
    if not cats:
        cats.append("diger")
    return cats
