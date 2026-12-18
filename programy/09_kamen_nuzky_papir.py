# Lekce 9: funkce
# def = vlastní příkaz. return = co funkce vrátí.

import random

MOZNOSTI = ["kámen", "nůžky", "papír"]


def tah_pocitace():
    return random.choice(MOZNOSTI)


def kdo_vyhral(hrac, pocitac):
    if hrac == pocitac:
        return "remíza"
    if (hrac == "kámen" and pocitac == "nůžky") or \
       (hrac == "nůžky" and pocitac == "papír") or \
       (hrac == "papír" and pocitac == "kámen"):
        return "hráč"
    return "počítač"


body_hrac = 0
body_pocitac = 0

while body_hrac < 3 and body_pocitac < 3:
    hrac = input("kámen, nůžky, nebo papír? ").lower()
    if hrac not in MOZNOSTI:
        print("To neznám, zkus to znovu.")
        continue
    pocitac = tah_pocitace()
    print(f"Počítač: {pocitac}")
    vysledek = kdo_vyhral(hrac, pocitac)
    if vysledek == "hráč":
        body_hrac += 1
    elif vysledek == "počítač":
        body_pocitac += 1
    print(f"Výsledek kola: {vysledek}.  Skóre {body_hrac}:{body_pocitac}")

if body_hrac == 3:
    print("Vyhrál jsi zápas!")
else:
    print("Počítač vyhrál zápas.")
