# Lekce 4: rozhodování
# if = když, elif = jinak když, else = jinak

skore = 0

odpoved = input("1) Kolik nohou má pavouk? ")
if odpoved == "8":
    print("Správně!")
    skore = skore + 1
else:
    print("Špatně, má jich 8.")

odpoved = input("2) Jaké je hlavní město Slovenska? ")
if odpoved.lower() == "bratislava":   # .lower() = malá písmena, ať nevadí "Bratislava"
    print("Správně!")
    skore = skore + 1
else:
    print("Špatně, je to Bratislava.")

odpoved = input("3) Kolik je 7 * 8? ")
if odpoved == "56":
    print("Správně!")
    skore = skore + 1
else:
    print("Špatně, je to 56.")

print()
print(f"Body: {skore} ze 3")
if skore == 3:
    print("Jsi génius!")
elif skore >= 1:
    print("Dobrý, ale dá se to zlepšit.")
else:
    print("Zkus to znovu :)")
