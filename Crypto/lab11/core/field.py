from typing import List
from abc import ABC, abstractmethod

class Field(ABC):
    """Абстрактный класс поля
    """
    g: int | List[int]
    p: int | List[int]
    q: int
    
    @abstractmethod
    def get_rnd(self, *args, **kwargs):
        """Cлучайный элемент из поля
        """
        pass
    
    def find_subgroup_generator(self, q: int):
        """Поиск генератора подгруппы GF(q)
        """
        pass
    
    @abstractmethod
    def _find_primitive(self):
        """Поиск образующего элемента"""
        pass
    
    @abstractmethod
    def pow(self, a, n):
        """Возведение в степень

        Аргументы:
            a (_type_): Основание
            n (_type_): Степень
        """
        pass