# Lekce 7: cyklus for
# for i in range(1, 11) = pro i od 1 do 10 (11 už ne!)

cislo = int(input("Jakou násobilku chceš? "))
for i in range(1, 11):
    print(f"{i} x {cislo} = {i * cislo}")

print()

# Pyramida z hvězdiček
vyska = int(input("Jak vysoká pyramida? "))
for radek in range(1, vyska + 1):
    mezery = " " * (vyska - radek)
    hvezdy = "*" * (2 * radek - 1)
    print(mezery + hvezdy)
