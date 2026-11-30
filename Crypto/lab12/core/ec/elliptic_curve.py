from __future__ import annotations
import math
import random
from typing import Any, Dict, List, Optional, Tuple

from core.element import Element
from core.finite import Finite
from core.galois import Galois
from .helpers import (
    elem_div,
    elem_from_int,
    elem_from_scalar,
    elem_is_zero,
    elem_neg,
    elem_one,
    elem_random,
    elem_zero,
    factorize_full,
    field_degree,
    field_name,
    is_prime_num,
    legendre_symbol,
    parse_element,
    solve_quadratic_char2,
    tonelli_shanks,
)
from .point import Point


class EllipticCurve:
    """Эллиптическая кривая E над конечным полем GF(p) или GF(p^m) произвольной характеристики.
    Работает напрямую поверх исходных абстракций Finite, Galois и Element без их изменения.

    В зависимости от характеристики поля p = char(F) используется каноническая форма Вейерштрасса
    (Методические указания ОГУ, ЛР 5–6, с. 31–41):
      - char(F) > 3:  y^2 = x^3 + a*x + b                         (a4 = a, a6 = b)
      - char(F) = 3:  y^2 = x^3 + a2*x^2 + a4*x + a6              (a2, a4, a6)
      - char(F) = 2 (несуперсингулярная): y^2 + x*y = x^3 + a2*x^2 + a6   (a6 != 0)
      - char(F) = 2 (суперсингулярная):   y^2 + a3*y = x^3 + a4*x + a6    (a3 != 0)
    """

    def __init__(
        self,
        field: Finite | Galois,
        a: Any = 0,
        b: Any = 0,
        *,
        a2: Any = None,
        a3: Any = None,
        a4: Any = None,
        a6: Any = None,
        supersingular: bool = False,
        validate: bool = True,
    ):
        """Создаёт эллиптическую кривую над заданным конечным полем.

        Аргументы:
            field (Finite | Galois): Конечное поле GF(p) или GF(p^m)
            a: Первый коэффициент (сокращение для a4 при p >= 3 или a2 при p = 2)
            b: Свободный член (сокращение для a6)
            a2, a3, a4, a6: Явные коэффициенты уравнения Вейерштрасса
            supersingular (bool): Режим суперсингулярной кривой для характеристики 2
            validate (bool): Проверять ли гладкость кривой (Δ != 0) при создании

        Исключения:
            ValueError: Если кривая сингулярна (Δ == 0) и validate=True
        """
        self.field = field
        self.p = field.p
        self.m = field_degree(field)
        self.q = field.q
        self.supersingular = bool(supersingular) if self.p == 2 else False

        if self.p > 3:
            self.a2 = elem_zero(field)
            self.a3 = elem_zero(field)
            self.a4 = parse_element(a4 if a4 is not None else a, field)
            self.a6 = parse_element(a6 if a6 is not None else b, field)
        elif self.p == 3:
            self.a2 = parse_element(a2 if a2 is not None else 0, field)
            self.a3 = elem_zero(field)
            self.a4 = parse_element(a4 if a4 is not None else a, field)
            self.a6 = parse_element(a6 if a6 is not None else b, field)
        else:  # self.p == 2
            if not self.supersingular:
                self.a2 = parse_element(a2 if a2 is not None else a, field)
                self.a3 = elem_zero(field)
                self.a4 = elem_zero(field)
                self.a6 = parse_element(a6 if a6 is not None else b, field)
            else:
                self.a2 = elem_zero(field)
                self.a3 = parse_element(a3 if a3 is not None else 1, field)
                self.a4 = parse_element(a4 if a4 is not None else a, field)
                self.a6 = parse_element(a6 if a6 is not None else b, field)

        # Алиасы для совместимости с короткой записью (a, b)
        self.a = self.a2 if (self.p == 2 and not self.supersingular) else self.a4
        self.b = self.a6

        if validate and not self.is_smooth():
            raise ValueError(
                f"Кривая {self.equation_str()} над {field_name(self.field)} является особой (Δ = 0)"
            )

    def signature(self) -> Tuple:
        """Сигнатура параметров кривой для проверки совпадения кривых."""
        return (
            self.p,
            self.m,
            self.supersingular,
            int(self.a2),
            int(self.a3),
            int(self.a4),
            int(self.a6),
        )

    # -------------------------------------------------------------------------
    # Инварианты кривой: дискриминант, j-инвариант, гладкость, суперсингулярность
    # -------------------------------------------------------------------------

    def discriminant(self) -> Element:
        """Вычисляет дискриминант Δ(E) кривой в зависимости от характеристики поля.
        Кривая является гладкой тогда и только тогда, когда Δ(E) != 0.
        """
        if self.p > 3:
            c4 = elem_from_scalar(4, self.field)
            c27 = elem_from_scalar(27, self.field)
            return c4 * (self.a4 ** 3) + c27 * (self.a6 ** 2)

        if self.p == 3:
            # Для y^2 = x^3 + a2*x^2 + a4*x + a6 над char = 3:
            # Δ = a2^2 * a4^2 - a4^3 - a2^3 * a6
            return (
                (self.a2 ** 2) * (self.a4 ** 2)
                - (self.a4 ** 3)
                - (self.a2 ** 3) * self.a6
            )

        if not self.supersingular:
            return self.a6
        return self.a3 ** 4

    def is_smooth(self) -> bool:
        """Проверяет гладкость кривой (Δ != 0)."""
        return not elem_is_zero(self.discriminant())

    def j_invariant(self) -> Element:
        """Вычисляет j-инвариант эллиптической кривой (формула 2.6 методички)."""
        delta = self.discriminant()
        if elem_is_zero(delta):
            raise ZeroDivisionError("j-инвариант не определён для особой кривой (Δ = 0)")

        if self.p > 3:
            c1728 = elem_from_scalar(1728, self.field)
            c4 = elem_from_scalar(4, self.field)
            return elem_div(c1728 * c4 * (self.a4 ** 3), delta)

        if self.p == 3:
            return elem_div(self.a2 ** 6, delta)

        if not self.supersingular:
            return elem_div(elem_one(self.field), self.a6)
        return elem_zero(self.field)

    def is_supersingular(self) -> bool:
        """Определяет, является ли кривая суперсингулярной."""
        if self.p == 2:
            return self.supersingular
        if self.p == 3:
            return elem_is_zero(self.a2)
        return elem_is_zero(self.j_invariant())

    # -------------------------------------------------------------------------
    # Проверка принадлежности точки и групповые операции (ЛР №6)
    # -------------------------------------------------------------------------

    def is_on_curve(self, point: Point) -> bool:
        """Проверяет, принадлежит ли точка эллиптической кривой E(F)."""
        if point.is_infinity:
            return True
        x, y = point.x, point.y
        if x is None or y is None:
            return False

        if self.p > 3:
            return (y ** 2) == ((x ** 3) + self.a4 * x + self.a6)

        if self.p == 3:
            return (y ** 2) == ((x ** 3) + self.a2 * (x ** 2) + self.a4 * x + self.a6)

        if not self.supersingular:
            return ((y ** 2) + x * y) == ((x ** 3) + self.a2 * (x ** 2) + self.a6)
        return ((y ** 2) + self.a3 * y) == ((x ** 3) + self.a4 * x + self.a6)

    def point(self, x: Any, y: Any, validate: bool = True) -> Point:
        """Создаёт точку (x, y) на данной кривой с проверкой принадлежности."""
        px = parse_element(x, self.field)
        py = parse_element(y, self.field)
        pt = Point(px, py, curve=self)
        if validate and not self.is_on_curve(pt):
            raise ValueError(f"Точка ({px}; {py}) не принадлежит кривой {self.equation_str()}")
        return pt

    def infinity(self) -> Point:
        """Бесконечно удалённая точка O данной кривой."""
        return Point.infinity(self)

    def negate(self, P: Point) -> Point:
        """Противоположная (симметричная) точка -P (формула 2.11, с. 34 и с. 40 методички)."""
        if P.is_infinity:
            return self.infinity()
        x, y = P.x, P.y
        if self.p > 2:
            return Point(x, elem_neg(y), curve=self)
        if not self.supersingular:
            return Point(x, x + y, curve=self)
        return Point(x, y + self.a3, curve=self)

    def add(self, P: Point, Q: Point) -> Point:
        """Общий алгоритм сложения точек P + Q (ЛР №6, с. 39–41 методички)."""
        if P.is_infinity:
            return Point(Q.x, Q.y, curve=self, is_infinity=Q.is_infinity)
        if Q.is_infinity:
            return Point(P.x, P.y, curve=self, is_infinity=P.is_infinity)
        if Q == self.negate(P):
            return self.infinity()
        if P == Q:
            return self.double(P)

        x1, y1 = P.x, P.y
        x2, y2 = Q.x, Q.y
        if x1 == x2:
            return self.infinity()

        if self.p > 3:
            lam = elem_div(y2 - y1, x2 - x1)
            x3 = (lam ** 2) - x1 - x2
            y3 = lam * (x1 - x3) - y1
            return Point(x3, y3, curve=self)

        if self.p == 3:
            lam = elem_div(y2 - y1, x2 - x1)
            x3 = (lam ** 2) - self.a2 - x1 - x2
            y3 = lam * (x1 - x3) - y1
            return Point(x3, y3, curve=self)

        # Характеристика 2
        lam = elem_div(y2 + y1, x2 + x1)
        if not self.supersingular:
            x3 = (lam ** 2) + lam + self.a2 + x1 + x2
            y3 = lam * (x1 + x3) + x3 + y1
            return Point(x3, y3, curve=self)
        else:
            x3 = (lam ** 2) + x1 + x2
            y3 = lam * (x1 + x3) + y1 + self.a3
            return Point(x3, y3, curve=self)

    def double(self, P: Point) -> Point:
        """Алгоритм удвоения точки 2P для всех характеристик поля (ЛР №6, с. 40–41)."""
        if P.is_infinity or P == self.negate(P):
            return self.infinity()

        x1, y1 = P.x, P.y
        c2 = elem_from_scalar(2, self.field)
        c3 = elem_from_scalar(3, self.field)

        if self.p > 3:
            lam = elem_div(c3 * (x1 ** 2) + self.a4, c2 * y1)
            x3 = (lam ** 2) - c2 * x1
            y3 = lam * (x1 - x3) - y1
            return Point(x3, y3, curve=self)

        if self.p == 3:
            lam = elem_div(self.a2 * x1 - self.a4, y1)
            x3 = (lam ** 2) - self.a2 - c2 * x1
            y3 = lam * (x1 - x3) - y1
            return Point(x3, y3, curve=self)

        # Характеристика 2
        if not self.supersingular:
            if elem_is_zero(x1):
                return self.infinity()
            lam = x1 + elem_div(y1, x1)
            x3 = (lam ** 2) + lam + self.a2
            one = elem_one(self.field)
            y3 = (x1 ** 2) + (lam + one) * x3
            return Point(x3, y3, curve=self)
        else:
            lam = elem_div((x1 ** 2) + self.a4, self.a3)
            x3 = lam ** 2
            y3 = lam * (x1 + x3) + y1 + self.a3
            return Point(x3, y3, curve=self)

    # -------------------------------------------------------------------------
    # 1. Генерация всех точек и случайной точки кривой (ЛР №5)
    # -------------------------------------------------------------------------

    def _sqrt_in_field(self, val: Element) -> Optional[Tuple[Element, Element]]:
        """Находит квадратные корни из элемента val в поле нечётной характеристики (p > 2)."""
        if elem_is_zero(val):
            z = elem_zero(self.field)
            return (z, z)

        if isinstance(self.field, Finite):
            roots = tonelli_shanks(val.value, self.p)
            if roots is None:
                return None
            return (Element(roots[0], self.field), Element(roots[1], self.field))

        # Обобщённый алгоритм Тонелли–Шенкса для GF(p^m), p > 2
        q = self.q
        one = elem_one(self.field)
        if (val ** ((q - 1) // 2)) != one:
            return None
        if q % 4 == 3:
            r = val ** ((q + 1) // 4)
            return (r, elem_neg(r))

        s, e = q - 1, 0
        while s % 2 == 0:
            s //= 2
            e += 1

        while True:
            n = elem_random(self.field, include_zero=False)
            if (n ** ((q - 1) // 2)) != one:
                break

        y = n ** s
        r = e
        x = val ** ((s - 1) // 2)
        b = val * x * x
        x = val * x

        while b != one:
            m_idx = 1
            temp = b * b
            while temp != one:
                temp = temp * temp
                m_idx += 1
            t = y ** (1 << (r - m_idx - 1))
            y = t * t
            r = m_idx
            x = x * t
            b = b * y

        return (x, elem_neg(x))

    def _solve_y_for_x(self, x: Element) -> List[Element]:
        """Для заданного x возвращает все y из поля такие, что (x, y) лежит на кривой."""
        if self.p > 3:
            rhs = (x ** 3) + self.a4 * x + self.a6
            roots = self._sqrt_in_field(rhs)
            if roots is None:
                return []
            return [roots[0]] if roots[0] == roots[1] else [roots[0], roots[1]]

        if self.p == 3:
            rhs = (x ** 3) + self.a2 * (x ** 2) + self.a4 * x + self.a6
            roots = self._sqrt_in_field(rhs)
            if roots is None:
                return []
            return [roots[0]] if roots[0] == roots[1] else [roots[0], roots[1]]

        # Характеристика 2
        if not self.supersingular:
            rhs = (x ** 3) + self.a2 * (x ** 2) + self.a6
            if elem_is_zero(x):
                y = self.a6 ** (1 << (self.m - 1))
                return [y]
            c = elem_div(rhs, x ** 2)
            roots_z = solve_quadratic_char2(c)
            if roots_z is None:
                return []
            return [x * roots_z[0], x * roots_z[1]]
        else:
            rhs = (x ** 3) + self.a4 * x + self.a6
            c = elem_div(rhs, self.a3 ** 2)
            roots_z = solve_quadratic_char2(c)
            if roots_z is None:
                return []
            return [self.a3 * roots_z[0], self.a3 * roots_z[1]]

    def generate_points(self, max_q: int = 20000) -> List[Point]:
        """Генерирует все точки группы E(F), включая бесконечно удалённую точку O (ЛР №5)."""
        if self.q > max_q:
            raise ValueError(
                f"Порядок поля q = {self.q} превышает лимит полного перебора ({max_q})."
            )

        points: List[Point] = []

        # Для расширенных полей нечётной характеристики таблица квадратов {int(y^2): [y, ...]} даёт O(q)
        if self.p > 2 and isinstance(self.field, Galois):
            squares_map: Dict[int, List[Element]] = {}
            for y_int in range(self.q):
                y_el = elem_from_int(y_int, self.field)
                sq_key = int(y_el * y_el)
                squares_map.setdefault(sq_key, []).append(y_el)

            for x_int in range(self.q):
                x_el = elem_from_int(x_int, self.field)
                if self.p > 3:
                    rhs = (x_el ** 3) + self.a4 * x_el + self.a6
                else:
                    rhs = (x_el ** 3) + self.a2 * (x_el ** 2) + self.a4 * x_el + self.a6
                for y_el in squares_map.get(int(rhs), []):
                    points.append(Point(x_el, y_el, curve=self))
        else:
            for x_int in range(self.q):
                x_el = elem_from_int(x_int, self.field)
                ys = self._solve_y_for_x(x_el)
                ys.sort(key=int)
                for y_el in ys:
                    points.append(Point(x_el, y_el, curve=self))

        points.append(self.infinity())
        return points

    def random_point(self, max_attempts: int = 5000) -> Point:
        """Находит случайную аффинную точку на эллиптической кривой."""
        for _ in range(max_attempts):
            x_el = elem_random(self.field, include_zero=True)
            ys = self._solve_y_for_x(x_el)
            if ys:
                return Point(x_el, random.choice(ys), curve=self)
        return self.infinity()

    # -------------------------------------------------------------------------
    # 4. Оценка (теорема Хассе) и поиск порядка группы точек E(F)
    # -------------------------------------------------------------------------

    def hasse_bounds(self) -> Tuple[int, int]:
        """Границы порядка группы E(F) по теореме Хассе (формула 2.12, с. 36 методички)."""
        two_sqrt_q = math.isqrt(4 * self.q)
        return (max(1, self.q + 1 - two_sqrt_q), self.q + 1 + two_sqrt_q)

    def compute_group_order(self, exact_threshold: int = 10000) -> Dict[str, Any]:
        """Вычисляет порядок группы точек N_E = #E(F) и границы Хассе.
        Для q <= exact_threshold используется точный подсчёт (символ Лежандра / перебор),
        для более крупных полей — алгоритм BSGS Шенкса–Местра в интервале Хассе.
        """
        n_min, n_max = self.hasse_bounds()

        if self.q <= exact_threshold:
            if isinstance(self.field, Finite) and self.p > 2:
                total = self.p + 1
                a2_v, a4_v, a6_v = self.a2.value, self.a4.value, self.a6.value
                p = self.p
                for x in range(p):
                    rhs = (x * x * x + a2_v * x * x + a4_v * x + a6_v) % p
                    total += legendre_symbol(rhs, p)
                method = "Точный подсчёт (сумма символов Лежандра)"
            else:
                total = len(self.generate_points(max_q=exact_threshold))
                method = "Точный подсчёт всех точек E(F)"
            return {
                "order": total,
                "hasse_min": n_min,
                "hasse_max": n_max,
                "method": method,
                "exact": True,
            }

        if self.q <= 10 ** 10:
            order = self._group_order_bsgs(n_min, n_max)
            if order is not None:
                return {
                    "order": order,
                    "hasse_min": n_min,
                    "hasse_max": n_max,
                    "method": "Алгоритм Шенкса–Местра (BSGS в интервале Хассе)",
                    "exact": True,
                }

        return {
            "order": None,
            "hasse_min": n_min,
            "hasse_max": n_max,
            "method": "Оценка по теореме Хассе",
            "exact": False,
        }

    def _group_order_bsgs(self, n_min: int, n_max: int, max_points: int = 25) -> Optional[int]:
        """Алгоритм Шенкса–Местра поиска точного порядка группы E(F) в интервале Хассе."""
        width = n_max - n_min + 1
        step = math.isqrt(width) + 1
        lcm_order = 1

        for _ in range(max_points):
            P = self.random_point()
            if P.is_infinity:
                continue

            baby: Dict[Point, int] = {}
            cur = self.infinity()
            for j in range(step):
                if cur not in baby:
                    baby[cur] = j
                cur = cur + P

            giant = -(step * P)
            R = n_min * P
            found_M: Optional[int] = None

            for i in range(step + 2):
                neg_R = -R
                if neg_R in baby:
                    cand = n_min + i * step + baby[neg_R]
                    if n_min <= cand <= n_max and (cand * P).is_infinity:
                        found_M = cand
                        break
                R = R - giant

            if found_M is None:
                continue

            ord_P = found_M
            for prime in factorize_full(ord_P).keys():
                while ord_P % prime == 0 and ((ord_P // prime) * P).is_infinity:
                    ord_P //= prime

            lcm_order = math.lcm(lcm_order, ord_P)

            first_mult = ((n_min + lcm_order - 1) // lcm_order) * lcm_order
            multiples = []
            val = first_mult
            while val <= n_max:
                multiples.append(val)
                val += lcm_order
                if len(multiples) > 1:
                    break

            if len(multiples) == 1:
                return multiples[0]

        return None

    # -------------------------------------------------------------------------
    # 5. Поиск базовой точки кривой (ЛР №9, с. 49–50)
    # -------------------------------------------------------------------------

    def find_base_point(
        self,
        group_order: Optional[int] = None,
        points: Optional[List[Point]] = None,
    ) -> Dict[str, Any]:
        """Находит базовую точку G простого порядка q_sub (наибольший простой делитель N_E),
        корректно обрабатывая как циклические, так и нециклические группы через силовскую проекцию.
        """
        if group_order is None:
            info = self.compute_group_order()
            if info["order"] is None:
                raise ValueError("Не удалось определить точный порядок группы N_E")
            group_order = info["order"]

        if group_order <= 1:
            raise ValueError("Группа состоит только из бесконечно удалённой точки O")

        factors = factorize_full(group_order)
        q_sub = max(factors.keys())
        cofactor = group_order // q_sub

        # Выделяем часть порядка, взаимно простую с q_sub (N_E = q_sub^k * m_part)
        m_part = group_order
        while m_part % q_sub == 0:
            m_part //= q_sub

        def _project(pt: Point) -> Optional[Point]:
            cur = m_part * pt
            if cur.is_infinity:
                return None
            while True:
                nxt = q_sub * cur
                if nxt.is_infinity:
                    return cur
                cur = nxt

        candidates: List[Point] = []
        if points:
            candidates = [pt for pt in points if not pt.is_infinity]
            random.shuffle(candidates)

        G: Optional[Point] = None
        for P in candidates:
            cand = _project(P)
            if cand is not None:
                G = cand
                break

        if G is None:
            for _ in range(500):
                P = self.random_point()
                if P.is_infinity:
                    continue
                cand = _project(P)
                if cand is not None:
                    G = cand
                    break

        if G is None:
            raise RuntimeError("Не удалось найти базовую точку простого порядка")

        return {
            "base_point": G,
            "order": q_sub,
            "group_order": group_order,
            "cofactor": cofactor,
            "factors": factors,
            "is_crypto_good": (cofactor <= 4 and is_prime_num(q_sub)),
        }

    # -------------------------------------------------------------------------
    # 6. Алгоритмы задания эллиптических кривых для криптографии (ЛР №9)
    # -------------------------------------------------------------------------

    @classmethod
    def generate_random_with_point(
        cls,
        field: Finite | Galois,
        supersingular: bool = False,
        max_attempts: int = 1000,
    ) -> Tuple[EllipticCurve, Point]:
        """Алгоритм случайной генерации гладкой кривой и точки на ней (ЛР №9, Задача 1, с. 51)."""
        for _ in range(max_attempts):
            x = elem_random(field, include_zero=True)
            y = elem_random(field, include_zero=True)

            try:
                if field.p > 3:
                    a = elem_random(field, include_zero=True)
                    b = (y ** 2) - (x ** 3) - a * x
                    curve = cls(field, a=a, b=b, validate=True)
                elif field.p == 3:
                    a2 = elem_random(field, include_zero=False)
                    a4 = elem_random(field, include_zero=True)
                    a6 = (y ** 2) - (x ** 3) - a2 * (x ** 2) - a4 * x
                    curve = cls(field, a2=a2, a4=a4, a6=a6, validate=True)
                else:
                    if not supersingular:
                        a2 = elem_random(field, include_zero=True)
                        a6 = (y ** 2) + x * y - (x ** 3) - a2 * (x ** 2)
                        curve = cls(field, a2=a2, a6=a6, supersingular=False, validate=True)
                    else:
                        a3 = elem_random(field, include_zero=False)
                        a4 = elem_random(field, include_zero=True)
                        a6 = (y ** 2) + a3 * y - (x ** 3) - a4 * x
                        curve = cls(field, a3=a3, a4=a4, a6=a6, supersingular=True, validate=True)
            except ValueError:
                continue

            return curve, Point(x, y, curve=curve)

        raise RuntimeError("Не удалось сгенерировать гладкую кривую за отведённое число попыток")

    @classmethod
    def generate_crypto_curve(
        cls,
        field: Finite | Galois,
        max_cofactor: int = 4,
        max_attempts: int = 300,
    ) -> Dict[str, Any]:
        """Полный алгоритм генерации криптографически надёжной кривой и базовой точки G (ЛР №9, с. 50)."""
        best_fallback: Optional[Dict[str, Any]] = None

        for attempt in range(1, max_attempts + 1):
            curve, _ = cls.generate_random_with_point(field, supersingular=False)
            if elem_is_zero(curve.j_invariant()):
                continue

            order_info = curve.compute_group_order()
            n_e = order_info["order"]
            if n_e is None or n_e <= 2:
                continue
            if field.q > 7 and n_e == field.q:
                continue

            bp_info = curve.find_base_point(group_order=n_e)
            result = {
                "curve": curve,
                "order_info": order_info,
                "base_point": bp_info["base_point"],
                "base_order": bp_info["order"],
                "group_order": n_e,
                "cofactor": bp_info["cofactor"],
                "factors": bp_info["factors"],
                "attempts": attempt,
                "meets_criteria": bp_info["cofactor"] <= max_cofactor,
            }

            if bp_info["cofactor"] <= max_cofactor:
                return result

            if best_fallback is None or bp_info["cofactor"] < best_fallback["cofactor"]:
                best_fallback = result

        if best_fallback is not None:
            return best_fallback

        raise RuntimeError(f"Не удалось подобрать кривую над {field_name(field)}")

    # -------------------------------------------------------------------------
    # Строковое форматирование уравнения кривой
    # -------------------------------------------------------------------------

    def _fmt_coeff(self, elem: Element) -> str:
        s = str(elem)
        if isinstance(self.field, Galois) and ("+" in s or " " in s):
            return f"({s})"
        return s

    def equation_str(self) -> str:
        """Возвращает человекочитаемую запись уравнения кривой."""
        if self.p > 3:
            rhs = ["x³"]
            if not elem_is_zero(self.a4):
                c = self._fmt_coeff(self.a4)
                rhs.append("x" if c == "1" else f"{c}·x")
            if not elem_is_zero(self.a6):
                rhs.append(str(self.a6))
            return f"y² = {' + '.join(rhs)}"

        if self.p == 3:
            rhs = ["x³"]
            if not elem_is_zero(self.a2):
                c = self._fmt_coeff(self.a2)
                rhs.append("x²" if c == "1" else f"{c}·x²")
            if not elem_is_zero(self.a4):
                c = self._fmt_coeff(self.a4)
                rhs.append("x" if c == "1" else f"{c}·x")
            if not elem_is_zero(self.a6):
                rhs.append(str(self.a6))
            return f"y² = {' + '.join(rhs)}"

        if not self.supersingular:
            rhs = ["x³"]
            if not elem_is_zero(self.a2):
                c = self._fmt_coeff(self.a2)
                rhs.append("x²" if c == "1" else f"{c}·x²")
            if not elem_is_zero(self.a6):
                rhs.append(str(self.a6))
            return f"y² + x·y = {' + '.join(rhs)}"
        else:
            c3 = self._fmt_coeff(self.a3)
            lhs = "y² + y" if c3 == "1" else f"y² + {c3}·y"
            rhs = ["x³"]
            if not elem_is_zero(self.a4):
                c4 = self._fmt_coeff(self.a4)
                rhs.append("x" if c4 == "1" else f"{c4}·x")
            if not elem_is_zero(self.a6):
                rhs.append(str(self.a6))
            return f"{lhs} = {' + '.join(rhs)}"

    def __str__(self) -> str:
        return f"E({field_name(self.field)}): {self.equation_str()}"


# =============================================================================
# Пресеты кривых (все совместимы с оригинальными Finite и Galois)
# =============================================================================

CURVE_PRESETS: Dict[str, Dict[str, Any]] = {
    "Методичка ЛР5/ЛР8 — GF(5): y² = x³ + 2x + 4": {
        "p": 5, "m": 1, "a": 2, "b": 4, "supersingular": False,
        "description": "Классический пример из методички (с. 36, 41, 47): N_E = 7, P(2,4) имеет порядок 7.",
    },
    "Методичка ЛР6/ЛР7 — GF(7): y² = x³ + 2x + 3": {
        "p": 7, "m": 1, "a": 2, "b": 3, "supersingular": False,
        "description": "Пример удвоения и скалярного умножения (с. 41, 44): P(3,1), 2P = 5P = (3,6).",
    },
    "Методичка ЛР12 — GF(29): y² = x³ + 7x + 27": {
        "p": 29, "m": 1, "a": 7, "b": 27, "supersingular": False,
        "description": "Учебная криптографическая кривая (с. 61): G = (5, 19), порядок n = 29.",
    },
    "Методичка ЛР13 — GF(37): y² = x³ + 17x + 2": {
        "p": 37, "m": 1, "a": 17, "b": 2, "supersingular": False,
        "description": "Кривая для схемы ЭЦП (с. 64): G = (9, 25), порядок n = 37.",
    },
    "Демо GF(97): y² = x³ + 2x + 3": {
        "p": 97, "m": 1, "a": 2, "b": 3, "supersingular": False,
        "description": "Наглядная кривая над GF(97) для визуализации облака точек и подгрупп.",
    },
    "GF(2⁴) обычная: y² + xy = x³ + x² + 1": {
        "p": 2, "m": 4, "a2": "1", "a6": "1", "supersingular": False,
        "description": "Несуперсингулярная бинарная кривая над полем Галуа GF(2⁴).",
    },
    "GF(2⁵) обычная: y² + xy = x³ + x² + x": {
        "p": 2, "m": 5, "a2": "1", "a6": "x", "supersingular": False,
        "description": "Несуперсингулярная бинарная кривая над GF(2⁵) (32 элемента).",
    },
    "GF(2⁴) суперсингулярная: y² + y = x³ + x + 1": {
        "p": 2, "m": 4, "a3": "1", "a4": "1", "a6": "1", "supersingular": True,
        "description": "Суперсингулярная кривая характеристики 2 (j = 0) над GF(2⁴).",
    },
    "GF(3²) (char = 3): y² = x³ + x² + x + 1": {
        "p": 3, "m": 2, "a2": "1", "a4": "1", "a6": "1", "supersingular": False,
        "description": "Несуперсингулярная кривая характеристики 3 над GF(3²).",
    },
    "GF(3³) (char = 3): y² = x³ + 2x² + x + 1": {
        "p": 3, "m": 3, "a2": "2", "a4": "1", "a6": "1", "supersingular": False,
        "description": "Кривая характеристики 3 над полем Галуа GF(3³) (27 элементов).",
    },
    "GF(5²) (расширение p > 3): y² = x³ + x + 1": {
        "p": 5, "m": 2, "a": "1", "b": "1", "supersingular": False,
        "description": "Кривая в короткой форме Вейерштрасса над расширением GF(5²).",
    },
    "Крупное поле GF(10007): y² = x³ + 3x + 7 (BSGS)": {
        "p": 10007, "m": 1, "a": 3, "b": 7, "supersingular": False,
        "description": "Демонстрация вычисления порядка группы алгоритмом BSGS Шенкса–Местра на крупном поле.",
    },
    "Крупное поле GF(65537): y² = x³ + 5x + 11 (BSGS)": {
        "p": 65537, "m": 1, "a": 5, "b": 11, "supersingular": False,
        "description": "Демонстрация BSGS и поиска базовой точки G на 17-битном простом поле.",
    },
}
