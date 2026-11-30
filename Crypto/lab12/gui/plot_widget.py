from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure

from constants import OUTPUT_DIR
from core.ec.elliptic_curve import EllipticCurve
from core.ec.point import Point
from core.galois import Galois
from .theme import TOKYONIGHT as TN, apply_matplotlib_tokyonight, plot_elliptic_curve_on_axes


class TokyoNightToolbar(NavigationToolbar):
    """Панель навигации Matplotlib в гамме Tokyo Night."""

    def __init__(self, canvas, parent=None):
        super().__init__(canvas, parent)
        self.setStyleSheet(
            f"""
            QToolBar {{
                background-color: {TN['bg_panel']};
                border: 1px solid {TN['border']};
                border-radius: 5px;
                spacing: 3px;
                padding: 1px 5px;
            }}
            QToolButton {{
                background-color: {TN['bg_hover']};
                color: {TN['fg']};
                border: 1px solid {TN['border']};
                border-radius: 4px;
                padding: 2px;
            }}
            QToolButton:hover {{
                border-color: {TN['blue']};
                background-color: {TN['border']};
            }}
            QToolButton:checked {{
                background-color: {TN['blue']};
                color: {TN['bg_dark']};
            }}
            """
        )


class CurvePlotWidget(QWidget):
    """Встраиваемый PyQt5-виджет интерактивной визуализации группы точек E(F)
    в прямоугольной декартовой системе координат (в гамме Tokyo Night).
    """

    point_selected = pyqtSignal(object, str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self._curve: Optional[EllipticCurve] = None
        self._points: List[Point] = []
        self._coord_map: Dict[Tuple[int, int], Point] = {}
        self._hover_annot = None

        # Компактные пропорции холста под разрешение 1366x768
        self.figure = Figure(figsize=(8.0, 4.6), dpi=96, facecolor=TN["bg"])
        self.ax = self.figure.add_subplot(111)
        apply_matplotlib_tokyonight(self.figure, self.ax)
        self.canvas = FigureCanvas(self.figure)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 2)
        top_bar.setSpacing(6)

        self.toolbar = TokyoNightToolbar(self.canvas, self)
        top_bar.addWidget(self.toolbar, stretch=1)

        self.hint_label = QLabel("ЛКМ — выбрать P  |  ПКМ — выбрать Q")
        self.hint_label.setStyleSheet(f"color: {TN['comment']}; font-size: 11px; padding: 0 6px;")
        top_bar.addWidget(self.hint_label)

        self.btn_save_png = QPushButton("Сохранить PNG")
        self.btn_save_png.setCursor(Qt.PointingHandCursor)
        self.btn_save_png.clicked.connect(self.save_plot_png)
        top_bar.addWidget(self.btn_save_png)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(top_bar)
        layout.addWidget(self.canvas, stretch=1)

        self.canvas.mpl_connect("button_press_event", self._on_click)
        self.canvas.mpl_connect("motion_notify_event", self._on_hover)

        self.show_placeholder("Задайте параметры поля и кривой на вкладке «Поле и кривая».")

    def show_placeholder(self, message: str) -> None:
        self._coord_map.clear()
        self.ax.clear()
        apply_matplotlib_tokyonight(self.figure, self.ax)
        self.ax.text(
            0.5, 0.5, message,
            transform=self.ax.transAxes,
            ha="center", va="center",
            color=TN["fg_dark"], fontsize=10.5, wrap=True,
            bbox=dict(
                boxstyle="round,pad=0.7",
                facecolor=TN["bg_panel"],
                edgecolor=TN["border"],
                linewidth=1.1,
            ),
        )
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.canvas.draw_idle()

    def update_plot(
        self,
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
        self._curve = curve
        self._points = points
        self._coord_map = {
            (int(pt.x), int(pt.y)): pt for pt in points if not pt.is_infinity
        }

        plot_elliptic_curve_on_axes(
            self.figure,
            self.ax,
            curve=curve,
            points=points,
            point_p=point_p,
            point_q=point_q,
            point_r=point_r,
            base_point=base_point,
            subgroup_points=subgroup_points,
            show_geometry=show_geometry,
            operation_label=operation_label,
        )

        self._hover_annot = self.ax.annotate(
            "",
            xy=(0, 0),
            xytext=(12, 12),
            textcoords="offset points",
            color=TN["fg"],
            fontsize=8.5,
            bbox=dict(
                boxstyle="round,pad=0.4",
                facecolor=TN["bg_panel"],
                edgecolor=TN["blue"],
                linewidth=1.1,
            ),
            arrowprops=dict(arrowstyle="->", color=TN["blue"], lw=1.0),
            zorder=15,
        )
        self._hover_annot.set_visible(False)
        self.canvas.draw_idle()

    def _find_nearest_point(self, xdata: float, ydata: float) -> Optional[Point]:
        if not self._coord_map or self._curve is None:
            return None
        threshold = max(0.45, self._curve.q * 0.025)
        best_pt: Optional[Point] = None
        best_dist = threshold
        for (px, py), pt in self._coord_map.items():
            dist = ((px - xdata) ** 2 + (py - ydata) ** 2) ** 0.5
            if dist <= best_dist:
                best_dist = dist
                best_pt = pt
        return best_pt

    def _on_click(self, event) -> None:
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return
        if self.toolbar.mode:
            return
        pt = self._find_nearest_point(event.xdata, event.ydata)
        if pt is None:
            return
        if event.button == 1:
            self.point_selected.emit(pt, "P")
        elif event.button == 3:
            self.point_selected.emit(pt, "Q")

    def _on_hover(self, event) -> None:
        if self._hover_annot is None:
            return
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            if self._hover_annot.get_visible():
                self._hover_annot.set_visible(False)
                self.canvas.draw_idle()
            return
        pt = self._find_nearest_point(event.xdata, event.ydata)
        if pt is None:
            if self._hover_annot.get_visible():
                self._hover_annot.set_visible(False)
                self.canvas.draw_idle()
            return

        ix, iy = int(pt.x), int(pt.y)
        self._hover_annot.xy = (ix, iy)
        if self._curve is not None and isinstance(self._curve.field, Galois):
            text = f"({pt.x}; {pt.y})\nиндекс: ({ix}, {iy})"
        else:
            text = f"({pt.x}; {pt.y})"
        self._hover_annot.set_text(text)
        self._hover_annot.set_visible(True)
        self.canvas.draw_idle()

    def save_plot_png(self) -> Optional[Path]:
        if self._curve is None:
            return None
        fname = f"ec_GF{self._curve.p}^{self._curve.m}_q{self._curve.q}.png"
        out_path = OUTPUT_DIR / fname
        self.figure.savefig(out_path, dpi=180, facecolor=TN["bg"])
        self.hint_label.setText(f"Сохранено: out/{fname}")
        return out_path
