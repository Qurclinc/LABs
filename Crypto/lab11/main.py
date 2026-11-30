import json
from elgamal import Elgamal
from element import Element
from core.finite import Finite
from core.galois import Galois
from constants import OUTPUT_DIR
from utils import clear, encode_text, decode_text


def choose_lang() -> str:
    """Вынесенная функция для выбора языка с клавиатуры"""
    lang = ""
    while lang not in ("R", "E"):
        lang = input("Выберите язык ([E]ng/[R]us): ").upper()
    return "eng" if lang == "E" else "rus"


def choose_field():
    """Выбор типа поля (числа или многочлены) и его инициализация"""
    print("============================")
    print("Выберите тип поля:")
    print("1) Конечное поле чисел GF(p)")
    print("2) Поле многочленов Галуа GF(p^m)")
    print("============================")
    f_type = input("$ ")
    
    if f_type == "1":
        p = int(input("Введите простое число p: "))
        return Finite(p)
    elif f_type == "2":
        q = input("Введите порядок поля q = p^m (например, 16 или 27): ")
        return Galois(int(eval(q)))
    else:
        raise ValueError("Неверный тип поля")


def load_field_from_pubkey(pub_name: str = "pubkey"):
    """Автоматически определяет и восстанавливает поле из файла публичного ключа"""
    with open(f"{OUTPUT_DIR}/{pub_name}.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    
    q = data["q"]
    # Если G в json — это список, значит это поле Галуа, иначе — поле чисел
    if isinstance(data["G"], list):
        field = Galois(q)
    else:
        field = Finite(q)
        
    eg = Elgamal(field)
    eg.load_pubkey(pub_name)
    return eg


def menu():
    clear()
    print("============================")
    print("1) Сгенерировать новые ключи")
    print("2) Написать и подписать сообщение")
    print("3) Проверить подпись")
    print("...")
    print("0) Выход")
    print("============================")
    print("$ ", end="")


def submenu():
    clear()
    print("============================")
    print("1) С восстановлением (подписывается само M)")
    print("2) Без восстановления (подписывается хеш h(M))")
    print("...")
    print("0) Назад")
    print("============================")
    print("$ ", end="")


def main():
    while True:
        menu()
        try:
            choice = int(input())
        except ValueError:
            continue

        match choice:
            case 1:
                try:
                    field = choose_field()
                    eg = Elgamal(field)
                    eg.genereate_keys()
                    eg.save_keys()
                    print(f"Ключи успешно сгенерированы и сохранены (Порядок группы: {eg.ord})")
                    del eg
                except (TypeError, ValueError) as ex:
                    print(f"Ошибка параметров поля: {ex}")

            case 2:
                submenu()
                subchoice = int(input())
                if subchoice == 0:
                    print("Назад...")
                    continue

                try:
                    eg = load_field_from_pubkey()
                    eg.load_privkey()
                except (FileNotFoundError, KeyError):
                    print("Ошибка загрузки ключей. Сначала сгенерируйте их (пункт 1)")
                    input()
                    continue

                message = input("Введите сообщение: ")
                lang = choose_lang()
                encoded_msg = encode_text(message, lang=lang)
                
                p = int(input("Введите простое p (для функции h(M)): ")) if subchoice == 2 else None
                msg_name = input("Введите название файла для сохранения сообщения: ")
                sign_name = input("Введите название файла для сохранения подписи: ")

                try:
                    R, S = eg.sign(encoded_msg, p=p)
                    
                    # Сохраняем исходное сообщение (как в RSA)
                    with open(f"{OUTPUT_DIR}/{msg_name}", "w", encoding="utf-8") as f_msg:
                        f_msg.write(message)
                        
                    # Сохраняем пару (R, S) в JSON, так как R может быть многочленом (списком)
                    sign_data = {"R": R.value, "S": S}
                    with open(f"{OUTPUT_DIR}/{sign_name}.json", "w", encoding="utf-8") as f_sign:
                        json.dump(sign_data, f_sign, indent=4)
                        
                    print(f"Сообщение сохранено и подписано! R = {R}, S = {S}")
                except ValueError as ex:
                    print(f"Ошибка при подписании: {ex}")
                del eg

            case 3:
                submenu()
                subchoice = int(input())
                if subchoice == 0:
                    print("Назад...")
                    continue

                try:
                    eg = load_field_from_pubkey()
                except (FileNotFoundError, KeyError):
                    print("Ошибка файла с публичным ключом")
                    input()
                    continue

                lang = choose_lang()
                p = int(input("Введите простое p (для функции h(M)): ")) if subchoice == 2 else None
                msg_name = input("Введите название файла для чтения сообщения: ")
                sign_name = input("Введите название файла для чтения подписи: ")

                try:
                    with (
                        open(f"{OUTPUT_DIR}/{msg_name}", "r", encoding="utf-8") as f_msg,
                        open(f"{OUTPUT_DIR}/{sign_name}.json", "r", encoding="utf-8") as f_sign
                    ):
                        M = encode_text(f_msg.read(), lang=lang)
                        sign_data = json.load(f_sign)
                        
                        # Восстанавливаем R как Element того же поля
                        R = Element(sign_data["R"], eg.field)
                        S = sign_data["S"]

                        is_valid, msg = eg.verify((R, S), M, p=p)
                        # if is_valid:
                        #     print(f"Исходное сообщение: {M}")
                        #     print(f"Восстановленное сообщение: {msg}")
                        print("Подпись совпадает" if is_valid else "Подпись отличается")
                except FileNotFoundError:
                    print("Отсутствует файл сообщения или подписи. Перепроверьте название")
                except ValueError as ex:
                    print(f"Ошибка данных: {ex}")
                del eg

            case 0:
                print("Выход...")
                break

            case _:
                print("Неизвестная команда")
        input("Нажмите Enter для продолжения...")


if __name__ == "__main__":
    main()