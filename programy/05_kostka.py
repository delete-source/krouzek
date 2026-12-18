# Lekce 5: první soubor ve VS Code
# Spusť tlačítkem ▷ vpravo nahoře, nebo v terminálu: python 05_kostka.py

import random   # knihovna na náhodná čísla

hod = random.randint(1, 6)   # náhodné číslo od 1 do 6 (včetně)
print(f"Hodil jsi: {hod}")

if hod == 6:
    print("Šestka! Hraješ znovu.")
elif hod == 1:
    print("Jednička... smůla.")

# Jeden pokus na uhodnutí
tajne = random.randint(1, 10)
tip = int(input("Myslím si číslo od 1 do 10. Hádej: "))
if tip == tajne:
    print("Uhodl jsi!")
else:
    print(f"Vedle, bylo to {tajne}.")
