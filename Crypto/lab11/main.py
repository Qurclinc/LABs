import json
from elgamal import Elgamal
from nr import NR
from element import Element
from core.finite import Finite
from core.galois import Galois
from constants import OUTPUT_DIR
from utils import clear, encode_text, decode_text


NR_PUB = "nr_pubkey"
NR_PRIV = "nr_privkey"
EG_PUB = "pubkey"
EG_PRIV = "privkey"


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


def load_scheme_from_pubkey(use_nr: bool):
    """Определяет поле и загружает нужную схему (NR или Elgamal) из файла публичного ключа"""
    pub_name = NR_PUB if use_nr else EG_PUB
    with open(f"{OUTPUT_DIR}/{pub_name}.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    q = data["q"]
    if isinstance(data["G"], list):
        field = Galois(q)
    else:
        field = Finite(q)

    scheme = NR(field) if use_nr else Elgamal(field)
    scheme.load_pubkey(pub_name)
    return scheme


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
    print("1) С восстановлением (Nyberg-Rueppel, NR)")
    print("2) Без восстановления (Эль-Гамаль, хеш h(M))")
    print("...")
    print("0) Назад")
    print("============================")
    print("$ ", end="")


def ask_subchoice() -> int:
    submenu()
    try:
        return int(input())
    except ValueError:
        return -1


def main():
    while True:
        menu()
        try:
            choice = int(input())
        except ValueError:
            continue

        match choice:
            case 1:
                subchoice = ask_subchoice()
                if subchoice == 0:
                    continue
                if subchoice not in (1, 2):
                    print("Неверный выбор режима")
                    input("Нажмите Enter для продолжения...")
                    continue

                try:
                    field = choose_field()
                    if subchoice == 1:
                        cr = NR(field)
                        cr.genereate_keys()
                        cr.save_keys(NR_PUB, NR_PRIV)
                        print(
                            f"Ключи NR сгенерированы и сохранены "
                            f"(Порядок поля: {cr.ord}, подгруппа q: {cr.q})"
                        )
                    else:
                        eg = Elgamal(field)
                        eg.genereate_keys()
                        eg.save_keys(EG_PUB, EG_PRIV)
                        print(f"Ключи ElGamal сгенерированы и сохранены (Порядок группы: {eg.ord})")
                except (TypeError, ValueError) as ex:
                    print(f"Ошибка параметров поля: {ex}")

            case 2:
                subchoice = ask_subchoice()
                if subchoice == 0:
                    continue
                if subchoice not in (1, 2):
                    print("Неверный выбор режима")
                    input("Нажмите Enter для продолжения...")
                    continue

                use_nr = subchoice == 1
                try:
                    scheme = load_scheme_from_pubkey(use_nr=use_nr)
                    scheme.load_privkey(NR_PRIV if use_nr else EG_PRIV)
                except (FileNotFoundError, KeyError):
                    print("Ошибка загрузки ключей. Сначала сгенерируйте их для выбранного режима (пункт 1)")
                    input("Нажмите Enter для продолжения...")
                    continue

                message = input("Введите сообщение: ")
                lang = choose_lang()
                encoded_msg = encode_text(message, lang=lang)

                try:
                    if use_nr:
                        sign_name = input("Введите название файла для сохранения подписи: ")
                        R_sig, S_sig = scheme.sign(encoded_msg)

                        sign_data = {"R": R_sig.value, "S": S_sig}
                        with open(f"{OUTPUT_DIR}/{sign_name}.json", "w", encoding="utf-8") as f_sign:
                            json.dump(sign_data, f_sign, indent=4)

                        print(f"Сообщение подписано (NR, встроено в подпись)! R = {R_sig}, S = {S_sig}")
                    else:
                        p = int(input("Введите простое p (для функции h(M)): "))
                        msg_name = input("Введите название файла для сохранения сообщения: ")
                        sign_name = input("Введите название файла для сохранения подписи: ")
                        R_sig, S_sig = scheme.sign(encoded_msg, p=p)

                        with open(f"{OUTPUT_DIR}/{msg_name}", "w", encoding="utf-8") as f_msg:
                            f_msg.write(message)

                        sign_data = {"R": R_sig.value, "S": S_sig}
                        with open(f"{OUTPUT_DIR}/{sign_name}.json", "w", encoding="utf-8") as f_sign:
                            json.dump(sign_data, f_sign, indent=4)

                        print(f"Сообщение сохранено и подписано (ElGamal)! R = {R_sig}, S = {S_sig}")
                except ValueError as ex:
                    print(f"Ошибка при подписании: {ex}")

            case 3:
                subchoice = ask_subchoice()
                if subchoice == 0:
                    continue
                if subchoice not in (1, 2):
                    print("Неверный выбор режима")
                    input("Нажмите Enter для продолжения...")
                    continue

                use_nr = subchoice == 1
                try:
                    scheme = load_scheme_from_pubkey(use_nr=use_nr)
                except (FileNotFoundError, KeyError):
                    print("Ошибка файла с публичным ключом. Сначала сгенерируйте ключи для выбранного режима")
                    input("Нажмите Enter для продолжения...")
                    continue

                lang = choose_lang()

                try:
                    if use_nr:
                        sign_name = input("Введите название файла для чтения подписи: ")
                        with open(f"{OUTPUT_DIR}/{sign_name}.json", "r", encoding="utf-8") as f_sign:
                            sign_data = json.load(f_sign)

                        R_sig = Element(sign_data["R"], scheme.field)
                        S_sig = sign_data["S"]

                        recovered_m = scheme.verify((R_sig, S_sig))
                        if recovered_m is None or recovered_m is False:
                            print("Подпись недействительна (проверка избыточности не пройдена)")
                        else:
                            decoded_text = decode_text(recovered_m, lang=lang)
                            print("Подпись верна!")
                            print(f"Восстановленное число M: {recovered_m}")
                            print(f"Восстановленное сообщение: {decoded_text}")
                    else:
                        p = int(input("Введите простое p (для функции h(M)): "))
                        msg_name = input("Введите название файла для чтения сообщения: ")
                        sign_name = input("Введите название файла для чтения подписи: ")

                        with (
                            open(f"{OUTPUT_DIR}/{msg_name}", "r", encoding="utf-8") as f_msg,
                            open(f"{OUTPUT_DIR}/{sign_name}.json", "r", encoding="utf-8") as f_sign,
                        ):
                            M = encode_text(f_msg.read(), lang=lang)
                            sign_data = json.load(f_sign)

                            R_sig = Element(sign_data["R"], scheme.field)
                            S_sig = sign_data["S"]

                            is_valid, _ = scheme.verify((R_sig, S_sig), M, p=p)
                            print("Подпись совпадает" if is_valid else "Подпись отличается")
                except FileNotFoundError:
                    print("Отсутствует файл сообщения или подписи. Перепроверьте название")
                except ValueError as ex:
                    print(f"Подпись недействительна или ошибка данных: {ex}")

            case 0:
                print("Выход...")
                break

            case _:
                print("Неизвестная команда")

        input("Нажмите Enter для продолжения...")


if __name__ == "__main__":
    main()