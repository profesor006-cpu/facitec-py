"""Datos para el análisis de desperdicio.

Todas las pantallas de Análisis piden los datos con datos_analisis(desde, hasta), que
devuelve una sola tabla con las columnas de COLUMNAS. Si la base todavía no tiene
registros, se completa con un año de datos simulados para que las pantallas se puedan
probar; esos registros llevan origen "simulado".

Para volver a generar el CSV de ejemplo:  py -m modulos.datos_analisis
"""
import os
import random
from datetime import date, datetime, timedelta

import pandas as pd

from modulos.base_datos import CARPETA, conexion
from modulos.menu import Carta

COLUMNAS = ["fecha", "dia_semana", "franja", "estacion", "tipo_evento", "plato", "categoria",
            "almacenamiento", "preparado", "vendido", "desperdicio", "costo_gs", "motivo", "origen"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
FRANJAS = ["Almuerzo", "Merienda", "Cena"]
ESTACIONES = ["Verano", "Otoño", "Invierno", "Primavera"]
EVENTOS = ["Día normal", "Cumpleaños", "Feriado", "Partido"]
ALMACENAMIENTOS = ["Refrigerado", "Congelado", "Ambiente"]
CSV_EJEMPLO = os.path.join(os.path.dirname(CARPETA), "datasets", "analisis_desperdicio_ejemplo.csv")

# El año simulado va de diciembre de 2025 a noviembre de 2026
INICIO_SIMULADO = date(2025, 12, 1)
FIN_SIMULADO = date(2026, 11, 30)

# Lo que el costo de los insumos representa del precio de venta de cada porcion
PROPORCION_COSTO = 0.35

FERIADOS = {
    date(2025, 12, 8), date(2025, 12, 25), date(2026, 1, 1), date(2026, 3, 1),
    date(2026, 4, 2), date(2026, 4, 3), date(2026, 5, 1), date(2026, 5, 14), date(2026, 5, 15),
    date(2026, 6, 12), date(2026, 8, 15), date(2026, 9, 29),
}

# Porciones que se venden en un dia comun, por franja; solo los platos que se preparan antes
DEMANDA_BASE = {
    "Almuerzo": {"P1": 6, "P2": 5, "P3": 7, "P4": 10, "P6": 8, "B3": 9},
    "Merienda": {"P6": 7, "B3": 6},
    "Cena": {"P1": 12, "P2": 9, "P3": 6, "P5": 8, "B3": 7},
}
FACTOR_DIA = {"Lunes": 0.75, "Martes": 0.85, "Miércoles": 0.9, "Jueves": 0.95,
              "Viernes": 1.2, "Sábado": 1.35, "Domingo": 1.15}

# Cuanto cambia la demanda de cada tipo de comida segun la estacion
FACTOR_ESTACION = {
    "Verano": {"Bebidas": 1.4, "Comida típica": 0.85, "Pastas y masas": 0.8, "Minutas": 0.95},
    "Otoño": {},
    "Invierno": {"Bebidas": 0.7, "Comida típica": 1.15, "Pastas y masas": 1.2, "Minutas": 1.05},
    "Primavera": {"Bebidas": 1.1},
}

# Cuanto cambia la demanda en un evento, por franja; el local igual prepara como un dia comun
FACTOR_EVENTO = {
    "Día normal": {},
    "Feriado": {"Almuerzo": 0.6, "Merienda": 0.75, "Cena": 0.8},
    "Partido": {"Almuerzo": 0.9, "Merienda": 0.8, "Cena": 1.45},
    "Cumpleaños": {"Cena": 1.3},
}


# Parte de lo que sobra que igual termina en la basura: lo congelado se guarda para otro dia,
# lo refrigerado dura un poco y lo que queda a temperatura ambiente se tira entero
SE_TIRA_DEL_SOBRANTE = {"Congelado": 0.35, "Refrigerado": 0.7, "Ambiente": 1.0}


def estacion_de(dia):
    """Estacion del hemisferio sur a la que pertenece una fecha."""
    return ESTACIONES[(dia.month % 12) // 3]


def evento_de(dia, azar):
    """Un solo tipo de evento por dia: el feriado manda sobre el partido y este sobre el cumpleaños."""
    if dia in FERIADOS:
        return "Feriado"
    # Los partidos se juegan algunos miercoles y domingos
    if dia.weekday() in (2, 6) and azar.random() < 0.18:
        return "Partido"
    if azar.random() < 0.12:
        return "Cumpleaños"
    return "Día normal"


def motivo_de(registro, azar):
    """Por que se tiro la comida, segun como se guarda el plato y la epoca del año."""
    if registro["almacenamiento"] == "Ambiente" and registro["estacion"] == "Verano" and azar.random() < 0.5:
        return "Se dañó por el calor"
    if registro["almacenamiento"] == "Refrigerado" and azar.random() < 0.15:
        return "Se venció"
    if azar.random() < 0.08:
        return "Devolución del cliente"
    return "Sobró de la preparación"


def generar_simulados(desde=INICIO_SIMULADO, hasta=FIN_SIMULADO, semilla=7):
    """Arma un año de registros con estaciones y eventos.

    El local prepara cada dia lo de siempre para ese dia de la semana, un poco de mas por las
    dudas. Lo que se vende depende ademas de la estacion y del evento, asi que cuando viene
    menos gente de la esperada sobra comida, y segun como se guarde una parte se tira, que es
    justo lo que el analisis tiene que mostrar. La semilla fija hace que siempre salgan los
    mismos datos.
    """
    azar = random.Random(semilla)
    carta = Carta()
    registros = []
    dia = desde
    while dia <= hasta:
        nombre_dia = DIAS[dia.weekday()]
        estacion = estacion_de(dia)
        evento = evento_de(dia, azar)
        for franja in FRANJAS:
            for codigo, base in DEMANDA_BASE[franja].items():
                producto = carta.obtener(codigo)
                if producto is None:
                    continue   # un plato que ya no esta en la carta no se simula
                habitual = base * FACTOR_DIA[nombre_dia]
                preparado = max(1, round(habitual * 1.15))
                esperado = (habitual * FACTOR_ESTACION[estacion].get(producto.categoria, 1)
                            * FACTOR_EVENTO[evento].get(franja, 1))
                pedido = max(0, round(azar.gauss(esperado, esperado * 0.15)))
                vendido = min(preparado, pedido)
                desperdicio = round((preparado - vendido) * SE_TIRA_DEL_SOBRANTE[producto.almacenamiento])
                registro = {
                    "fecha": dia.isoformat(), "dia_semana": nombre_dia, "franja": franja,
                    "estacion": estacion, "tipo_evento": evento, "plato": producto.nombre,
                    "categoria": producto.categoria, "almacenamiento": producto.almacenamiento,
                    "preparado": preparado, "vendido": vendido, "desperdicio": desperdicio,
                    "origen": "simulado",
                }
                registro["costo_gs"] = round(registro["desperdicio"] * producto.precio * PROPORCION_COSTO)
                registro["motivo"] = motivo_de(registro, azar) if registro["desperdicio"] else "Sin desperdicio"
                registros.append(registro)
        dia += timedelta(days=1)
    return pd.DataFrame(registros, columns=COLUMNAS)


def guardar_registros(tabla):
    """Agrega a la base los registros de una tabla con las columnas del contrato."""
    with conexion() as con:
        con.executemany(
            f"INSERT INTO registros_desperdicio ({', '.join(COLUMNAS)})"
            f" VALUES ({', '.join('?' for _ in COLUMNAS)})",
            tabla[COLUMNAS].itertuples(index=False, name=None))


def asegurar_datos():
    """Si la base no tiene registros de desperdicio, la completa con el año simulado."""
    with conexion() as con:
        hay = con.execute("SELECT 1 FROM registros_desperdicio LIMIT 1").fetchone()
    if not hay:
        guardar_registros(generar_simulados())


def _como_texto(valor):
    if valor is None:
        return None
    if isinstance(valor, (date, datetime, pd.Timestamp)):
        return valor.strftime("%Y-%m-%d")
    return str(valor)[:10]


def datos_analisis(desde=None, hasta=None):
    """Devuelve los registros de desperdicio entre dos fechas, incluidas las dos.

    Las fechas pueden ser date, datetime o texto "AAAA-MM-DD"; sin fechas se devuelve todo.
    La columna fecha sale como fecha de pandas, lista para agrupar por mes o por semana.
    """
    asegurar_datos()
    consulta = f"SELECT {', '.join(COLUMNAS)} FROM registros_desperdicio WHERE 1 = 1"
    parametros = []
    if desde is not None:
        consulta += " AND fecha >= ?"
        parametros.append(_como_texto(desde))
    if hasta is not None:
        consulta += " AND fecha <= ?"
        parametros.append(_como_texto(hasta))
    with conexion() as con:
        filas = [tuple(fila) for fila in con.execute(consulta + " ORDER BY fecha, id", parametros)]
    tabla = pd.DataFrame(filas, columns=COLUMNAS)
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    return tabla


def exportar_csv(ruta=CSV_EJEMPLO):
    """Guarda el año simulado como CSV de ejemplo para quien quiera trabajar sin la base."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    generar_simulados().to_csv(ruta, index=False, encoding="utf-8-sig")
    return ruta


if __name__ == "__main__":
    print(f"CSV de ejemplo guardado en {exportar_csv()}")
