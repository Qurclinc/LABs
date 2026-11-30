from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.ec.elliptic_curve import CURVE_PRESETS, EllipticCurve
from core.ec.helpers import factorize_full, field_name, get_max_degree, is_prime_num
from core.ec.point import Point
from core.finite import Finite
from core.galois import Galois
from core.utils import ALLOWED_PRIMES
from .plot_widget import CurvePlotWidget
from .theme import TOKYONIGHT as TN, TOKYONIGHT_QSS

# Максимальный порядок поля для полного построения графика и таблицы точек
MAX_VISUAL_Q = 2000


class MainWindow(QMainWindow):
    """Главное окно программы для работы с эллиптическими кривыми над GF(p) и GF(p^m).
    Компактная компоновка под экраны 1366×768: график вынесен на отдельную вкладку,
    чтобы все элементы управления и визуализация не теснились на одном экране.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Эллиптические кривые над конечными полями — GF(p) / GF(pᵐ)")
        # Комфортный размер для экрана 1366×768 с учётом панели задач
        self.resize(1120, 670)
        self.setMinimumSize(900, 580)
        self.setStyleSheet(TOKYONIGHT_QSS)

        self.field: Optional[Finite | Galois] = None
        self.curve: Optional[EllipticCurve] = None
        self.points: List[Point] = []
        self.point_p: Optional[Point] = None
        self.point_q: Optional[Point] = None
        self.point_r: Optional[Point] = None
        self.base_point: Optional[Point] = None
        self.subgroup_points: Optional[List[Point]] = None
        self.last_order_info: Optional[Dict[str, Any]] = None
        self.last_op_label: str = "R"

        self._build_ui()
        self._on_field_params_changed()

        # Стартовый пример из методички (GF(29): y² = x³ + 7x + 27)
        self._load_preset_by_name("Методичка ЛР12 — GF(29): y² = x³ + 7x + 27")

    # =========================================================================
    # Построение компактного интерфейса с графиком на отдельной вкладке
    # =========================================================================

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(8, 6, 8, 6)
        root_layout.setSpacing(6)

        # Верхняя компактная шапка: название + текущая активная кривая
        top_row = QHBoxLayout()
        top_row.setContentsMargins(2, 0, 2, 0)
        title_lbl = QLabel("Эллиптические кривые над конечными полями")
        title_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {TN['cyan']};")
        top_row.addWidget(title_lbl)

        top_row.addStretch(1)

        self.lbl_active_badge = QLabel("Кривая не задана")
        self.lbl_active_badge.setStyleSheet(
            f"background-color: {TN['bg_panel']}; color: {TN['yellow']}; "
            f"border: 1px solid {TN['border']}; border-radius: 5px; "
            f"padding: 3px 9px; font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11.5px;"
        )
        top_row.addWidget(self.lbl_active_badge)
        root_layout.addLayout(top_row)

        # Вертикальный сплиттер: сверху основные вкладки, снизу компактный журнал вычислений
        v_splitter = QSplitter(Qt.Vertical)
        root_layout.addWidget(v_splitter, stretch=1)

        self.tabs = QTabWidget()
        self.tab_field_idx = self.tabs.addTab(self._build_tab_field_curve(), "1. Поле и кривая")
        self.tab_plot_idx = self.tabs.addTab(self._build_tab_plot(), "2. График E(F)")
        self.tab_ops_idx = self.tabs.addTab(self._build_tab_operations(), "3. Операции")
        self.tab_order_idx = self.tabs.addTab(self._build_tab_order_base(), "4. Порядок и G")
        self.tab_crypto_idx = self.tabs.addTab(self._build_tab_crypto(), "5. Криптография")
        v_splitter.addWidget(self.tabs)

        # Общий компактный журнал вычислений внизу
        log_group = QGroupBox("Журнал вычислений")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(6, 10, 6, 5)
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(72)
        self.log_box.setMaximumHeight(130)
        self.log_box.setStyleSheet(
            f"font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11px; "
            f"color: {TN['fg']}; background-color: {TN['bg_dark']};"
        )
        log_layout.addWidget(self.log_box)
        v_splitter.addWidget(log_group)

        v_splitter.setStretchFactor(0, 5)
        v_splitter.setStretchFactor(1, 1)

        self.statusBar().showMessage("Готово к работе")

    def _build_tab_field_curve(self) -> QWidget:
        """Вкладка 1: Слева — параметры поля и кривой; справа — инварианты и таблица точек."""
        tab = QWidget()
        h_layout = QHBoxLayout(tab)
        h_layout.setContentsMargins(8, 8, 8, 8)
        h_layout.setSpacing(8)

        # ----- Левая колонка: ввод поля и уравнения -----
        left_col = QVBoxLayout()
        left_col.setSpacing(6)

        field_group = QGroupBox("Конечное поле GF(pᵐ)")
        f_form = QFormLayout(field_group)
        f_form.setSpacing(6)

        self.input_p = QLineEdit("29")
        self.input_p.setPlaceholderText("Простое p (2, 3, 5, 29, 97...)")
        self.input_p.textChanged.connect(self._on_field_params_changed)
        f_form.addRow("Характеристика p:", self.input_p)

        quick_p_row = QHBoxLayout()
        quick_p_row.setSpacing(3)
        for prime_val in [2, 3, 5, 7, 11, 17, 29]:
            btn = QPushButton(str(prime_val))
            btn.setFixedHeight(24)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, pv=prime_val: self.input_p.setText(str(pv)))
            quick_p_row.addWidget(btn)
        f_form.addRow("Быстрый p:", quick_p_row)

        self.spin_m = QSpinBox()
        self.spin_m.setRange(1, 32)
        self.spin_m.setValue(1)
        self.spin_m.valueChanged.connect(self._on_field_params_changed)
        f_form.addRow("Степень m:", self.spin_m)

        self.lbl_field_hint = QLabel("Поле: GF(29)")
        self.lbl_field_hint.setWordWrap(True)
        self.lbl_field_hint.setStyleSheet(f"color: {TN['cyan']}; font-weight: 600;")
        f_form.addRow("Сводка:", self.lbl_field_hint)

        left_col.addWidget(field_group)

        curve_group = QGroupBox("Параметры эллиптической кривой")
        c_layout = QVBoxLayout(curve_group)
        c_layout.setSpacing(6)

        self.lbl_eq_template = QLabel("Форма: y² = x³ + a·x + b")
        self.lbl_eq_template.setStyleSheet(f"color: {TN['yellow']}; font-weight: 600;")
        c_layout.addWidget(self.lbl_eq_template)

        self.chk_supersingular = QCheckBox("Суперсингулярная (y² + a₃y = x³ + a₄x + a₆)")
        self.chk_supersingular.stateChanged.connect(self._on_field_params_changed)
        c_layout.addWidget(self.chk_supersingular)

        coeff_form = QFormLayout()
        coeff_form.setSpacing(5)
        self.lbl_c1 = QLabel("a:")
        self.input_c1 = QLineEdit("7")
        self.lbl_c2 = QLabel("b:")
        self.input_c2 = QLineEdit("27")
        self.lbl_c3 = QLabel("a₆:")
        self.input_c3 = QLineEdit("1")

        coeff_form.addRow(self.lbl_c1, self.input_c1)
        coeff_form.addRow(self.lbl_c2, self.input_c2)
        coeff_form.addRow(self.lbl_c3, self.input_c3)
        c_layout.addLayout(coeff_form)

        self.lbl_poly_tip = QLabel("Для GF(pᵐ): целое 0..q-1, многочлен (x^2+1) или вектор (1,0,1).")
        self.lbl_poly_tip.setWordWrap(True)
        self.lbl_poly_tip.setStyleSheet(f"color: {TN['comment']}; font-size: 11px;")
        c_layout.addWidget(self.lbl_poly_tip)

        btn_row = QHBoxLayout()
        self.btn_build_curve = QPushButton("Построить и сгенерировать точки")
        self.btn_build_curve.setProperty("role", "primary")
        self.btn_build_curve.setCursor(Qt.PointingHandCursor)
        self.btn_build_curve.clicked.connect(self._build_curve_from_inputs)
        btn_row.addWidget(self.btn_build_curve)

        btn_open_plot = QPushButton("Открыть график")
        btn_open_plot.setCursor(Qt.PointingHandCursor)
        btn_open_plot.clicked.connect(lambda: self.tabs.setCurrentIndex(self.tab_plot_idx))
        btn_row.addWidget(btn_open_plot)
        c_layout.addLayout(btn_row)

        left_col.addWidget(curve_group)
        left_col.addStretch(1)

        left_wrap = QWidget()
        left_wrap.setLayout(left_col)
        left_wrap.setMinimumWidth(360)
        left_wrap.setMaximumWidth(450)
        h_layout.addWidget(left_wrap)

        # ----- Правая колонка: инварианты + таблица сгенерированных точек -----
        right_col = QVBoxLayout()
        right_col.setSpacing(6)

        info_group = QGroupBox("Инварианты и свойства кривой")
        info_layout = QVBoxLayout(info_group)
        self.lbl_curve_info = QLabel("Кривая ещё не построена.")
        self.lbl_curve_info.setWordWrap(True)
        self.lbl_curve_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_curve_info.setStyleSheet(
            f"font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11.5px; color: {TN['fg']};"
        )
        info_layout.addWidget(self.lbl_curve_info)
        right_col.addWidget(info_group)

        table_group = QGroupBox("Сгенерированные точки E(F)  (двойной клик — выбрать P)")
        table_layout = QVBoxLayout(table_group)
        table_layout.setContentsMargins(6, 12, 6, 6)

        self.points_table = QTableWidget(0, 4)
        self.points_table.setHorizontalHeaderLabels(["№", "Точка", "x", "y"])
        self.points_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.points_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.points_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.points_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.points_table.setAlternatingRowColors(True)
        self.points_table.cellDoubleClicked.connect(self._on_table_double_click)
        table_layout.addWidget(self.points_table)
        right_col.addWidget(table_group, stretch=1)

        h_layout.addLayout(right_col, stretch=1)
        return tab

    def _build_tab_plot(self) -> QWidget:
        """Вкладка 2: Полноразмерное графическое представление E(F) в гамме Tokyo Night."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Компактная строка управления отображением прямо над графиком
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(12)

        self.chk_show_geom = QCheckBox("Геометрия операции (хорда / отражение)")
        self.chk_show_geom.setChecked(True)
        self.chk_show_geom.stateChanged.connect(self._refresh_plot)
        ctrl_row.addWidget(self.chk_show_geom)

        self.chk_show_subgroup = QCheckBox("Подсветить подгруппу ⟨G⟩")
        self.chk_show_subgroup.setChecked(True)
        self.chk_show_subgroup.stateChanged.connect(self._refresh_plot)
        ctrl_row.addWidget(self.chk_show_subgroup)

        ctrl_row.addStretch(1)

        self.lbl_plot_selection = QLabel("P: —  |  Q: —")
        self.lbl_plot_selection.setStyleSheet(
            f"font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 11px; color: {TN['fg_dark']};"
        )
        ctrl_row.addWidget(self.lbl_plot_selection)

        btn_reset_plot = QPushButton("Сбросить R")
        btn_reset_plot.setCursor(Qt.PointingHandCursor)
        btn_reset_plot.clicked.connect(self._clear_selection)
        ctrl_row.addWidget(btn_reset_plot)

        layout.addLayout(ctrl_row)

        self.plot_widget = CurvePlotWidget(self)
        self.plot_widget.point_selected.connect(self._on_plot_point_selected)
        layout.addWidget(self.plot_widget, stretch=1)

        return tab

    def _build_tab_operations(self) -> QWidget:
        """Вкладка 3: Сложение, удвоение, отрицание, умножение на скаляр и порядок точки."""
        tab = QWidget()
        h_layout = QHBoxLayout(tab)
        h_layout.setContentsMargins(8, 8, 8, 8)
        h_layout.setSpacing(8)

        # Левая колонка: выбор P, Q, k и кнопки операций
        left_col = QVBoxLayout()
        left_col.setSpacing(6)

        sel_group = QGroupBox("Операнды (точки и скаляр)")
        sel_form = QFormLayout(sel_group)
        sel_form.setSpacing(6)

        self.combo_p = QComboBox()
        self.combo_p.currentIndexChanged.connect(self._on_combo_p_changed)
        sel_form.addRow("Точка P (фиолет.):", self.combo_p)

        self.combo_q = QComboBox()
        self.combo_q.currentIndexChanged.connect(self._on_combo_q_changed)
        sel_form.addRow("Точка Q (зелён.):", self.combo_q)

        self.input_scalar = QLineEdit("5")
        self.input_scalar.setPlaceholderText("Целое число k (можно отрицательное)")
        sel_form.addRow("Скаляр k:", self.input_scalar)
        left_col.addWidget(sel_group)

        ops_group = QGroupBox("Групповые операции над точками")
        grid = QGridLayout(ops_group)
        grid.setSpacing(6)

        btn_add = QPushButton("P + Q (Сложение)")
        btn_add.setProperty("role", "primary")
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.clicked.connect(self._op_add)

        btn_dbl = QPushButton("2P (Удвоение)")
        btn_dbl.setProperty("role", "accent")
        btn_dbl.setCursor(Qt.PointingHandCursor)
        btn_dbl.clicked.connect(self._op_double)

        btn_neg = QPushButton("-P (Обратная)")
        btn_neg.setCursor(Qt.PointingHandCursor)
        btn_neg.clicked.connect(self._op_negate)

        btn_mul = QPushButton("k · P (Скалярное)")
        btn_mul.setProperty("role", "success")
        btn_mul.setCursor(Qt.PointingHandCursor)
        btn_mul.clicked.connect(self._op_scalar_mul)

        btn_ord = QPushButton("Порядок точки P (BSGS)")
        btn_ord.setProperty("role", "warning")
        btn_ord.setCursor(Qt.PointingHandCursor)
        btn_ord.clicked.connect(self._op_point_order)

        btn_show_plot = QPushButton("Показать результат на графике")
        btn_show_plot.setCursor(Qt.PointingHandCursor)
        btn_show_plot.clicked.connect(lambda: self.tabs.setCurrentIndex(self.tab_plot_idx))

        grid.addWidget(btn_add, 0, 0)
        grid.addWidget(btn_dbl, 0, 1)
        grid.addWidget(btn_neg, 1, 0)
        grid.addWidget(btn_mul, 1, 1)
        grid.addWidget(btn_ord, 2, 0)
        grid.addWidget(btn_show_plot, 2, 1)

        left_col.addWidget(ops_group)
        left_col.addStretch(1)
        h_layout.addLayout(left_col, stretch=1)

        # Правая колонка: крупная карточка результата
        res_group = QGroupBox("Результат последней операции")
        res_layout = QVBoxLayout(res_group)
        self.lbl_op_result = QLabel("Выберите точки P, Q и нажмите нужную операцию слева.")
        self.lbl_op_result.setWordWrap(True)
        self.lbl_op_result.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lbl_op_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_op_result.setStyleSheet(
            f"font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 13px; "
            f"color: {TN['orange']}; font-weight: 600; padding: 6px;"
        )
        res_layout.addWidget(self.lbl_op_result)
        h_layout.addWidget(res_group, stretch=1)

        return tab

    def _build_tab_order_base(self) -> QWidget:
        """Вкладка 4: Оценка/поиск порядка группы N_E (Хассе / BSGS) и базовая точка G."""
        tab = QWidget()
        h_layout = QHBoxLayout(tab)
        h_layout.setContentsMargins(8, 8, 8, 8)
        h_layout.setSpacing(8)

        # Левая карточка: Порядок группы E(F)
        ord_group = QGroupBox("Порядок группы точек E(F) и теорема Хассе")
        ord_layout = QVBoxLayout(ord_group)
        ord_layout.setSpacing(8)

        btn_order = QPushButton("Вычислить / оценить порядок группы N_E")
        btn_order.setProperty("role", "primary")
        btn_order.setCursor(Qt.PointingHandCursor)
        btn_order.clicked.connect(self._compute_group_order_action)
        ord_layout.addWidget(btn_order)

        self.lbl_group_order = QLabel("Нажмите кнопку для расчёта границ Хассе и точного порядка N_E.")
        self.lbl_group_order.setWordWrap(True)
        self.lbl_group_order.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lbl_group_order.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_group_order.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 12px; padding: 4px;"
        )
        ord_layout.addWidget(self.lbl_group_order, stretch=1)
        h_layout.addWidget(ord_group, stretch=1)

        # Правая карточка: Базовая точка G
        bp_group = QGroupBox("Поиск базовой точки кривой G")
        bp_layout = QVBoxLayout(bp_group)
        bp_layout.setSpacing(8)

        bp_btns = QHBoxLayout()
        btn_base = QPushButton("Найти базовую точку G")
        btn_base.setProperty("role", "accent")
        btn_base.setCursor(Qt.PointingHandCursor)
        btn_base.clicked.connect(self._find_base_point_action)
        bp_btns.addWidget(btn_base)

        btn_bp_plot = QPushButton("Показать G на графике")
        btn_bp_plot.setCursor(Qt.PointingHandCursor)
        btn_bp_plot.clicked.connect(lambda: self.tabs.setCurrentIndex(self.tab_plot_idx))
        bp_btns.addWidget(btn_bp_plot)
        bp_layout.addLayout(bp_btns)

        self.lbl_base_info = QLabel("Базовая точка ещё не вычислена.")
        self.lbl_base_info.setWordWrap(True)
        self.lbl_base_info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lbl_base_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_base_info.setStyleSheet(
            f"font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 12px; "
            f"color: {TN['yellow']}; padding: 4px;"
        )
        bp_layout.addWidget(self.lbl_base_info, stretch=1)
        h_layout.addWidget(bp_group, stretch=1)

        return tab

    def _build_tab_crypto(self) -> QWidget:
        """Вкладка 5: Алгоритмы задания криптографических кривых (ЛР №9) и готовые пресеты."""
        tab = QWidget()
        h_layout = QHBoxLayout(tab)
        h_layout.setContentsMargins(8, 8, 8, 8)
        h_layout.setSpacing(8)

        gen_group = QGroupBox("Генерация кривой над текущим полем GF(pᵐ)")
        gen_layout = QVBoxLayout(gen_group)
        gen_layout.setSpacing(8)

        cof_row = QHBoxLayout()
        cof_row.addWidget(QLabel("Макс. кофактор h = N_E / q:"))
        self.spin_max_cofactor = QSpinBox()
        self.spin_max_cofactor.setRange(1, 16)
        self.spin_max_cofactor.setValue(4)
        cof_row.addWidget(self.spin_max_cofactor)
        gen_layout.addLayout(cof_row)

        btn_gen_rnd = QPushButton("Случайная кривая с точкой (ЛР №9, Задача 1)")
        btn_gen_rnd.setCursor(Qt.PointingHandCursor)
        btn_gen_rnd.clicked.connect(self._generate_random_curve_action)
        gen_layout.addWidget(btn_gen_rnd)

        btn_gen_crypto = QPushButton("Сгенерировать криптостойкую кривую + G (ЛР №9)")
        btn_gen_crypto.setProperty("role", "success")
        btn_gen_crypto.setCursor(Qt.PointingHandCursor)
        btn_gen_crypto.clicked.connect(self._generate_crypto_curve_action)
        gen_layout.addWidget(btn_gen_crypto)

        gen_tip = QLabel(
            "Криптогенерация подбирает гладкую (Δ ≠ 0), несуперсингулярную (j ≠ 0) "
            "и неаномальную (N_E ≠ q) кривую с кофактором h ≤ h_max и базовой точкой G простого порядка."
        )
        gen_tip.setWordWrap(True)
        gen_tip.setStyleSheet(f"color: {TN['fg_dark']}; font-size: 11.5px; padding-top: 4px;")
        gen_layout.addWidget(gen_tip)
        gen_layout.addStretch(1)
        h_layout.addWidget(gen_group, stretch=1)

        preset_group = QGroupBox("Готовые пресеты (методичка ОГУ, GF(pᵐ) и BSGS)")
        preset_layout = QVBoxLayout(preset_group)
        preset_layout.setSpacing(8)

        self.combo_presets = QComboBox()
        for name in CURVE_PRESETS.keys():
            self.combo_presets.addItem(name)
        self.combo_presets.currentTextChanged.connect(self._on_preset_desc_changed)
        preset_layout.addWidget(self.combo_presets)

        self.lbl_preset_desc = QLabel("")
        self.lbl_preset_desc.setWordWrap(True)
        self.lbl_preset_desc.setStyleSheet(f"color: {TN['fg_dark']}; font-size: 12px;")
        preset_layout.addWidget(self.lbl_preset_desc)

        btn_load_preset = QPushButton("Загрузить выбранный пресет")
        btn_load_preset.setProperty("role", "primary")
        btn_load_preset.setCursor(Qt.PointingHandCursor)
        btn_load_preset.clicked.connect(
            lambda: self._load_preset_by_name(self.combo_presets.currentText())
        )
        preset_layout.addWidget(btn_load_preset)
        preset_layout.addStretch(1)
        h_layout.addWidget(preset_group, stretch=1)

        self._on_preset_desc_changed(self.combo_presets.currentText())
        return tab

    # =========================================================================
    # Логика обновления интерфейса и работы с полем / кривой
    # =========================================================================

    def _log(self, msg: str) -> None:
        self.log_box.appendPlainText(msg)
        sb = self.log_box.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _show_error(self, title: str, message: str) -> None:
        QMessageBox.critical(self, title, message)

    def _update_plot_selection_label(self) -> None:
        p_s = self.point_p.short_str() if self.point_p is not None else "—"
        q_s = self.point_q.short_str() if self.point_q is not None else "—"
        r_s = f"  |  {self.last_op_label}: {self.point_r.short_str()}" if self.point_r is not None else ""
        self.lbl_plot_selection.setText(f"P: {p_s}  |  Q: {q_s}{r_s}")

    def _on_field_params_changed(self) -> None:
        p_text = self.input_p.text().strip()
        try:
            p = int(p_text, 0)
        except ValueError:
            self.lbl_field_hint.setText("Введите целое простое число p")
            return

        max_m = min(32, get_max_degree(p)) if p in ALLOWED_PRIMES else 1

        self.spin_m.blockSignals(True)
        self.spin_m.setMaximum(max_m)
        if self.spin_m.value() > max_m:
            self.spin_m.setValue(max_m)
        m = self.spin_m.value()
        self.spin_m.blockSignals(False)

        if not is_prime_num(p):
            self.lbl_field_hint.setText(f"⚠ p = {p} не является простым числом")
            self.lbl_field_hint.setStyleSheet(f"color: {TN['red']}; font-weight: 600;")
        else:
            q_str = f"{p}" if m == 1 else f"{p}^{m} = {p ** m}"
            self.lbl_field_hint.setText(f"Поле: GF({q_str})")
            self.lbl_field_hint.setStyleSheet(f"color: {TN['cyan']}; font-weight: 600;")

        is_char2 = (p == 2)
        is_char3 = (p == 3)
        self.chk_supersingular.setVisible(is_char2)

        if is_char2:
            if self.chk_supersingular.isChecked():
                self.lbl_eq_template.setText("Форма (char=2, суперсинг.): y² + a₃·y = x³ + a₄·x + a₆")
                self.lbl_c1.setText("a₃ (≠ 0):")
                self.lbl_c2.setText("a₄:")
                self.lbl_c3.setText("a₆:")
                self.lbl_c3.setVisible(True)
                self.input_c3.setVisible(True)
            else:
                self.lbl_eq_template.setText("Форма (char=2, обычная): y² + x·y = x³ + a₂·x² + a₆")
                self.lbl_c1.setText("a₂:")
                self.lbl_c2.setText("a₆ (≠ 0):")
                self.lbl_c3.setVisible(False)
                self.input_c3.setVisible(False)
        elif is_char3:
            self.lbl_eq_template.setText("Форма (char=3): y² = x³ + a₂·x² + a₄·x + a₆")
            self.lbl_c1.setText("a₂:")
            self.lbl_c2.setText("a₄:")
            self.lbl_c3.setText("a₆:")
            self.lbl_c3.setVisible(True)
            self.input_c3.setVisible(True)
        else:
            self.lbl_eq_template.setText("Форма (char>3): y² = x³ + a·x + b")
            self.lbl_c1.setText("a:")
            self.lbl_c2.setText("b:")
            self.lbl_c3.setVisible(False)
            self.input_c3.setVisible(False)

        self.lbl_poly_tip.setVisible(m > 1)

    def _create_field_from_inputs(self) -> Finite | Galois:
        p = int(self.input_p.text().strip(), 0)
        m = self.spin_m.value()
        if not is_prime_num(p):
            raise ValueError(f"Число p = {p} не является простым")
        if m == 1:
            return Finite(p)
        return Galois(p ** m)

    def _build_curve_from_inputs(self) -> None:
        try:
            field = self._create_field_from_inputs()
            c1 = self.input_c1.text().strip()
            c2 = self.input_c2.text().strip()
            c3 = self.input_c3.text().strip()

            if field.p > 3:
                curve = EllipticCurve(field, a=c1, b=c2, validate=True)
            elif field.p == 3:
                curve = EllipticCurve(field, a2=c1, a4=c2, a6=c3, validate=True)
            else:
                if self.chk_supersingular.isChecked():
                    curve = EllipticCurve(
                        field, a3=c1, a4=c2, a6=c3, supersingular=True, validate=True
                    )
                else:
                    curve = EllipticCurve(
                        field, a2=c1, a6=c2, supersingular=False, validate=True
                    )

            self._apply_new_curve(curve)
        except Exception as exc:
            self._show_error("Ошибка построения кривой", str(exc))

    def _apply_new_curve(
        self,
        curve: EllipticCurve,
        highlight_base: Optional[Point] = None,
        highlight_p: Optional[Point] = None,
    ) -> None:
        self.field = curve.field
        self.curve = curve
        self.point_p = highlight_p
        self.point_q = None
        self.point_r = None
        self.base_point = highlight_base
        self.subgroup_points = None
        self.last_op_label = "R"

        delta = curve.discriminant()
        j_inv = curve.j_invariant()
        n_min, n_max = curve.hasse_bounds()
        ss_text = "суперсингулярная" if curve.is_supersingular() else "несуперсингулярная"
        poly_line = f" | f(x) = {curve.field.irreducable}" if isinstance(curve.field, Galois) else ""

        if curve.q <= MAX_VISUAL_Q:
            self.points = curve.generate_points(max_q=MAX_VISUAL_Q)
            self.last_order_info = {
                "order": len(self.points),
                "hasse_min": n_min,
                "hasse_max": n_max,
                "method": "Точный подсчёт всех точек E(F)",
                "exact": True,
            }
        else:
            rnd = curve.random_point()
            self.points = [rnd, rnd.double(), curve.infinity()] if not rnd.is_infinity else [curve.infinity()]
            if self.point_p is None and not rnd.is_infinity:
                self.point_p = rnd
            self.last_order_info = curve.compute_group_order()

        order_val = self.last_order_info["order"]
        order_str = str(order_val) if order_val is not None else "оценка по Хассе"

        self.lbl_active_badge.setText(f"{curve}  |  N_E = {order_str}")
        self.lbl_curve_info.setText(
            f"Поле: {field_name(curve.field)} (q = {curve.q}){poly_line}\n"
            f"Уравнение: {curve.equation_str()}  ({ss_text})\n"
            f"Δ(E) = {delta} (гладкая)  |  j(E) = {j_inv}\n"
            f"Границы Хассе: [{n_min}; {n_max}]  |  Порядок группы N_E = {order_str}"
        )

        self._populate_points_widgets()
        if self.base_point is not None:
            self._build_subgroup_cache(self.base_point)

        self._refresh_plot()
        self._log(f"[Кривая] {curve} | Δ={delta}, j={j_inv}, N_E={order_str}")
        self.statusBar().showMessage(f"Активна кривая {curve} | N_E = {order_str}")

    def _populate_points_widgets(self) -> None:
        self.points_table.setRowCount(0)
        self.combo_p.blockSignals(True)
        self.combo_q.blockSignals(True)
        self.combo_p.clear()
        self.combo_q.clear()

        for idx, pt in enumerate(self.points):
            label = f"{idx + 1}: {pt.short_str()}"
            self.combo_p.addItem(label, pt)
            self.combo_q.addItem(label, pt)

            row = self.points_table.rowCount()
            self.points_table.insertRow(row)
            self.points_table.setItem(row, 0, QTableWidgetItem(str(idx + 1)))
            self.points_table.setItem(row, 1, QTableWidgetItem(pt.short_str()))
            self.points_table.setItem(row, 2, QTableWidgetItem("∞" if pt.is_infinity else str(pt.x)))
            self.points_table.setItem(row, 3, QTableWidgetItem("∞" if pt.is_infinity else str(pt.y)))

        if self.points:
            p_idx = self.points.index(self.point_p) if (self.point_p is not None and self.point_p in self.points) else 0
            self.point_p = self.points[p_idx]
            self.combo_p.setCurrentIndex(p_idx)

            q_idx = 1 if len(self.points) > 1 else 0
            self.point_q = self.points[q_idx]
            self.combo_q.setCurrentIndex(q_idx)

        self.combo_p.blockSignals(False)
        self.combo_q.blockSignals(False)
        self._update_plot_selection_label()

    def _refresh_plot(self) -> None:
        self._update_plot_selection_label()
        if self.curve is None:
            return
        if self.curve.q > MAX_VISUAL_Q:
            self.plot_widget.show_placeholder(
                f"Поле {field_name(self.curve.field)} имеет порядок q = {self.curve.q}.\n"
                f"Полная визуализация отключена для q > {MAX_VISUAL_Q},\n"
                f"все алгебраические операции (P+Q, 2P, kP, BSGS, G) доступны."
            )
            return

        sg = self.subgroup_points if self.chk_show_subgroup.isChecked() else None
        self.plot_widget.update_plot(
            curve=self.curve,
            points=self.points,
            point_p=self.point_p,
            point_q=self.point_q,
            point_r=self.point_r,
            base_point=self.base_point,
            subgroup_points=sg,
            show_geometry=self.chk_show_geom.isChecked(),
            operation_label=self.last_op_label,
        )

    def _on_plot_point_selected(self, pt: Point, slot: str) -> None:
        if slot == "P":
            self.point_p = pt
            if pt in self.points:
                self.combo_p.blockSignals(True)
                self.combo_p.setCurrentIndex(self.points.index(pt))
                self.combo_p.blockSignals(False)
        else:
            self.point_q = pt
            if pt in self.points:
                self.combo_q.blockSignals(True)
                self.combo_q.setCurrentIndex(self.points.index(pt))
                self.combo_q.blockSignals(False)
        self._refresh_plot()
        self.statusBar().showMessage(f"Выбрана точка {slot} = {pt.short_str()}")

    def _on_table_double_click(self, row: int, _col: int) -> None:
        if 0 <= row < len(self.points):
            self._on_plot_point_selected(self.points[row], "P")

    def _on_combo_p_changed(self, idx: int) -> None:
        if 0 <= idx < len(self.points):
            self.point_p = self.points[idx]
            self._refresh_plot()

    def _on_combo_q_changed(self, idx: int) -> None:
        if 0 <= idx < len(self.points):
            self.point_q = self.points[idx]
            self._refresh_plot()

    def _clear_selection(self) -> None:
        self.point_r = None
        self.subgroup_points = None
        self.lbl_op_result.setText("Выделение результата сброшено.")
        self._refresh_plot()

    # =========================================================================
    # Операции над точками, порядок, базовая точка, криптография
    # =========================================================================

    def _op_add(self) -> None:
        if self.point_p is None or self.point_q is None:
            return
        try:
            res = self.point_p + self.point_q
            self.point_r = res
            self.last_op_label = "P + Q"
            text = f"P + Q =\n{self.point_p.short_str()} + {self.point_q.short_str()} =\n{res.short_str()}"
            self.lbl_op_result.setText(text)
            self._log(f"[Сложение] {self.point_p.short_str()} + {self.point_q.short_str()} = {res.short_str()}")
            self._refresh_plot()
        except Exception as exc:
            self._show_error("Ошибка сложения", str(exc))

    def _op_double(self) -> None:
        if self.point_p is None:
            return
        try:
            res = self.point_p.double()
            self.point_r = res
            self.last_op_label = "2P"
            text = f"2 · P =\n2 · {self.point_p.short_str()} =\n{res.short_str()}"
            self.lbl_op_result.setText(text)
            self._log(f"[Удвоение] 2 · {self.point_p.short_str()} = {res.short_str()}")
            self._refresh_plot()
        except Exception as exc:
            self._show_error("Ошибка удвоения", str(exc))

    def _op_negate(self) -> None:
        if self.point_p is None:
            return
        try:
            res = -self.point_p
            self.point_r = res
            self.last_op_label = "-P"
            text = f"-P =\n-{self.point_p.short_str()} =\n{res.short_str()}"
            self.lbl_op_result.setText(text)
            self._log(f"[Обратная] -{self.point_p.short_str()} = {res.short_str()}")
            self._refresh_plot()
        except Exception as exc:
            self._show_error("Ошибка инверсии", str(exc))

    def _op_scalar_mul(self) -> None:
        if self.point_p is None:
            return
        try:
            k = int(self.input_scalar.text().strip(), 0)
            res = k * self.point_p
            self.point_r = res
            self.last_op_label = f"{k}·P"
            text = f"{k} · P =\n{k} · {self.point_p.short_str()} =\n{res.short_str()}"
            self.lbl_op_result.setText(text)
            self._log(f"[Скаляр] {k} · {self.point_p.short_str()} = {res.short_str()}")
            self._refresh_plot()
        except Exception as exc:
            self._show_error("Ошибка скалярного умножения", str(exc))

    def _op_point_order(self) -> None:
        if self.point_p is None or self.curve is None:
            return
        try:
            known_n = self.last_order_info["order"] if self.last_order_info else None
            order = self.point_p.get_order(
                known_group_order=known_n if self.curve.q > 50000 else None
            )
            method_note = "BSGS (ЛР №8)" if self.curve.q <= 50000 else "теорема Лагранжа"
            text = f"Порядок точки P = {self.point_p.short_str()}:\nord(P) = {order}\nМетод: {method_note}"
            self.lbl_op_result.setText(text)
            self._log(f"[Порядок точки] ord({self.point_p.short_str()}) = {order} [{method_note}]")
        except Exception as exc:
            self._show_error("Ошибка вычисления порядка точки", str(exc))

    def _compute_group_order_action(self) -> None:
        if self.curve is None:
            return
        try:
            info = self.curve.compute_group_order()
            self.last_order_info = info
            n_val = info["order"]
            if n_val is not None:
                fac = factorize_full(n_val)
                fac_str = " · ".join(
                    f"{pr}^{pw}" if pw > 1 else str(pr) for pr, pw in fac.items()
                )
                text = (
                    f"Границы Хассе: [{info['hasse_min']}; {info['hasse_max']}]\n"
                    f"Порядок группы: N_E = {n_val}\n"
                    f"Разложение: {fac_str}\n"
                    f"Метод: {info['method']}"
                )
            else:
                text = (
                    f"Границы Хассе: [{info['hasse_min']}; {info['hasse_max']}]\n"
                    f"Метод: {info['method']}"
                )
            self.lbl_group_order.setText(text)
            self._log(f"[Порядок группы] N_E = {n_val} | Хассе [{info['hasse_min']}; {info['hasse_max']}]")
        except Exception as exc:
            self._show_error("Ошибка оценки порядка группы", str(exc))

    def _build_subgroup_cache(self, G: Point) -> None:
        self.subgroup_points = None
        if self.curve is None or self.curve.q > MAX_VISUAL_Q or G.is_infinity:
            return
        sg: List[Point] = []
        cur = G
        for _ in range(500):
            sg.append(cur)
            if cur.is_infinity:
                break
            cur = cur + G
        self.subgroup_points = sg

    def _find_base_point_action(self) -> None:
        if self.curve is None:
            return
        try:
            n_known = self.last_order_info["order"] if self.last_order_info else None
            bp = self.curve.find_base_point(group_order=n_known, points=self.points or None)
            G = bp["base_point"]
            self.base_point = G
            self._build_subgroup_cache(G)

            verdict = "Соответствует (h ≤ 4)" if bp["is_crypto_good"] else f"Кофактор h = {bp['cofactor']} > 4"
            text = (
                f"Базовая точка G = {G.short_str()}\n"
                f"Порядок подгруппы q = {bp['order']} (простое)\n"
                f"Порядок группы N_E = {bp['group_order']}\n"
                f"Кофактор h = N_E / q = {bp['cofactor']}\n"
                f"Критерий ЛР №9: {verdict}"
            )
            self.lbl_base_info.setText(text)
            self._log(f"[Базовая точка] G = {G.short_str()}, q = {bp['order']}, h = {bp['cofactor']}")
            self._refresh_plot()
        except Exception as exc:
            self._show_error("Ошибка поиска базовой точки", str(exc))

    def _sync_inputs_from_curve(self, curve: EllipticCurve) -> None:
        self.input_p.blockSignals(True)
        self.spin_m.blockSignals(True)
        self.chk_supersingular.blockSignals(True)

        self.input_p.setText(str(curve.p))
        self.spin_m.setMaximum(min(32, get_max_degree(curve.p)) if curve.p in ALLOWED_PRIMES else 1)
        self.spin_m.setValue(curve.m)
        self.chk_supersingular.setChecked(curve.supersingular)

        self.input_p.blockSignals(False)
        self.spin_m.blockSignals(False)
        self.chk_supersingular.blockSignals(False)
        self._on_field_params_changed()

        if curve.p > 3:
            self.input_c1.setText(str(curve.a4))
            self.input_c2.setText(str(curve.a6))
        elif curve.p == 3:
            self.input_c1.setText(str(curve.a2))
            self.input_c2.setText(str(curve.a4))
            self.input_c3.setText(str(curve.a6))
        else:
            if curve.supersingular:
                self.input_c1.setText(str(curve.a3))
                self.input_c2.setText(str(curve.a4))
                self.input_c3.setText(str(curve.a6))
            else:
                self.input_c1.setText(str(curve.a2))
                self.input_c2.setText(str(curve.a6))

    def _generate_random_curve_action(self) -> None:
        try:
            field = self._create_field_from_inputs()
            ss = self.chk_supersingular.isChecked() if field.p == 2 else False
            curve, pt = EllipticCurve.generate_random_with_point(field, supersingular=ss)
            self._sync_inputs_from_curve(curve)
            self._apply_new_curve(curve, highlight_p=pt)
            self._log(f"[Случайная кривая] {curve} | стартовая точка P = {pt.short_str()}")
        except Exception as exc:
            self._show_error("Ошибка генерации кривой", str(exc))

    def _generate_crypto_curve_action(self) -> None:
        try:
            field = self._create_field_from_inputs()
            max_h = self.spin_max_cofactor.value()
            res = EllipticCurve.generate_crypto_curve(field, max_cofactor=max_h)
            curve = res["curve"]
            G = res["base_point"]
            self._sync_inputs_from_curve(curve)
            self._apply_new_curve(curve, highlight_base=G)

            self.lbl_base_info.setText(
                f"Базовая точка G = {G.short_str()}\n"
                f"Порядок подгруппы q = {res['base_order']} (простое)\n"
                f"Порядок группы N_E = {res['group_order']}\n"
                f"Кофактор h = {res['cofactor']} (попыток: {res['attempts']})\n"
                f"Критерий ЛР №9 (h ≤ {max_h}): {'Выполнен' if res['meets_criteria'] else 'Лучший найденный'}"
            )
            self._log(
                f"[Криптогенерация] {curve} | N_E={res['group_order']}, "
                f"q={res['base_order']}, h={res['cofactor']}, G={G.short_str()}"
            )
        except Exception as exc:
            self._show_error("Ошибка криптогенерации", str(exc))

    def _on_preset_desc_changed(self, name: str) -> None:
        preset = CURVE_PRESETS.get(name, {})
        self.lbl_preset_desc.setText(preset.get("description", ""))

    def _load_preset_by_name(self, name: str) -> None:
        preset = CURVE_PRESETS.get(name)
        if not preset:
            return
        try:
            p = preset["p"]
            m = preset["m"]
            field = Finite(p) if m == 1 else Galois(p ** m)
            curve = EllipticCurve(
                field,
                a=preset.get("a", 0),
                b=preset.get("b", 0),
                a2=preset.get("a2"),
                a3=preset.get("a3"),
                a4=preset.get("a4"),
                a6=preset.get("a6"),
                supersingular=preset.get("supersingular", False),
                validate=True,
            )
            self._sync_inputs_from_curve(curve)
            self._apply_new_curve(curve)
            self._log(f"[Пресет] Загружен: {name}")
        except Exception as exc:
            self._show_error("Ошибка загрузки пресета", str(exc))
