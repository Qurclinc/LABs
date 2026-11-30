from __future__ import annotations
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.element import Element
from core.finite import Finite
from core.galois import Galois
from utils import bin_pow

# Если установлен PyCryptodome (как в исходном проекте), используем его isPrime
try:
    from Crypto.Util.number import isPrime as _crypto_is_prime
except ImportError:
    _crypto_is_prime = None


# =============================================================================
# Обёртки поверх нетронутых Element / Finite / Galois
# =============================================================================

def field_degree(field: Finite | Galois) -> int:
    """Возвращает степень расширения m (1 для Finite, field.m для Galois)."""
    return field.m if isinstance(field, Galois) else 1


def field_name(field: Finite | Galois) -> str:
    """Красивое строковое имя поля: GF(p) или GF(p^m)."""
    if isinstance(field, Galois):
        return f"GF({field.p}^{field.m})"
    return f"GF({field.p})"


def elem_zero(field: Finite | Galois) -> Element:
    """Нулевой элемент заданного поля (без изменения класса Element)."""
    if isinstance(field, Galois):
        return Element(field.zero[:], field)
    return Element(0, field)


def elem_one(field: Finite | Galois) -> Element:
    """Единичный элемент заданного поля."""
    if isinstance(field, Galois):
        return Element(field.one[:], field)
    return Element(1, field)


def elem_is_zero(e: Element) -> bool:
    """Проверяет, равен ли элемент нулю своего поля."""
    if isinstance(e.field, Galois):
        return e.value == e.field.zero
    return e.value == 0


def elem_from_scalar(k: int, field: Finite | Galois) -> Element:
    """Создаёт константный элемент k * 1_F (удобно для коэффициентов 2, 3, 4, 27, 1728 в формулах)."""
    if isinstance(field, Galois):
        poly = [0] * field.m
        poly[-1] = k % field.p
        return Element(poly, field)
    return Element(k % field.p, field)


def elem_from_int(num: int, field: Finite | Galois) -> Element:
    """Создаёт элемент поля по целочисленному индексу 0 <= num < q."""
    if isinstance(field, Galois):
        return Element(field.int_to_poly(int(num) % field.q), field)
    return Element(int(num) % field.p, field)


def elem_random(field: Finite | Galois, include_zero: bool = True) -> Element:
    """Случайный элемент поля (с возможностью включения нуля, т.к. get_rnd() возвращает GF*)."""
    low = 0 if include_zero else 1
    return elem_from_int(random.randrange(low, field.q), field)


def elem_neg(e: Element) -> Element:
    """Аддитивное обратное (-e) через существующее вычитание в Element."""
    return elem_zero(e.field) - e


def elem_div(a: Element, b: Element) -> Element:
    """Деление a / b = a * b^(-1) через существующие операции Element с проверкой деления на 0."""
    if elem_is_zero(b):
        raise ZeroDivisionError("Деление на нулевой элемент поля")
    return a * (b ** -1)


def parse_element(val: Any, field: Finite | Galois) -> Element:
    """Приводит число, список коэффициентов, строку или Element к элементу поля.
    Для GF(p^m) понимает целое 0..q-1, многочлен ('x^2 + 2x + 1') и вектор ('1, 0, 2').
    """
    if isinstance(val, Element):
        if type(val.field) is not type(field) or val.field.q != field.q:
            raise TypeError("Элемент принадлежит другому полю")
        return val

    if isinstance(field, Finite):
        if isinstance(val, str):
            return Element(int(val.strip(), 0) % field.p, field)
        return Element(int(val) % field.p, field)

    # Расширенное поле Galois
    if isinstance(val, int):
        return Element(field.int_to_poly(val % field.q), field)

    if isinstance(val, list):
        poly = [int(c) % field.p for c in val]
        field._adjust_polynom(poly)
        return Element(poly, field)

    if isinstance(val, str):
        s = val.strip().replace(" ", "").replace("α", "x").replace("a", "x")
        if not s:
            raise ValueError("Пустое значение элемента поля")

        # Вариант 1: целое число (p-ичный код многочлена)
        if s.isdigit():
            num = int(s)
            if 0 <= num < field.q:
                return Element(field.int_to_poly(num), field)
            raise ValueError(f"Число {num} выходит за пределы [0, {field.q - 1}]")

        # Вариант 2: вектор коэффициентов через запятую
        if "," in s:
            raw = s.strip("()[]").split(",")
            nums = [int(c) % field.p for c in raw]
            if len(nums) > field.m:
                raise ValueError(f"Длина вектора превышает степень расширения m = {field.m}")
            field._adjust_polynom(nums)
            return Element(nums, field)

        # Вариант 3: символьный многочлен от x (x^2 + 2x + 1, x^2 + 2*x + 1 и т.п.)
        coeffs = [0] * field.m
        s = s.replace("-", "+-")
        terms = [t for t in s.split("+") if t]
        for term in terms:
            sign = 1
            if term.startswith("-"):
                sign = -1
                term = term[1:]
            if "x" in term:
                left, _, right = term.partition("x")
                left = left.rstrip("*")
                coef = int(left) if left else 1
                if right.startswith("^"):
                    power = int(right[1:])
                elif right == "":
                    power = 1
                else:
                    raise ValueError(f"Некорректный терм многочлена: {term}")
            else:
                coef = int(term)
                power = 0

            if power >= field.m:
                raise ValueError(f"Степень {power} должна быть меньше m = {field.m}")
            idx = field.m - 1 - power
            coeffs[idx] = (coeffs[idx] + sign * coef) % field.p

        return Element(coeffs, field)

    raise TypeError(f"Невозможно преобразовать {type(val)} в элемент поля")


# =============================================================================
# Теоретико-числовые алгоритмы для эллиптических кривых (ЛР №2, №5, №8, №9)
# =============================================================================

