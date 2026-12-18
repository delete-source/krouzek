# Lekce 8: seznamy
# Seznam = víc hodnot v jedné proměnné: ["a", "b", "c"]

import random

odpovedi = ["Ano!", "Ne.", "Možná...", "Určitě!", "Zeptej se zítra.", "To ti neřeknu."]

print("Jsem věštírna. Zeptej se na cokoli (prázdný řádek = konec).")

while True:
    otazka = input("Otázka: ")
    if otazka == "":
        break
    print(random.choice(odpovedi))

# Přidávání do seznamu
nove = input("Vymysli novou odpověď pro věštírnu: ")
odpovedi.append(nove)
print(f"Teď umím {len(odpovedi)} odpovědí:")
for o in odpovedi:
    print("-", o)
