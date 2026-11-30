import json
import random
import math
from typing import List, Literal, Tuple
from core.field import Field
from element import Element

from utils import decode_text, encode_text, inverse, h
from constants import OUTPUT_DIR

class Elgamal:
    
    def __init__(self, field: Field):
        self.field = field
        self.ord = self.field.q - 1
        self.G: Element | None = None # Element(self.field.g, self.field)
        self.Y: Element | None = None
        self.a: int | None = None
        
    def genereate_keys(self):
        
        self.G = Element(self.field.g, self.field)
        self.a = random.randint(2, self.ord - 1)
        self.Y = self.G ** self.a
        
    def save_keys(self, pub_name: str = "pubkey", priv_name: str = "privkey"):
        """Сохраняет ключи на диск для последующего распространения и использования

        Аргументы:
            pub_name (str, optional): Имя файла, содержащего публичный ключ. По умолчанию "pubkey".
            priv_name (str, optional): Имя файла, содержащего приватный ключ. По умолчанию "privkey".
        """
        pub_data = {
            "G": self.G.value,
            "Y": self.Y.value,
            "P": self.ord
        }
        with open(f"{OUTPUT_DIR}/{pub_name}.json", "w", encoding="utf-8") as f:
            json.dump(pub_data, f, indent=4)
        with open(f"{OUTPUT_DIR}/{priv_name}.json", "w", encoding="utf-8") as f:
            json.dump({"a": self.a}, f, indent=4)

    def load_pubkey(self, pub_name: str = "pubkey"):
        """Загружает в экземпляр данные публичного ключа из файла

        Аргументы:
            pub_name (str, optional): Имя файла, содержащего публичный ключ. По умолчанию "pubkey".

        Исключения:
            KeyError: Ошибка файла с публичным ключом
        """
        try:
            with open(f"{OUTPUT_DIR}/{pub_name}.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.G = Element(data["G"], self.field)
                self.Y = Element(data["Y"], self.field)
                self.ord = data["P"]
        except (FileNotFoundError, KeyError):
            raise KeyError

    def load_privkey(self,  priv_name: str = "privkey"):
        """Загружает в экземпляр данные приватного ключа из файла

        Аргументы:
            priv_name (str, optional): Имя файла, содержащего приватный ключ. По умолчанию "privkey".

        Исключения:
            KeyError: Ошибка файла с приватным ключом
        """
        try:
            with open(f"{OUTPUT_DIR}/{priv_name}.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.a = data["a"]
        except (FileNotFoundError, KeyError):
            raise KeyError

    
    def sign(
        self,
        message: int,
        p: int | None = None
    ) -> Tuple[Element, int]:
        """Генерирует цифровую подпись сообщения M, переданного в закодированном (числовом) формате

        Аргументы:
            message (int): Десятичное представление сообщения
        """
        
        while True:
            # сеансовый ключ k должен быть взаимно обратным с порядком
            k = random.randint(2, self.ord - 1)
            if math.gcd(k, self.ord) == 1:
                break
            
        # Если p передали, значит без восстановления
        if p:
            hm = h(message, p)
            if not(1 <= hm < self.ord):
                raise ValueError("Десятичное представление сообщения не вмещается в порядок")
            
            R = self.G ** k
            R_int = int(R)
            
            k_inv = inverse(k, self.ord)
            S = (k_inv * (hm - self.a * R_int)) % self.ord
        else:
            if not(1 <= message < self.ord):
                raise ValueError("Десятичное представление сообщения не вмещается в порядок")
            
            S = self.G ** k
            R = message * int(self.Y ** k)
        return R, S
    
    
    def verify(
        self,
        message: int,
        signature: Tuple[int | Element, int | Element],
        p: int | None = None
    ) -> bool:
        if p:
            hm = h(message, p)
            R, S = signature
            R_int = int(R)
            V1 = (self.Y ** R_int) * (R ** S)
            V2 = self.G ** hm
            
            return V1 == V2
        R, S = signature
        R_elem = Element(R, self.field)
        
        S_inv = S ** -1
        S_inv_a = S_inv ** self.a
        
        m = S_inv_a * R_elem
        return int(m) == message