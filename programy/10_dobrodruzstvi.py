# Lekce 10-11: kostra textové hry
# Uprav si ji: přidej místnosti, předměty, nepřátele...

import random


def zeptej_se(otazka, moznosti):
    """Ptá se tak dlouho, dokud hráč nenapíše jednu z možností."""
    while True:
        odpoved = input(f"{otazka} {moznosti}: ").lower()
        if odpoved in moznosti:
            return odpoved
        print("Tohle nejde, vyber z možností.")


zivoty = 3
batoh = []

print("Probudil ses v temném lese. Máš 3 životy.")

volba = zeptej_se("Půjdeš k jeskyni, nebo k řece?", ["jeskyne", "reka"])

if volba == "jeskyne":
    print("V jeskyni leží zlatý klíč.")
    if zeptej_se("Vezmeš ho?", ["ano", "ne"]) == "ano":
        batoh.append("klíč")
    print("Z temnoty vyleze netopýr!")
    if random.randint(1, 2) == 1:
        print("Uhnul jsi.")
    else:
        zivoty -= 1
        print(f"Kousl tě. Životy: {zivoty}")
else:
    print("U řeky je loďka. Přeplaveš na druhý břeh.")
    batoh.append("veslo")

print("Došel jsi k zamčené truhle.")
if "klíč" in batoh:
    print("Odemkl jsi ji klíčem. Uvnitř je poklad! VYHRÁL JSI.")
else:
    print("Nemáš klíč. Truhla zůstala zamčená. Konec hry.")

print(f"Batoh: {batoh}, životy: {zivoty}")
