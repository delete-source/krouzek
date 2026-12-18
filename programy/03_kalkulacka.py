# Lekce 3: počítáme
# input() vrací vždy TEXT. Na číslo ho převede int().

vek = int(input("Kolik ti je let? "))

dny = vek * 365
hodiny = dny * 24

print(f"Je ti asi {dny} dní.")
print(f"To je {hodiny} hodin!")
print(f"Za 10 let ti bude {vek + 10}.")

# Dělení
cukrovi = int(input("Kolik je kusů cukroví? "))
lide = int(input("Kolik je vás? "))
print(f"Každý dostane: {cukrovi // lide} ks.")   # // = celé dělení
print(f"Zbyde: {cukrovi % lide} ks.")            # % = zbytek
