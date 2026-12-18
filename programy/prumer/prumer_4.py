# Školní průměr – verze 4: vážený průměr (jako v Bakalářích)
# Písemka má třeba váhu 10, zkoušení 5, úkol 1. Těžší známka se počítá víc.
soucet = 0
soucet_vah = 0

print("Zadávej známky a jejich váhy. Konec = prázdný Enter.")
while True:
    vstup = input("Známka: ")
    if vstup == "":
        break
    znamka = int(vstup)
    vaha = int(input("Váha: "))
    soucet = soucet + znamka * vaha
    soucet_vah = soucet_vah + vaha

if soucet_vah == 0:
    print("Nezadal jsi žádnou známku.")
else:
    print(f"Vážený průměr: {round(soucet / soucet_vah, 2)}")
