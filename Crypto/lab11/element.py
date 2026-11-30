from typing import Any
from core.field import Field
from core.finite import Finite
from core.galois import Galois

class Element:
    """Класс, обозначающий в общем случае элемент какого-либо из полей
    """
    
    def __init__(self, value: Field, field: Finite | Galois):
        self.field = field
        self.value = value
    
    def _is_forbidden(self, other: Any):
        return type(self.field) != type(other.field)
    
    def __int__(self):
        if isinstance(self.field, Finite):
            return self.value
        elif isinstance(self.field, Galois):
            return self.field.poly_to_int(self.value)
            # value = 0
            # l = len(self.value)
            # for n, c in enumerate(self.value):
            #     value += c * self.field.p ** (l - n - 1)
            # return value
    
    def __add__(self, other: "Element"):
        if self._is_forbidden(other):
            raise TypeError
        
        if isinstance(self.field, Finite):
            new_value = (self.value + other.value) % self.field.p
        elif isinstance(self.field, Galois):
            new_value = self.field.addition(self.value, other.value)
        
        new_elem = Element(new_value, self.field)
        return new_elem
    
    def __sub__(self, other: Element):
        if self._is_forbidden(other):
            raise TypeError
        
        if isinstance(self.field, Finite):
            new_value = (self.value - other.value) % self.field.p
        elif isinstance(self.field, Galois):
            new_value = self.field.subtraction(self.value, other.value)
        
        new_elem = Element(new_value, self.field)
        return new_elem
    
    def __mul__(self, other: "Element"):
        if self._is_forbidden(other):
            raise TypeError
        
        if isinstance(self.field, Finite):
            new_value = (self.value * other.value) % self.field.p
        elif isinstance(self.field, Galois):
            new_value = self.field.multiplication(self.value, other.value)
        
        new_elem = Element(new_value, self.field)
        return new_elem
    
    def __pow__(self, other: int | "Element"):
        if isinstance(other, int):
            if other == -1:
                new_value = self.field.inverse(self.value)
            elif other >= 0:
                new_value = self.field.pow(self.value, other)
            else:
                raise ValueError("Степень должна быть положительной")
        elif isinstance(other.field, Finite):
            new_value = self.field.pow(self.value, other.value)
        
        new_elem = Element(new_value, self.field)
        return new_elem
    
    def __eq__(self, other: "Element"):
        return self.value == other.value
    
    def __ne__(self, other: "Element"):
        return not(self == other)
    
    def __str__(self):
        """Текстовое представление элемента для родного print в зависимости от типа элемента"""
        if isinstance(self.field, Galois):
            return self.field.to_polynominal(self.value)
        if isinstance(self.field, Finite):
            return str(self.value)