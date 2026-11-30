import os
import sys
from pathlib import Path

# Фиксируем рабочую директорию на корне проекта, чтобы ./tables и ./out всегда находились
os.chdir(Path(__file__).resolve().parent)

from core.ec.elliptic_curve import EllipticCurve
from core.finite import Finite
from core.galois import Galois


def run_cli_demo() -> None:
    """Консольная проверка ядра без запуска GUI (`python main.py --cli`)."""
    print("=== Демонстрация ядра эллиптических кривых ===")

    gf29 = Finite(29)
    e29 = EllipticCurve(gf29, a=7, b=27)
    pts29 = e29.generate_points()
    g29 = e29.point(5, 19)
    print(f"\n1) {e29}")
    print(f"   Δ = {e29.discriminant()}, j = {e29.j_invariant()}, N_E = {len(pts29)}, Хассе = {e29.hasse_bounds()}")
    print(f"   G = {g29.short_str()}, ord(G) = {g29.get_order()}, 3G = {(3 * g29).short_str()}, 5G = {(5 * g29).short_str()}")

    gf16 = Galois(16)
    e16 = EllipticCurve(gf16, a2="1", a6="1", supersingular=False)
    bp16 = e16.find_base_point()
    print(f"\n2) {e16}")
    print(f"   N_E = {bp16['group_order']}, базовая точка G = {bp16['base_point'].short_str()} (порядок {bp16['order']}, h = {bp16['cofactor']})")

    gf27 = Galois(27)
    crypto27 = EllipticCurve.generate_crypto_curve(gf27, max_cofactor=4)
    print(f"\n3) Криптографическая кривая над GF(3^3): {crypto27['curve'].equation_str()}")
    print(f"   N_E = {crypto27['group_order']}, G = {crypto27['base_point'].short_str()}, q = {crypto27['base_order']}, h = {crypto27['cofactor']}")


def main() -> None:
    """Точка входа: запуск графического приложения PyQt5 в гамме Tokyo Night."""
    if "--cli" in sys.argv:
        run_cli_demo()
        return

    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
