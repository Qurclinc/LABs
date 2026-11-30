from typing import List, Optional

from core.ec.elliptic_curve import EllipticCurve
from core.ec.helpers import field_name
from core.ec.point import Point
from core.galois import Galois

# Цветовая палитра Tokyo Night (Storm / Night) — единая для PyQt5 и Matplotlib
TOKYONIGHT = {
    "bg_dark": "#16161e",       # Глубокий фон (поля ввода, область графика)
    "bg": "#1a1b26",            # Основной фон окна и холста
    "bg_panel": "#24283b",      # Поверхность карточек, панелей, вкладок
    "bg_hover": "#292e42",      # Подсветка при наведении и выделении строк
    "border": "#414868",        # Границы виджетов и сетка графика
    "comment": "#565f89",       # Вторичные подписи, неактивные элементы
    "fg_dark": "#a9b1d6",       # Вторичный текст и подписи осей
    "fg": "#c0caf5",            # Основной цвет текста
    "blue": "#7aa2f7",          # Основной акцент / точки кривой E(F)
    "cyan": "#7dcfff",          # Заголовки / информационный акцент
    "purple": "#bb9af7",        # Точка P / вторичный акцент
    "green": "#9ece6a",         # Точка Q / успешная валидация
    "orange": "#ff9e64",        # Результат операций (P + Q, 2P, kP)
    "yellow": "#e0af68",        # Базовая точка G и подгруппа <G>
    "red": "#f7768e",           # Ошибки / сингулярность
    "teal": "#1abc9c",          # Вспомогательные линии (хорда)
}

TN = TOKYONIGHT

# Компактная таблица стилей Qt (QSS) в цветовой гамме Tokyo Night (адаптирована под 1366x768)
TOKYONIGHT_QSS = f"""
QMainWindow, QDialog {{
    background-color: {TN['bg']};
    color: {TN['fg']};
    font-family: "Segoe UI", "Inter", "JetBrains Mono", sans-serif;
    font-size: 12px;
}}

QWidget {{
    color: {TN['fg']};
    background-color: transparent;
}}

QSplitter::handle {{
    background-color: {TN['bg_hover']};
    width: 3px;
    height: 3px;
}}
QSplitter::handle:hover {{
    background-color: {TN['blue']};
}}

QGroupBox {{
    background-color: {TN['bg_panel']};
    border: 1px solid {TN['border']};
    border-radius: 7px;
    margin-top: 11px;
    padding: 8px 8px 8px 8px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 5px;
    color: {TN['blue']};
    background-color: {TN['bg_panel']};
}}

QTabWidget::pane {{
    border: 1px solid {TN['border']};
    border-radius: 7px;
    background-color: {TN['bg']};
    top: -1px;
}}
QTabBar::tab {{
    background-color: {TN['bg_dark']};
    color: {TN['fg_dark']};
    border: 1px solid {TN['border']};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 5px 12px;
    margin-right: 3px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background-color: {TN['bg_panel']};
    color: {TN['cyan']};
    border-bottom: 2px solid {TN['blue']};
}}
QTabBar::tab:hover:!selected {{
    background-color: {TN['bg_hover']};
    color: {TN['fg']};
}}

QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background-color: {TN['bg_dark']};
    color: {TN['fg']};
    border: 1px solid {TN['border']};
    border-radius: 5px;
    padding: 4px 7px;
    selection-background-color: {TN['blue']};
    selection-color: {TN['bg_dark']};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border: 1px solid {TN['blue']};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background-color: {TN['bg_panel']};
    color: {TN['fg']};
    border: 1px solid {TN['blue']};
    selection-background-color: {TN['bg_hover']};
    selection-color: {TN['cyan']};
}}

QPushButton {{
    background-color: {TN['bg_hover']};
    color: {TN['fg']};
    border: 1px solid {TN['border']};
    border-radius: 5px;
    padding: 5px 11px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {TN['border']};
    border-color: {TN['blue']};
    color: #ffffff;
}}
QPushButton:pressed {{
    background-color: {TN['bg_dark']};
}}
QPushButton:disabled {{
    background-color: {TN['bg_dark']};
    color: {TN['comment']};
    border-color: {TN['bg_hover']};
}}

QPushButton[role="primary"] {{
    background-color: {TN['blue']};
    color: {TN['bg_dark']};
    border: none;
}}
QPushButton[role="primary"]:hover {{
    background-color: {TN['cyan']};
    color: {TN['bg_dark']};
}}
QPushButton[role="accent"] {{
    background-color: {TN['purple']};
    color: {TN['bg_dark']};
    border: none;
}}
QPushButton[role="accent"]:hover {{
    background-color: #c8aff9;
    color: {TN['bg_dark']};
}}
QPushButton[role="success"] {{
    background-color: {TN['green']};
    color: {TN['bg_dark']};
    border: none;
}}
QPushButton[role="success"]:hover {{
    background-color: #b5e084;
    color: {TN['bg_dark']};
}}
QPushButton[role="warning"] {{
    background-color: {TN['orange']};
    color: {TN['bg_dark']};
    border: none;
}}

QCheckBox {{
    spacing: 6px;
    color: {TN['fg']};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {TN['border']};
    background-color: {TN['bg_dark']};
}}
QCheckBox::indicator:checked {{
    background-color: {TN['blue']};
    border-color: {TN['blue']};
}}

QTableWidget {{
    background-color: {TN['bg_dark']};
    alternate-background-color: {TN['bg']};
    color: {TN['fg']};
    gridline-color: {TN['bg_hover']};
    border: 1px solid {TN['border']};
    border-radius: 5px;
    selection-background-color: {TN['bg_hover']};
    selection-color: {TN['cyan']};
}}
QHeaderView::section {{
    background-color: {TN['bg_panel']};
    color: {TN['blue']};
    padding: 4px 6px;
    border: none;
    border-bottom: 1px solid {TN['border']};
    border-right: 1px solid {TN['bg_hover']};
    font-weight: 600;
}}

QScrollBar:vertical, QScrollBar:horizontal {{
    background-color: {TN['bg_dark']};
    width: 9px;
    height: 9px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background-color: {TN['border']};
    border-radius: 4px;
    min-height: 22px;
}}
QScrollBar::handle:hover {{
    background-color: {TN['blue']};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0px;
    height: 0px;
}}

QStatusBar {{
    background-color: {TN['bg_dark']};
    color: {TN['fg_dark']};
    border-top: 1px solid {TN['border']};
    font-size: 11.5px;
}}
QToolTip {{
    background-color: {TN['bg_panel']};
    color: {TN['fg']};
    border: 1px solid {TN['blue']};
    padding: 4px 7px;
    border-radius: 4px;
}}
"""


