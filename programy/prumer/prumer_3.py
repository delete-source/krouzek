# Školní průměr – verze 3: libovolný počet známek
znamky = []

print("Zadávej známky. Až budeš hotový, zmáčkni jen Enter.")
while True:
    vstup = input("Známka: ")
    if vstup == "":
        break
    znamka = int(vstup)
    if znamka < 1 or znamka > 5:
        print("Známka musí být od 1 do 5!")
    else:
        znamky.append(znamka)

if len(znamky) == 0:
    print("Nezadal jsi žádnou známku.")
else:
    prumer = sum(znamky) / len(znamky)
    print(f"Známky: {znamky}")
    print(f"Počet známek: {len(znamky)}")
    print(f"Nejlepší: {min(znamky)}, nejhorší: {max(znamky)}")
    print(f"Průměr: {round(prumer, 2)}")