def is_prime_num(n: int) -> bool:
    """Проверка простоты числа (через Crypto.Util.number.isPrime или Миллер–Рабин)."""
    if n < 2:
        return False
    if _crypto_is_prime is not None:
        return bool(_crypto_is_prime(n))
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    if n in small:
        return True
    for p in small:
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        if a >= n:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def legendre_symbol(a: int, p: int) -> int:
    """Символ Лежандра (a / p) по критерию Эйлера (ЛР №2, Приложение А)."""
    a %= p
    if a == 0:
        return 0
    res = bin_pow(a, (p - 1) // 2, p)
    return -1 if res == p - 1 else res


def tonelli_shanks(a: int, p: int) -> Optional[Tuple[int, int]]:
    """Алгоритм Шенкса решения квадратичного сравнения x^2 = a (mod p) (ЛР №2, с. 16–17).

    Аргументы:
        a (int): Правая часть сравнения
        p (int): Нечётное простое число

    Возвращает:
        Optional[Tuple[int, int]]: Пара корней (x, p - x), либо (0, 0) при a == 0, либо None
    """
    a %= p
    if a == 0:
        return (0, 0)
    if legendre_symbol(a, p) != 1:
        return None
    if p % 4 == 3:
        r = bin_pow(a, (p + 1) // 4, p)
        return (r, p - r)

    # Шаг 1: выбрать квадратичный невычет n
    n = 2
    while legendre_symbol(n, p) != -1:
        n += 1

    # Шаг 2: разложить p - 1 = 2^e * q
    q, e = p - 1, 0
    while q % 2 == 0:
        q //= 2
        e += 1

    # Шаги 3–5: основной цикл алгоритма Шенкса
    y = bin_pow(n, q, p)
    r = e
    x = bin_pow(a, (q - 1) // 2, p)
    b = (a * x * x) % p
    x = (a * x) % p

    while b != 1:
        m = 1
        temp = (b * b) % p
        while temp != 1:
            temp = (temp * temp) % p
            m += 1
        t = bin_pow(y, 1 << (r - m - 1), p)
        y = (t * t) % p
        r = m
        x = (x * t) % p
        b = (b * y) % p

    return (x, p - x)


def trace_char2(el: Element) -> int:
    """Абсолютный след Tr(a) = sum_{i=0}^{m-1} a^(2^i) элемента в поле GF(2^m)
    (вычисляется напрямую через арифметику Element, не затрагивая класс Galois).
    """
    field = el.field
    m = field_degree(field)
    acc = elem_zero(field)
    cur = el
    for _ in range(m):
        acc = acc + cur
        cur = cur * cur
    return int(acc) & 1


def solve_quadratic_char2(c: Element) -> Optional[Tuple[Element, Element]]:
    """Решает уравнение Артина–Шрайера z^2 + z = c над полем характеристики 2 (GF(2) и GF(2^m)).
    Решения существуют тогда и только тогда, когда Tr(c) == 0.
    """
    field = c.field
    zero = elem_zero(field)
    one = elem_one(field)

    if elem_is_zero(c):
        return (zero, one)

    if isinstance(field, Finite):
        # В GF(2): z^2 + z == 0 для всех z, поэтому при c != 0 решений нет
        return None

    if trace_char2(c) != 0:
        return None

    m = field.m
    # Для нечётного m решение сразу даёт полуслед H(c) = sum_{i=0}^{(m-1)/2} c^(2^(2i))
    if m % 2 == 1:
        z = zero
        cur = c
        for _ in range((m + 1) // 2):
            z = z + cur
            cur = cur * cur
            cur = cur * cur
        return (z, z + one)

    # Для чётного m подбираем случайный элемент w с Tr(w) = 1
    while True:
        w = elem_random(field, include_zero=False)
        if trace_char2(w) == 1:
            break

    z = zero
    c_sum = c
    w_pow = w * w
    c_pow = c
    for _ in range(1, m):
        z = z + (c_sum * w_pow)
        c_pow = c_pow * c_pow
        c_sum = c_sum + c_pow
        w_pow = w_pow * w_pow

    return (z, z + one)


def _pollard_rho(n: int) -> int:
    """Ро-алгоритм Полларда для разложения крупных составных чисел."""
    if n % 2 == 0:
        return 2
    while True:
        c = random.randrange(1, n)
        x = random.randrange(2, n)
        y = x
        d = 1
        while d == 1:
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = math.gcd(abs(x - y), n)
        if d != n:
            return d


def factorize_full(n: int) -> Dict[int, int]:
    """Каноническое разложение натурального числа n на простые множители {p_i: k_i}."""
    factors: Dict[int, int] = {}
    if n <= 1:
        return factors

    for d in (2, 3, 5):
        while n % d == 0:
            factors[d] = factors.get(d, 0) + 1
            n //= d

    d, step = 7, 4
    while d * d <= n and d <= 10000:
        while n % d == 0:
            factors[d] = factors.get(d, 0) + 1
            n //= d
        d += step
        step = 6 - step

    stack = [n] if n > 1 else []
    while stack:
        curr = stack.pop()
        if curr == 1:
            continue
        if is_prime_num(curr):
            factors[curr] = factors.get(curr, 0) + 1
        else:
            div = _pollard_rho(curr)
            stack.append(div)
            stack.append(curr // div)

    return dict(sorted(factors.items()))


def get_max_degree(p: int) -> int:
    """Определяет максимальную степень расширения m, доступную в ./tables/minimal_irreducibles_{p}.txt."""
    base_dir = Path(__file__).resolve().parent.parent.parent
    table_path = base_dir / "tables" / f"minimal_irreducibles_{p}.txt"
    if not table_path.exists():
        return 1
    with open(table_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    return len(lines) + 1