def apply_matplotlib_tokyonight(fig, ax) -> None:
    """Применяет цветовую схему Tokyo Night к фигуре и осям Matplotlib."""
    fig.patch.set_facecolor(TN["bg"])
    ax.set_facecolor(TN["bg_dark"])

    for spine in ax.spines.values():
        spine.set_color(TN["border"])
        spine.set_linewidth(1.1)

    ax.tick_params(colors=TN["fg_dark"], labelsize=8.5, which="both")
    ax.xaxis.label.set_color(TN["fg"])
    ax.yaxis.label.set_color(TN["fg"])
    ax.title.set_color(TN["cyan"])

    ax.grid(True, linestyle="--", linewidth=0.6, color=TN["border"], alpha=0.45)
    ax.set_axisbelow(True)


def plot_elliptic_curve_on_axes(
    fig,
    ax,
    curve: EllipticCurve,
    points: List[Point],
    point_p: Optional[Point] = None,
    point_q: Optional[Point] = None,
    point_r: Optional[Point] = None,
    base_point: Optional[Point] = None,
    subgroup_points: Optional[List[Point]] = None,
    show_geometry: bool = True,
    operation_label: str = "R",
) -> None:
    """Отрисовывает группу точек эллиптической кривой E(F) в декартовой системе координат
    в палитре Tokyo Night.
    """
    ax.clear()
    apply_matplotlib_tokyonight(fig, ax)

    fname = field_name(curve.field)
    affine_points = [pt for pt in points if not pt.is_infinity]
    xs = [int(pt.x) for pt in affine_points]
    ys = [int(pt.y) for pt in affine_points]

    n_pts = len(affine_points)
    if n_pts <= 40:
        base_size = 64
    elif n_pts <= 150:
        base_size = 38
    elif n_pts <= 500:
        base_size = 22
    else:
        base_size = 11

    if xs:
        ax.scatter(
            xs, ys,
            s=base_size,
            color=TN["blue"],
            edgecolors=TN["bg_dark"],
            linewidths=0.6,
            alpha=0.88,
            zorder=3,
            label=f"Точки E({fname}) [{len(points)} с O]",
        )

    if subgroup_points:
        sg_aff = [pt for pt in subgroup_points if not pt.is_infinity]
        if sg_aff:
            ax.scatter(
                [int(pt.x) for pt in sg_aff],
                [int(pt.y) for pt in sg_aff],
                s=base_size * 1.45,
                facecolors="none",
                edgecolors=TN["yellow"],
                linewidths=1.4,
                zorder=4,
                label=f"Подгруппа ⟨G⟩ (порядок {len(subgroup_points)})",
            )

    if show_geometry and point_r is not None and not point_r.is_infinity:
        neg_r = -point_r
        if not neg_r.is_infinity:
            rx, ry = int(point_r.x), int(point_r.y)
            nx, ny = int(neg_r.x), int(neg_r.y)
            if (rx, ry) != (nx, ny):
                ax.plot(
                    [nx, rx], [ny, ry],
                    linestyle=":", linewidth=1.5, color=TN["orange"], alpha=0.75, zorder=4,
                )
            if (
                point_p is not None and not point_p.is_infinity
                and point_q is not None and not point_q.is_infinity
            ):
                px, py = int(point_p.x), int(point_p.y)
                qx, qy = int(point_q.x), int(point_q.y)
                ax.plot(
                    [px, qx], [py, qy],
                    linestyle="--", linewidth=1.3, color=TN["teal"], alpha=0.75, zorder=4,
                )

    if base_point is not None and not base_point.is_infinity:
        ax.scatter(
            [int(base_point.x)], [int(base_point.y)],
            s=max(150, base_size * 2.8), marker="*",
            color=TN["yellow"], edgecolors=TN["bg_dark"], linewidths=0.9, zorder=6,
            label=f"Базовая G {base_point.short_str()}",
        )

    if point_p is not None and not point_p.is_infinity:
        ax.scatter(
            [int(point_p.x)], [int(point_p.y)],
            s=max(100, base_size * 2.0), marker="D",
            color=TN["purple"], edgecolors=TN["fg"], linewidths=1.0, zorder=7,
            label=f"P {point_p.short_str()}",
        )

    if point_q is not None and not point_q.is_infinity:
        ax.scatter(
            [int(point_q.x)], [int(point_q.y)],
            s=max(95, base_size * 1.9), marker="s",
            color=TN["green"], edgecolors=TN["fg"], linewidths=1.0, zorder=7,
            label=f"Q {point_q.short_str()}",
        )

    if point_r is not None and not point_r.is_infinity:
        ax.scatter(
            [int(point_r.x)], [int(point_r.y)],
            s=max(120, base_size * 2.3), marker="o",
            color=TN["orange"], edgecolors=TN["fg"], linewidths=1.3, zorder=8,
            label=f"{operation_label} {point_r.short_str()}",
        )

    q = curve.q
    margin = max(0.7, q * 0.04)
    ax.set_xlim(-margin, q - 1 + margin)
    ax.set_ylim(-margin, q - 1 + margin)

    if isinstance(curve.field, Galois):
        ax.set_xlabel(f"x ∈ {fname} (p-ичный индекс элемента)", fontsize=9.5, labelpad=5)
        ax.set_ylabel(f"y ∈ {fname} (p-ичный индекс элемента)", fontsize=9.5, labelpad=5)
        if q <= 16:
            ticks = list(range(q))
            labels = [curve.field.to_polynominal(curve.field.int_to_poly(i)) for i in ticks]
            ax.set_xticks(ticks)
            ax.set_xticklabels(labels, rotation=36, ha="right", fontsize=8)
            ax.set_yticks(ticks)
            ax.set_yticklabels(labels, fontsize=8)
    else:
        ax.set_xlabel(f"x ∈ {fname}", fontsize=9.5, labelpad=5)
        ax.set_ylabel(f"y ∈ {fname}", fontsize=9.5, labelpad=5)
        if q <= 25:
            ax.set_xticks(range(q))
            ax.set_yticks(range(q))

    subtitle = f"f(x) = {curve.field.irreducable}" if isinstance(curve.field, Galois) else f"mod {curve.p}"
    ax.set_title(
        f"{curve.equation_str()}  над {fname}  ({subtitle})",
        fontsize=11, fontweight="bold", pad=8,
    )

    handles, _ = ax.get_legend_handles_labels()
    if handles:
        leg = ax.legend(
            loc="upper right",
            frameon=True,
            facecolor=TN["bg_panel"],
            edgecolor=TN["border"],
            fontsize=8.5,
            framealpha=0.92,
        )
        for text in leg.get_texts():
            text.set_color(TN["fg"])

    fig.tight_layout()
