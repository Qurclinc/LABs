from __future__ import annotations
import math
from typing import Optional, Tuple, TYPE_CHECKING

from core.element import Element
from .helpers import factorize_full

if TYPE_CHECKING:
    from .elliptic_curve import EllipticCurve


class Point:
    """Точка эллиптической кривой E(F) над конечным полем GF(p) или GF(p^m).
    Поддерживает аффинные точки (x, y) и бесконечно удалённую точку O (нейтральный элемент группы).
    """

    # Глобальный счётчик
    _i = 0

    def __init__(
        self,
        x: Optional[Element],
        y: Optional[Element],
        curve: Optional[EllipticCurve] = None,
        is_infinity: bool = False,
    ):
        """Инициализация точки эллиптической кривой.

        Аргументы:
            x (Optional[Element]): Координата x (None для бесконечно удалённой точки O)
            y (Optional[Element]): Координата y (None для бесконечно удалённой точки O)
            curve (Optional[EllipticCurve]): Ссылка на кривую, которой принадлежит точка
            is_infinity (bool): Флаг бесконечно удалённой точки O
        """
        self.is_infinity = is_infinity or (x is None and y is None)
        self.x = None if self.is_infinity else x
        self.y = None if self.is_infinity else y
        self.curve = curve

        # Для наименований сделал инкремент такой, что каждая новосозданная точка получает уникальное имя
        Point._i += 1
        self.i = Point._i

    @classmethod
    def infinity(cls, curve: Optional[EllipticCurve] = None) -> Point:
        """Создаёт бесконечно удалённую точку O (нейтральный элемент аддитивной группы E(F))."""
        return cls(None, None, curve=curve, is_infinity=True)

    def _ensure_curve(self, other: Optional[Point] = None) -> EllipticCurve:
        """Проверяет привязку точки (и второй точки при бинарной операции) к одной кривой."""
        curve = self.curve or (other.curve if other is not None else None)
        if curve is None:
            raise ValueError("Для групповых операций точка должна быть привязана к кривой")
        if other is not None and other.curve is not None and other.curve is not curve:
            if other.curve.signature() != curve.signature():
                raise ValueError("Точки принадлежат разным эллиптическим кривым")
        return curve

    def __neg__(self) -> Point:
        """Возвращает противоположную (симметричную) точку -P такую, что P + (-P) = O."""
        if self.is_infinity:
            return Point.infinity(self.curve)
        return self._ensure_curve().negate(self)

    def double(self) -> Point:
        """Операция удвоения точки 2P = P + P (ЛР №6)."""
        if self.is_infinity:
            return Point.infinity(self.curve)
        return self._ensure_curve().double(self)

    def __add__(self, other: Point) -> Point:
        """Операция сложения точек P + Q (ЛР №6).

        Аргументы:
            other (Point): Вторая точка

        Возвращает:
            Point: Сумма точек R = P + Q
        """
        if not isinstance(other, Point):
            return NotImplemented
        return self._ensure_curve(other).add(self, other)

    def __sub__(self, other: Point) -> Point:
        """Операция вычитания точек: P - Q = P + (-Q)."""
        if not isinstance(other, Point):
            return NotImplemented
        return self + (-other)

    def __mul__(self, other: int) -> Point:
        """Операция умножения точки на скаляр kP двоичным методом Double-and-Add (ЛР №7, с. 44).

        Аргументы:
            other (int): Целый скаляр k

        Возвращает:
            Point: Точка kP
        """
        if not isinstance(other, int):
            return NotImplemented

        curve = self._ensure_curve()
        k = other
        if k == 0 or self.is_infinity:
            return Point.infinity(curve)

        if k < 0:
            base = -self
            k = -k
        else:
            base = self

        # Бинарный алгоритм скалярного умножения справа налево по битам k
        result = Point.infinity(curve)
        addend = base
        while k > 0:
            if k & 1:
                result = result + addend
            addend = addend.double()
            k >>= 1
        return result

    def __rmul__(self, other: int) -> Point:
        """Поддержка записи k * P наряду с P * k."""
        return self.__mul__(other)

    def get_order(self, known_group_order: Optional[int] = None) -> int:
        """Определение порядка точки n (наименьшее натуральное n: nP = O).
        Использует алгоритм «малых и больших шагов» Шенкса (BSGS) по оценке Хассе
        (ЛР №8, с. 46–47 методички). При передаче known_group_order применяет быстрый
        перебор делителей по теореме Лагранжа.

        Аргументы:
            known_group_order (Optional[int]): Известный порядок группы N_E (опционально)

        Возвращает:
            int: Точный порядок точки P
        """
        if self.is_infinity:
            return 1

        curve = self._ensure_curve()

        # Быстрый путь по теореме Лагранжа, если порядок группы уже известен
        if known_group_order is not None and known_group_order > 0:
            if (known_group_order * self).is_infinity:
                n = known_group_order
                for prime in factorize_full(n).keys():
                    while n % prime == 0 and ((n // prime) * self).is_infinity:
                        n //= prime
                return n

        # Алгоритм ЛР №8 (BSGS):
        # 1) N1 = q + 1 + floor(2*sqrt(q)), m = ceil(sqrt(N1))
        q = curve.field.q
        n1 = q + 1 + math.isqrt(4 * q)
        m = math.isqrt(n1)
        if m * m < n1:
            m += 1

        # 2) Таблица пар (tP -> t) для t = 1, 2, ..., m
        baby_steps = {}
        cur = Point.infinity(curve)
        for t in range(1, m + 1):
            cur = cur + self
            if cur.is_infinity:
                return t
            if cur not in baby_steps:
                baby_steps[cur] = t

        # 3) Большой шаг Q = -mP
        giant_step = -(m * self)

        # 4–5) Ищем первое совпадение R = tP при R = -i*m*P => (i*m + t)P = O
        r_point = Point.infinity(curve)
        for i in range(0, m + 1):
            if r_point in baby_steps:
                return m * i + baby_steps[r_point]
            r_point = r_point + giant_step

        raise RuntimeError("Не удалось определить порядок точки алгоритмом BSGS")

    def coords_int(self) -> Optional[Tuple[int, int]]:
        """Целочисленные координаты (int(x), int(y)) для отрисовки в декартовой системе."""
        if self.is_infinity or self.x is None or self.y is None:
            return None
        return (int(self.x), int(self.y))

    def short_str(self) -> str:
        """Компактная запись координат без префикса P{i}: 'O' или '(x; y)'."""
        if self.is_infinity:
            return "O"
        return f"({self.x}; {self.y})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Point):
            return False
        if self.is_infinity and other.is_infinity:
            return True
        if self.is_infinity != other.is_infinity:
            return False
        return self.x == other.x and self.y == other.y

    def __ne__(self, other: object) -> bool:
        return not (self == other)

    def __hash__(self) -> int:
        # Хешируем через int(x), int(y) — работает с оригинальным Element без добавления __hash__ в Element
        if self.is_infinity:
            return hash(("O",))
        return hash((int(self.x), int(self.y)))

    def __str__(self) -> str:
        if self.is_infinity:
            return "O"
        return f"P{self.i}({self.x}; {self.y})"

    def __repr__(self) -> str:
        return f"Point({self.short_str()})"
