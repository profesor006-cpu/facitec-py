"""Genera datos SIMULADOS para probar el modulo Desperdicio.

Crea varias semanas de comandas, lo preparado por la cocina y algunas mermas
anotadas a mano. Todo queda marcado como simulado para poder borrarlo despues:

    py scripts/generar_datos.py              genera 8 semanas (borra antes lo simulado anterior)
    py scripts/generar_datos.py --semanas 4  genera 4 semanas
    py scripts/generar_datos.py --borrar     solo borra lo simulado

Los datos NO vienen de un restaurante real: hay que decirlo en la presentacion.
"""
import argparse
import os
import random
import sys
from datetime import datetime, timedelta

# Permite ejecutar el script desde cualquier carpeta y encontrar el paquete modulos
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modulos.base_datos import conexion  # noqa: E402
from modulos.desperdicio import MOTIVOS, _Conexion  # noqa: E402
from modulos.menu import Carta  # noqa: E402

MOZO_SIMULADO = "Simulado"

# Cuantas porciones de cada plato se piden en un dia normal, por franja
DEMANDA_BASE = {
    "Almuerzo": {"P1": 10, "P2": 8, "P3": 5, "P4": 8, "P5": 6, "P6": 5},
    "Cena":     {"P1": 14, "P2": 10, "P3": 6, "P4": 7, "P5": 9, "P6": 4},
}
# Horario en que caen los pedidos de cada franja (hora de inicio, hora de fin)
HORARIO = {"Almuerzo": (12, 14), "Cena": (20, 22)}

# Lunes a domingo: los fines de semana se vende mas y los lunes mucho menos
FACTOR_DIA = [0.70, 0.80, 0.85, 0.95, 1.25, 1.50, 1.20]

# La cocina prepara "a ojo": ajusta apenas al dia de la semana (solo 45 % de la diferencia real).
# Por eso sobra en los dias flojos (lunes, martes) y a veces falta en los fuertes.
BASE_PREPARADO = 1.02
AJUSTE_AL_DIA = 0.45

# Motivos de las mermas anotadas (con su peso): casi todo es "sobro de la preparacion"
PESOS_MOTIVO = [60, 15, 10, 10, 5, 0]


def borrar_simulados():
    with _Conexion() as con:
        # Los items se borran solos junto con su comanda (ON DELETE CASCADE)
        con.execute("DELETE FROM comandas WHERE mozo = ?", (MOZO_SIMULADO,))
        con.execute("DELETE FROM preparado WHERE origen = 'simulado'")
        con.execute("DELETE FROM mermas WHERE origen = 'simulado'")


def generar(semanas, semilla=42):
    azar = random.Random(semilla)
    carta = Carta()          # crea la carta inicial si la base esta vacia
    borrar_simulados()
    ayer = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    dias = [ayer - timedelta(days=n) for n in range(semanas * 7 - 1, -1, -1)]

    with _Conexion() as con:
        numero = con.execute("SELECT COALESCE(MAX(numero), 0) FROM comandas").fetchone()[0]
        for dia in dias:
            factor = FACTOR_DIA[dia.weekday()]
            for franja, platos in DEMANDA_BASE.items():
                porciones_pedidas = []      # una entrada por porcion vendida
                for codigo, base in platos.items():
                    demanda = round(base * factor * azar.uniform(0.85, 1.15))
                    preparado = round(base * (BASE_PREPARADO + AJUSTE_AL_DIA * (factor - 1)))
                    vendido = min(demanda, preparado)      # no se vende lo que no se preparo
                    con.execute(
                        "INSERT INTO preparado (fecha, franja, codigo, porciones, origen)"
                        " VALUES (?, ?, ?, ?, 'simulado')",
                        (dia.strftime("%Y-%m-%d"), franja, codigo, preparado))
                    porciones_pedidas += [codigo] * vendido

                    sobrante = preparado - vendido
                    # Solo se anota a mano parte de lo que sobra (el resto queda "sin registrar")
                    if sobrante > 0 and azar.random() < 0.65:
                        motivo = azar.choices(MOTIVOS, weights=PESOS_MOTIVO)[0]
                        anotado = max(1, round(sobrante * azar.uniform(0.6, 1.0)))
                        hora = datetime(dia.year, dia.month, dia.day, 15, 30)
                        con.execute(
                            "INSERT INTO mermas (fecha, franja, codigo, porciones, motivo,"
                            " registrado_por, nota, origen) VALUES (?, ?, ?, ?, ?, ?, '', 'simulado')",
                            (dia.strftime("%Y-%m-%d"), franja, codigo, anotado, motivo, "Cocina"))

                # Las porciones vendidas se reparten en comandas de 2 a 5 porciones
                azar.shuffle(porciones_pedidas)
                inicio, fin = HORARIO[franja]
                while porciones_pedidas:
                    tamano = azar.randint(2, 5)
                    grupo, porciones_pedidas = porciones_pedidas[:tamano], porciones_pedidas[tamano:]
                    numero += 1
                    minuto = azar.randint(0, (fin - inicio) * 60 - 1)
                    hora = dia.replace(hour=inicio) + timedelta(minutes=minuto)
                    con.execute(
                        "INSERT INTO comandas (numero, mesa, mozo, hora, estado)"
                        " VALUES (?, ?, ?, ?, 'cobrada')",
                        (numero, azar.randint(1, 10), MOZO_SIMULADO,
                         hora.strftime("%Y-%m-%d %H:%M:%S")))
                    for codigo in sorted(set(grupo)):
                        con.execute(
                            "INSERT INTO items (comanda, codigo, cantidad, obs) VALUES (?, ?, ?, '')",
                            (numero, codigo, grupo.count(codigo)))
    return len(dias)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Genera datos simulados de desperdicio.")
    parser.add_argument("--semanas", type=int, default=8, help="cuantas semanas generar")
    parser.add_argument("--borrar", action="store_true", help="solo borra los datos simulados")
    argumentos = parser.parse_args()

    if argumentos.borrar:
        borrar_simulados()
        print("Datos simulados borrados.")
    else:
        dias = generar(max(1, argumentos.semanas))
        print(f"Listo: {dias} días de datos SIMULADOS (preparado, ventas y mermas).")
        print("Para borrarlos: py scripts/generar_datos.py --borrar")
