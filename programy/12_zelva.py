# Lekce 8: želví grafika
import turtle

t = turtle.Turtle()
t.speed(0)   # nejrychlejší kreslení

# Čtverec
t.color("blue")
for i in range(4):
    t.forward(100)
    t.left(90)

# Hvězda
t.color("orange")
for i in range(5):
    t.forward(150)
    t.right(144)

# Duhová kytka
barvy = ["red", "orange", "gold", "green", "blue", "purple"]
for i in range(36):
    t.color(barvy[i % len(barvy)])
    for strana in range(4):
        t.forward(60)
        t.left(90)
    t.left(10)

turtle.done()
