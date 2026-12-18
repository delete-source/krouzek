# Lekce 7: šibenice – práce s textem
import random

slova = ["python", "kroužek", "počítač", "želva", "klávesnice"]
slovo = random.choice(slova)
uhodnuto = []
zivoty = 6

while zivoty > 0:
    zobrazeni = ""
    for pismeno in slovo:
        if pismeno in uhodnuto:
            zobrazeni += pismeno + " "
        else:
            zobrazeni += "_ "
    print(zobrazeni)

    if "_" not in zobrazeni:
        print("Vyhrál jsi!")
        break

    tip = input("Písmeno: ").lower()
    if tip in uhodnuto:
        print("To už jsi zkoušel.")
    elif tip in slovo:
        uhodnuto.append(tip)
    else:
        uhodnuto.append(tip)
        zivoty -= 1
        print(f"Vedle! Životy: {zivoty}")

if zivoty == 0:
    print(f"Prohrál jsi. Slovo bylo: {slovo}")
