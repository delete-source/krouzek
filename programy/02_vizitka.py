# Lekce 2: proměnné a vstup
# input() se zeptá a odpověď uloží do proměnné.

jmeno = input("Jak se jmenuješ? ")
mesto = input("Odkud jsi? ")
jidlo = input("Jaké je tvoje oblíbené jídlo? ")

print()
print("*" * 30)
print(f"  Jméno:  {jmeno}")
print(f"  Město:  {mesto}")
print(f"  Miluje: {jidlo}")
print("*" * 30)
print(f"Ahoj {jmeno}! {jidlo}? To mám taky rád!")
