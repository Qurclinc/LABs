import json
import random
import math
from typing import List, Literal, Tuple
from core.field import Field
from core.galois import Galois
from element import Element

from utils import R, rev_R, inverse, h
from constants import OUTPUT_DIR

from Crypto.Util.number import isPrime

class NR:
    
    def __init__(self, field: Field):
        self.field = field
        self.ord = self.field.q - 1
        self.G: Element | None = None # Element(self.field.g, self.field)
        self.Y: Element | None = None
        self.a: int | None = None
        self.q: int | None = None
        
    def genereate_keys(self):
        
        while True:
            q = random.randint(3, self.ord - 1)
            if self.ord % q == 0 and isPrime(q):
                self.q = q
                break
            
        self.G = Element(self.field.find_subgroup_generator(q), self.field)
        self.a = random.randint(1, self.q - 1)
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
            "P": self.ord,
            "Q": self.q, # Выбранную подгруппу тоже хотелось бы знать
            "q": self.field.q  # q, для размерность поля при загрузке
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
                self.q = data["Q"]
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
            k = random.randint(1, self.q - 1)
            if math.gcd(k, self.q) == 1:
                break
            
        RM = R(message) # Сообщение с избыточностью
        if not(1 <= RM < self.ord):
            raise ValueError("Десятичное представление сообщения не вмещается в порядок")
        
        if isinstance(self.field, Galois):
            RM = Element(self.field.int_to_poly(RM), self.field)
            
        GK = self.G ** k
        r = (GK ** -1) * RM
        r_int = int(r)
        s = (k - self.a * r_int) % self.q
        return (r, s)
    
    
    def verify(
        self,
        signature: Tuple[int | Element, int | Element],
    ) -> bool:
        r, s = signature
        u = (self.G ** s) * (self.Y ** int(r))
        RM = u * r
        M = rev_R(int(RM))
        return M