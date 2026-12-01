import os
from typing import Literal
import random
from Crypto.Util.number import isPrime

from constants import ALPHABET
import requests

URL = "http://127.0.0.1:8000/api"

def encode_text(text: str, lang: Literal["rus", "eng"]) -> int:
    """Переводит текст сообщения в его десятичное представление. Работает по приниципу перевода
    систем счисления

    Аргументы:
        text (str): Исходный текст
        lang (Literal["rus", "eng"]): Язык текста

    Исключения:
        KeyError: Передан некорректный язык

    Возвращает:
        int: Десятичное представление сообщения
    """
    if lang not in ["rus", "eng"]:
        raise KeyError
    abc = ALPHABET[lang]
    base = len(abc) + 1 # Основание
    l = len(text) - 1
    result = 0
    for i, ch in enumerate(text):
        result += base ** (l - i) * (abc.index(ch) + 1)
        # print(f"{base}^{l - i} * {abc.index(ch) + 1}")
    return result

def decode_text(number: int, lang: Literal["rus", "eng"]):
    """Переводит десятичное представления сообщения обратно в текст. Тоже работает по приниципу 
    перевода систем счисления

    Аргументы:
        number (str): Десятичное представление
        lang (Literal["rus", "eng"]): Язык текста

    Исключения:
        KeyError: Передан некорректный язык

    Возвращает:
        str: Строковое представление сообщения
        """
    if lang not in ["rus", "eng"]:
        raise KeyError
    abc = ALPHABET[lang]
    base = len(abc) + 1
    result = []
    while number > 0:
        result.append(number % base)
        number //= base
    return "".join(abc[i - 1] for i in result[::-1])

def h(number: int, p: int) -> int:
    """Учебная хеш-функция

    Аргументы:
        number (int): Десятичное представление хешируемых данных
        p (int): Простое число, необходимое для алгоритма

    Исключения:
        ValueError: Передано не простое p

    Возвращает:
        int: Хеш-сумма данных
    """
    if not(isPrime(p)):
        raise ValueError("p - не простое число")
    result = 0
    h0 = len(str(number)) # За h0 берётся количество десятичных разрядов
    prev = h0 # Дабы не тянуть весь список, лучше хранить просто предыдущее значение
    while number > 0:
        Mi = number % 10 # Самый младший разряд числа
        number //= 10 # Сразу отбрасываем его
        # print(f"{Mi} + 2 * {prev} + 1")
        result = bin_pow((Mi + 2 * prev + 1), 2, p - 1) # hi = (Mi + 2*h0 + 1)^2 mod (p - 1)
        prev = result # Перезапись предыдущего
    return result + 1 # h(M) = hn + 1

def R(m: int):
    """Функция избыточности для восстановления сообщения

    Аргументы:
        m (int): Сообщение, закодированное в число
    """
    return 3 * m + 4

def rev_R(data: int):
    """Обращает функцию избыточности R

    Аргументы:
        data (int): Потенциальное сообщение с избыточностью
        
    """
    result = (data - 4) // 3
    return result

def bin_pow(a: int, n: int, m: int) -> int:
    """Бинарное возведение числа a в степень n по модулю m.
    Обращается к API эндпоинту из лаб. работы №5!

    Аргументы:
        a (int): Основание
        n (int): Степень
        m (int): Модуль

    Возвращает:
        int: a^n mod m
    """
    if n == 0:
        return 1
    
    a %= m # Чтобы наверняка было в поле
    result = 1
    base = a
    while n > 0:
        if n & 1: # Можно работать с битами напрямую, без конвертаций
            result = (result * base) % m
        base = (base * base) % m
        n >>= 1 # И просто делать сдвиги
    return result

def _extended_gcd(a: int, b: int) -> int:
        x0, x1, y0, y1 = 1, 0, 0, 1
        while b:
            q = a // b
            a, b = b, a % b
            x0, x1 = x1, x0 - q * x1
            y0, y1 = y1, y0 - q * y1
        return a, x0, y0

def inverse(a: int, m: int):
    """Мультипликативное обратное для a по модулю m.

    Аргументы:
        a (int): Число
        m (int): Модуль

    Возвращает:
        int: Мультпликативное обратное
    """
    # Да, дублировал код и не переиспользовал в field. Решил, что пусть Поля будут более независимы от внешних сущностей
    _, inv, _ = _extended_gcd(a, m)
    
    return inv % m

# def verify_primality(n: int) -> bool:
#     """Проверяет простоту числа используя три вероятностных теста: Ферма, Соловея-Штрассена и Рабина-Миллера.
#     Обращается к API эндпоинту из лаб. работы №5!

#     Аргументы:
#         n (int): Целое число

#     Возвращает:
#         bool: Простое ли число
#     """
#     payload = {"n": str(n), "k": 10} 
#     results = []
#     for r in [
#         requests.post(f"{URL}/ferm", json=payload),
#         requests.post(f"{URL}/strassen", json=payload),
#         requests.post(f"{URL}/rabin", json=payload),
#     ]:
#         results.append(r.json())
#     return all(results)

# def get_primitive_root(n: int, rnd: bool = False):
#     onlysingle = not(rnd)
#     payload = {"n": str(n), "onlysingle": onlysingle}
#     response = requests.post(f"{URL}/primitiveroot", json=payload)
#     if rnd:
#         return random.choice(response.json())
#     return response.json()[0]

def clear():
    os.system("cls" if os.name == "nt" else "clear")