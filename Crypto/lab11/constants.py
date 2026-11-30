import os
from pathlib import Path

OUTPUT_DIR = Path("./out")
if not OUTPUT_DIR.exists():
    os.mkdir(OUTPUT_DIR)
    
ALPHABET = {
    "rus": "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ ",
    "eng": "ABCDEFGHIJKLMNOPQRSTUVWXYZ "
}