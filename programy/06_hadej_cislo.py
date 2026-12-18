# Lekce 6: Hádej číslo
# while = opakuj, dokud platí podmínka

import random

tajne = random.randint(1, 100)
pokusy = 0
tip = 0

print("Myslím si číslo od 1 do 100.")

while tip != tajne:
    tip = int(input("Tvůj tip: "))
    pokusy = pokusy + 1
    if tip < tajne:
        print("Víc!")
    elif tip > tajne:
        print("Míň!")

print(f"Uhodl jsi na {pokusy}. pokus!")
