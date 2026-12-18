# Školní průměr – verze 2: zaokrouhlení a hodnocení
predmet = input("Předmět: ")
a = int(input("1. známka: "))
b = int(input("2. známka: "))
c = int(input("3. známka: "))
d = int(input("4. známka: "))

prumer = (a + b + c + d) / 4
print(f"Průměr z předmětu {predmet}: {round(prumer, 2)}")

# Na vysvědčení se průměr zaokrouhlí na celou známku
if prumer < 1.5:
    print("Na vysvědčení asi 1. Výborně!")
elif prumer < 2.5:
    print("Na vysvědčení asi 2. Chvalitebně.")
elif prumer < 3.5:
    print("Na vysvědčení asi 3. Dobře.")
elif prumer < 4.5:
    print("Na vysvědčení asi 4. Bacha!")
else:
    print("Na vysvědčení asi 5. Tohle chce učení...")
