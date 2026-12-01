import random
import itertools
from typing import List, Tuple
from core.utils import is_power_of_prime
from .field import Field

class Galois(Field):
    """Конечное поле многочленов GF*(q), q=p^m, p <= 29, m > 1, p - простое
    """
    def __init__(self, q: int):
        self.p, self.m = is_power_of_prime(q)
        self.q = q
        # Удобно по индексу подгрузить данные из файликов для простого p
        with open(f"./tables/minimal_irreducibles_{self.p}.txt") as f:
            self.irreducable = f.readlines()[self.m - 2].strip()
        
        
        self.devisor = self._to_coefficients(self.irreducable) # Неприводимый многочлен из таблицы
        # Константы, выровненные до размерности элемента нулями
        self.one = [0] * (self.m - 1) + [1] # Отдельно единица поля
        self.zero = [0] * self.m # Отдельно ноль поля
        
        self.g = self._find_primitive() # Примитивный элемент
        
        print("Неприводимый многочлен: ", self.irreducable)
        # print(self.devisor)
        
        
    def int_to_poly(self, num: int) -> List[int]:
        """Переводит целое число (0 <= num < p^m) в многочлен (p-ичная СС)"""
        if num >= self.q or num < 0:
            raise ValueError(f"Число {num} выходит за пределы поля GF({self.q})")
        coeffs = [0] * self.m
        for i in range(self.m - 1, -1, -1):
            coeffs[i] = num % self.p
            num //= self.p
        return coeffs

    def poly_to_int(self, poly: List[int]) -> int:
        """Переводит многочлен обратно в целое число"""
        res = 0
        for coef in poly:
            res = res * self.p + coef
        return res
        
    def pow(self, a: List[int], n: int) -> List[int]:
        """Возводит многочлен a в степень n в поле GF*(p^m) бинарным методом

        Аргументы:
            a (List[int]): Коэффициенты многочлена
            n (List[int]): Степень

        Возвращает:
            List[int]: Возведённый в степень многочлен
        """
        
        if not isinstance(n, int):
            raise TypeError("Степень должна быть целым числом")
        if n == 0:
            return self.one[:]
        
        result = self.one[:]
        base = a[:]
        # Похожая логика с конечным полем: битовые действия с n и перемножение на реализованных операциях
        while n > 0:
            if n & 1:
                result = self.multiplication(result, base)
            base = self.multiplication(base, base)
            n >>= 1
            
        return result
        
    def _factorize(self, n: int) -> List[int]:
        """Факторизация целочисленного значения. Вспомогательная операция для поиска примитивного
        элемента. По сути повторяется с тем же, что было в конечном поле.

        Аргументы:
            n (int): Само число

        Returns:
            List[int]: Список факторов
        """
        factors = []
        d = 2
        temp = n
        while d * d <= temp:
            if temp % d == 0:
                factors.append(d)
                while temp % d == 0:
                    temp //= d
            d += 1
        if temp > 1:
            factors.append(temp)
        return factors
        
    def find_subgroup_generator(self, q: int) -> List[int]:
        """Ищет генератор подгруппы

        Аргументы:
            q (int): Порядок подгруппы

        Исключения:
            ValueError: Некорректное q

        Возвращает:
            List[int]: Генератор подгруппы
        """
        if (self.q - 1) % q != 0:
            raise ValueError("q должно делить p^m - 1")
        
        cofactor = (self.q - 1) // q
        while True:
            h = self.get_rnd()
            g = self.pow(h, cofactor)
            if g != self.one:
                return g
        
    def _find_primitive(self) -> List[int]:
        """Находит примитивный элемент поля GF*(p^m). По аналогии с числами:
        факторизация порядка, проверка что случйно выбранный элемент удовлетворяет условиям.

        Возвращает:
            List[int]: Примитивный элемент
        """
        order = self.q - 1
        factors = self._factorize(order) # Факторизованный порядок
        
        # Перебор, пока хоть что-то не найдётся
        while True:
            candidate = self.get_rnd() # Случайный полином
            if candidate == self.one:
                continue
            is_primitive = True
            for prime in factors:
                # Проверка, что потенциальный элемент в каждой степени разложения порядка даёт 1
                if self.pow(candidate, order // prime) == self.one:
                    is_primitive = False
                    break
            if is_primitive:
                return candidate
        
    def _strip_polynom(self, poly: List[int]):
        while len(poly) > 1 and poly[0] == 0:
            poly.pop(0)
            
    def _adjust_polynom(self, poly: List[int]):
        while len(poly) < self.m:
            poly.insert(0, 0)
        
    def get_rnd(self) -> List[int]:
        """Случайный полином из поля GF(p^m)

        Возвращает:
            List[int]: Коэффициенты полинома
        """
        while True:
            # Формируются коэффициенты, ибо я избавился от реализации через память всех коэффициентов
            poly = [random.randint(0, self.p - 1) for _ in range(self.m)]
            if poly != self.zero:
                return poly
        
    def _reduce(self, coeffs: List[int]):
        """Выполняет деление многочлена на неприводимый многочлен и возвращает остаток
        (остаток сохраняется в переданный coeffs)

        Аргументы:
            coeffs (List[int]): Коэффициенты в порядке от старшего к младшему
        """
        
        # Очистка от лишних нулей слева
        self._strip_polynom(coeffs)
            
        # Пока степень делимого не меньше степени делителя
        while len(coeffs) >= len(self.devisor):
            
            # Старший коэффициент делимого
            lead = coeffs[0]
            for i in range(len(self.devisor)):
                coeffs[i] = (
                    (coeffs[i] - lead * self.devisor[i]) % self.p
                )
                
            # Удаление старшего члена
            coeffs.pop(0)
            
            # Очистка от ведущих нулей до нужного раз
            self._strip_polynom(coeffs)
                
        # Дополнение остатка нулями слева до размера элемента поля
        self._adjust_polynom(coeffs)
        
    def _to_coefficients(self, polynom: str) -> List[int]:
        """Переводит буквенное представление многочлена в список коэффициентов.

        Аргументы:
            polynom (str): Текстовое представление полинома
        
        Возвращает:
            List[int]: Список коэффициентов
        """
        polynom = map(str.strip, polynom.split("+"))
        coeffs = [0] * (self.m + 1)

        for i, x in enumerate(list(polynom)):
            # Жёский парсинг текста
            power = 0
            coef = 1
            if "*" in x:
                coef, x = map(str.strip, x.split("*"))
            if "^" in x:
                x, power = x.split("^")
            elif "x" in x:
                power = 1
            elif x.isdigit():
                coef = x
            # print(f"coef={coef}, x={x}, power={power}, {-1 * int(coef)}")

            # coeffs[len(coeffs) - int(power) - 1] = -1 * int(coef) % self.p
            coeffs[len(coeffs) - int(power) - 1] = int(coef)
            
        return coeffs
            
    def to_polynominal(self, coeffs: List[int]) -> str:
        """Переводит представление из коэффициентов в текстовый формат многочлена

        Аргументы:
            coeffs (List[int]): Список коэффициентов

        Возвращает:
            str: Текстовое представление
        """
        result = []
        n = len(coeffs)
        
        for i, coef in enumerate(coeffs):
            if coef == 0:
                continue
            
            power = n - i - 1
            if power == 0:
                result.append(str(coef))
            elif power == 1:
                result.append("x" if coef == 1 else f"{coef}x")
            # степень >= 2: x^k или kx^k
            else:
                result.append(f"x^{power}" if coef == 1 else f"{coef}x^{power}")
                
        if not(result):
            return "0"
        return " + ".join(result)
    
    def addition(self, poly1: List[int], poly2: List[int]) -> List[int]:
        coeffs = [0] * self.m # Удобно сразу обозначить размер для доступа по индексам
        for i in range(self.m):
            # Коэффициент при каждой степени в случае суммы равен сумме коэффициентов при той же степени слагаемых многочленов, взятые по модулю p
            coeffs[i] = (poly1[i] + poly2[i]) % self.p 
        return coeffs
    
    def subtraction(self, poly1: List[int], poly2: List[int]) -> List[int]:
        coeffs = self._poly_sub_raw(poly1, poly2)
        self._adjust_polynom(coeffs)
        return coeffs
    
    def multiplication(self, poly1: List[int], poly2: List[int]) -> List[int]:
        coeffs = self._poly_mul_raw(poly1, poly2)
        self._reduce(coeffs) # Возвращаемся в наше поле
        return coeffs
    
    def _divmod(self, poly1: List[int], poly2: List[int]) -> Tuple[List[int], List[int]]:
        """Осуществляет деление многочлена на многочлен. 

        Аргументы:
            poly1 (List[int]): Многочлен делимое
            poly2 (List[int]): Многочлен делитель

        Исключения:
            ZeroDivisionError: Деление на 0

        Возвразает:
            Tuple[List[int], List[int]]: Целую часть и остаток после деления
        """
        a = poly1[:]
        b = poly2[:]
        self._strip_polynom(a)
        self._strip_polynom(b)
        
        if not(a): a = [0]
        if not(b): b = [0]
        
        if b == [0]:
            raise ZeroDivisionError()
        
        # Если степень делимого больше делителя, можно вернуть и так
        if len(a) < len(b):
            return [0], a
        
        # Коэффициент при старшей степени делимого, чтобы гарантированно его обнулить
        lead = pow(b[0], self.p - 2, self.p)
        
        q = [0] * (len(a) - len(b) + 1)
        r = a[:]

        while len(r) >= len(b) and any(r):
            # Сдвиг для прямого обращения к индексам(коэффициентам)
            delta = len(r) - len(b)
            # Расчёт самого коэффициента, умножая r[0] на по сути его мультипликативное обратное
            coef = (r[0] * lead) % self.p
            # Присвоение этого самого коэффициента в целую часть от деления
            q[len(q) - 1 - delta] = coef
            
            # Вычисление коэффициентов в остатке с нормализацией
            for i in range(len(b)):
                r[i] = (r[i] - coef * b[i]) % self.p
                
            self._strip_polynom(r)
            
        self._strip_polynom(q)
        if not(q): q = [0]
        if not(r): r = [0]
        
        # q - целая часть. r - остаток.
        return q, r

    def _poly_sub_raw(self, a: List[int], b: List[int]) -> List[int]:
        n = max(len(a), len(b))
        a_pad = [0] * (n - len(a)) + a
        b_pad = [0] * (n - len(b)) + b
        res = [(a_pad[i] - b_pad[i]) % self.p for i in range(n)]
        self._strip_polynom(res)
        return res

    def _poly_mul_raw(self, a: List[int], b: List[int]) -> List[int]:
        if a == [0] or b == [0]:
            return [0]
        res = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                res[i + j] = (res[i + j] + x * y) % self.p
        self._strip_polynom(res)
        return res

    # def _extended_gcd(self, a: int, b: int) -> int:
    #     x0, x1, y0, y1 = 1, 0, 0, 1
    #     while b:
    #         q = a // b
    #         a, b = b, a % b
    #         x0, x1 = x1, x0 - q * x1
    #         y0, y1 = y1, y0 - q * y1
    #     return a, x0, y0
    
    
    def _extended_gcd(self, a: int, b: int) -> int:
        old_r, r = a[:], b[:]
        old_s, s = [1], [0]
        old_t, t = [0], [1]
        while r != [0]:
            div, mod = self._divmod(old_r, r)
            # q = div
            old_r, r = r, mod
            old_s, s = s, self._poly_sub_raw(old_s, self._poly_mul_raw(div, s))
            old_t, t = t, self._poly_sub_raw(old_t, self._poly_mul_raw(div, t))
        return old_r, old_s, old_t
    
    def inverse(self, poly: List[int]) -> List[int]:
        gcd, inv, _ = self._extended_gcd(poly, self.devisor)
        
        # Нормализация, если НОД оказался константой != 1
        lead_inv = pow(gcd[0], self.p - 2, self.p)
        inv = [(c * lead_inv) % self.p for c in inv]
        
        self._reduce(inv)
        self._adjust_polynom(inv)
        return inv