"""Modulo Desperdicio: registro de mermas y calculo del sobrante.

La idea es juntar dos fuentes de datos para saber cuanta comida se desperdicia:

1. REGISTRO MANUAL (waste log): alguien anota que se tiro, cuanto y por que.
2. CALCULO DIRECTO: la cocina anota cuantas porciones preparo y el sistema ya
   conoce cuantas se vendieron (las comandas), asi que:

       sobrante estimado = preparado - vendido

Con las dos fuentes se puede ver cuanto sobro y cuanto de eso nadie anoto.
Todo se guarda en la misma base SQLite del sistema (datos/restaurante.db).

Este archivo solo tiene la logica; las pantallas estan en pagina_desperdicio.py.
"""
import math
from datetime import datetime, timedelta

import pandas as pd

from modulos.base_datos import conexion

FORMATO_DIA = "%Y-%m-%d"

# Dias de la semana en el orden en que se muestran (lunes = 0, como datetime.weekday())
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

# Franjas horarias: (hora de inicio, hora de fin sin incluir). Se usan para ver CUANDO se desperdicia
FRANJAS = {"Almuerzo": (11, 15), "Merienda": (15, 19), "Cena": (19, 24)}
FRANJA_OTRA = "Otro horario"

# Motivos para el registro manual; salen de las categorias que usan los waste logs del sector
MOTIVOS = [
    "Sobró de la preparación",
    "Vencido o echado a perder",
    "Error de cocina",
    "Plato devuelto",
    "Sobra en el plato del cliente",
    "Otro",
]

# SUPUESTO: el insumo de un plato cuesta alrededor del 35 % de su precio de venta
# (el costo de comida suele estar entre 28 % y 35 % de las ventas). Se puede cambiar aca.
COSTO_INSUMO = 0.35

# Las bebidas (codigos B1, B2...) no generan merma de comida, asi que no se analizan
PREFIJO_BEBIDAS = "B"

ESQUEMA_DESPERDICIO = """
CREATE TABLE IF NOT EXISTS preparado (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha    TEXT NOT NULL,
    franja   TEXT NOT NULL,
    codigo   TEXT NOT NULL,
    porciones INTEGER NOT NULL,
    origen   TEXT NOT NULL DEFAULT 'real'
);
CREATE TABLE IF NOT EXISTS mermas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha         TEXT NOT NULL,
    franja        TEXT NOT NULL,
    codigo        TEXT NOT NULL,
    porciones     INTEGER NOT NULL,
    motivo        TEXT NOT NULL,
    registrado_por TEXT NOT NULL DEFAULT '',
    nota          TEXT NOT NULL DEFAULT '',
    origen        TEXT NOT NULL DEFAULT 'real'
);
"""


class _Conexion:
    """Abre la base del sistema y se asegura de que existan las tablas de este modulo."""

    def __enter__(self):
        self._contexto = conexion()
        con = self._contexto.__enter__()
        con.executescript(ESQUEMA_DESPERDICIO)
        return con

    def __exit__(self, *args):
        return self._contexto.__exit__(*args)


def franja_de(hora):
    """Devuelve la franja horaria (Almuerzo, Merienda o Cena) que corresponde a una hora."""
    for nombre, (inicio, fin) in FRANJAS.items():
        if inicio <= hora < fin:
            return nombre
    return FRANJA_OTRA


def franja_actual():
    return franja_de(datetime.now().hour)


# ---------------------------------------------------------------- registro

def _validar(porciones):
    if not isinstance(porciones, int) or porciones <= 0:
        raise ValueError("Las porciones tienen que ser un número entero mayor que 0.")


def registrar_preparado(codigo, porciones, fecha=None, franja=None, origen="real"):
    """Anota cuantas porciones de un plato preparo la cocina."""
    _validar(porciones)
    fecha = fecha or datetime.now().strftime(FORMATO_DIA)
    franja = franja or franja_actual()
    with _Conexion() as con:
        con.execute("INSERT INTO preparado (fecha, franja, codigo, porciones, origen)"
                    " VALUES (?, ?, ?, ?, ?)", (fecha, franja, codigo, porciones, origen))


def registrar_merma(codigo, porciones, motivo, registrado_por="", nota="",
                    cuando=None, origen="real"):
    """Anota una merma (algo que se tiro) con su motivo. Es el waste log manual."""
    _validar(porciones)
    if motivo not in MOTIVOS:
        raise ValueError("Elegí un motivo de la lista.")
    cuando = cuando or datetime.now()
    with _Conexion() as con:
        con.execute(
            "INSERT INTO mermas (fecha, franja, codigo, porciones, motivo, registrado_por, nota, origen)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (cuando.strftime(FORMATO_DIA), franja_de(cuando.hour), codigo, porciones,
             motivo, registrado_por.strip(), nota.strip(), origen))


def registros_de_hoy():
    """Devuelve lo preparado y las mermas anotadas hoy, para mostrarlo en pantalla."""
    hoy = datetime.now().strftime(FORMATO_DIA)
    with _Conexion() as con:
        preparado = pd.read_sql_query(
            "SELECT franja, codigo, porciones FROM preparado WHERE fecha = ? ORDER BY id DESC",
            con, params=(hoy,))
        mermas = pd.read_sql_query(
            "SELECT franja, codigo, porciones, motivo, registrado_por, nota FROM mermas"
            " WHERE fecha = ? ORDER BY id DESC", con, params=(hoy,))
    return preparado, mermas


def hay_datos_simulados():
    """True si hay registros generados por scripts/generar_datos.py (se avisa en pantalla)."""
    with _Conexion() as con:
        return bool(con.execute(
            "SELECT 1 FROM preparado WHERE origen = 'simulado' LIMIT 1").fetchone()
            or con.execute("SELECT 1 FROM mermas WHERE origen = 'simulado' LIMIT 1").fetchone())


# ---------------------------------------------------------------- calculo

def _franja_de_serie(horas):
    return horas.map(franja_de)


def tabla_desperdicio(desde, hasta, carta):
    """Arma la tabla base del analisis: una fila por dia, franja y plato.

    Columnas: preparado, vendido, sobrante_estimado (preparado - vendido),
    merma_registrada (lo que anotaron a mano), no_registrado (sobrante que nadie
    anoto), desperdicio (el mayor entre el sobrante estimado y lo registrado) y
    costo_usd (desperdicio x precio x COSTO_INSUMO).
    """
    d, h = desde.strftime(FORMATO_DIA), hasta.strftime(FORMATO_DIA)
    with _Conexion() as con:
        vendido = pd.read_sql_query(
            """SELECT substr(c.hora, 1, 10) AS fecha,
                      CAST(substr(c.hora, 12, 2) AS INTEGER) AS hora,
                      i.codigo AS codigo, SUM(i.cantidad) AS vendido
               FROM items i JOIN comandas c ON c.numero = i.comanda
               WHERE c.estado IN ('entregada', 'cobrada')
                 AND substr(c.hora, 1, 10) BETWEEN ? AND ?
                 AND i.codigo NOT LIKE ?
               GROUP BY fecha, hora, codigo""", con, params=(d, h, PREFIJO_BEBIDAS + "%"))
        preparado = pd.read_sql_query(
            """SELECT fecha, franja, codigo, SUM(porciones) AS preparado FROM preparado
               WHERE fecha BETWEEN ? AND ? GROUP BY fecha, franja, codigo""", con, params=(d, h))
        mermas = pd.read_sql_query(
            """SELECT fecha, franja, codigo, SUM(porciones) AS merma_registrada FROM mermas
               WHERE fecha BETWEEN ? AND ? GROUP BY fecha, franja, codigo""", con, params=(d, h))

    # Las ventas traen la hora; se pasan a franja y se vuelven a sumar
    if not vendido.empty:
        vendido["franja"] = _franja_de_serie(vendido["hora"])
        vendido = vendido.groupby(["fecha", "franja", "codigo"], as_index=False)["vendido"].sum()
    else:
        vendido = pd.DataFrame(columns=["fecha", "franja", "codigo", "vendido"])

    claves = ["fecha", "franja", "codigo"]
    tabla = vendido.merge(preparado, on=claves, how="outer").merge(mermas, on=claves, how="outer")
    if tabla.empty:
        return pd.DataFrame(columns=claves + [
            "dia_semana", "plato", "preparado", "vendido", "sobrante_estimado",
            "merma_registrada", "no_registrado", "desperdicio", "costo_usd"])

    for columna in ["preparado", "vendido", "merma_registrada"]:
        tabla[columna] = tabla[columna].fillna(0).astype(int)
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    tabla["dia_semana"] = tabla["fecha"].dt.weekday.map(lambda n: DIAS[n])
    tabla["plato"] = tabla["codigo"].map(
        lambda c: carta.obtener(c).nombre if carta.obtener(c) else c)
    precio = tabla["codigo"].map(lambda c: carta.obtener(c).precio if carta.obtener(c) else 0)

    # Si no se anoto lo preparado ese dia, no hay forma de estimar el sobrante: queda en 0
    tabla["sobrante_estimado"] = (tabla["preparado"] - tabla["vendido"]).clip(lower=0)
    tabla["sobrante_estimado"] = tabla["sobrante_estimado"].where(tabla["preparado"] > 0, 0)
    tabla["no_registrado"] = (tabla["sobrante_estimado"] - tabla["merma_registrada"]).clip(lower=0)
    tabla["desperdicio"] = tabla[["sobrante_estimado", "merma_registrada"]].max(axis=1)
    tabla["costo_usd"] = (tabla["desperdicio"] * precio * COSTO_INSUMO).round(2)
    return tabla.sort_values(["fecha", "franja", "plato"]).reset_index(drop=True)


def resumen(tabla):
    """Indicadores principales del periodo: porcentaje, costo, plato y dia criticos."""
    vacio = {"preparado": 0, "vendido": 0, "desperdicio": 0, "porcentaje": 0.0, "costo_usd": 0,
             "plato_critico": None, "dia_critico": None, "no_registrado": 0}
    if tabla.empty or tabla["preparado"].sum() == 0:
        return vacio
    por_plato = tabla.groupby("plato")["costo_usd"].sum()
    base = tabla[tabla["preparado"] > 0].groupby("dia_semana")[["desperdicio", "preparado"]].sum()
    por_dia = (base["desperdicio"] / base["preparado"]).dropna()
    return {
        "preparado": int(tabla["preparado"].sum()),
        "vendido": int(tabla["vendido"].sum()),
        "desperdicio": int(tabla["desperdicio"].sum()),
        "porcentaje": float(tabla["desperdicio"].sum() / tabla["preparado"].sum() * 100),
        "costo_usd": round(float(tabla["costo_usd"].sum()), 2),
        "plato_critico": por_plato.idxmax() if por_plato.max() > 0 else None,
        "dia_critico": por_dia.idxmax() if not por_dia.empty else None,
        "no_registrado": int(tabla["no_registrado"].sum()),
    }


def por_plato(tabla):
    """Costo y porciones desperdiciadas por plato, de mayor a menor (para el Pareto)."""
    datos = tabla.groupby("plato", as_index=False)[["desperdicio", "costo_usd"]].sum()
    datos = datos.sort_values("costo_usd", ascending=False).reset_index(drop=True)
    total = datos["costo_usd"].sum()
    datos["acumulado_pct"] = (datos["costo_usd"].cumsum() / total * 100).round(1) if total else 0
    return datos


def por_dia_y_franja(tabla):
    """Porcentaje de desperdicio por dia de la semana y franja (para el mapa de calor)."""
    base = tabla[tabla["preparado"] > 0].groupby(["dia_semana", "franja"], as_index=False)[
        ["desperdicio", "preparado"]].sum()
    base["porcentaje"] = (base["desperdicio"] / base["preparado"] * 100).round(1)
    return base


def por_motivo(desde, hasta, carta):
    """Porciones y costo de las mermas registradas a mano, separadas por motivo."""
    d, h = desde.strftime(FORMATO_DIA), hasta.strftime(FORMATO_DIA)
    with _Conexion() as con:
        datos = pd.read_sql_query(
            "SELECT motivo, codigo, porciones FROM mermas WHERE fecha BETWEEN ? AND ?",
            con, params=(d, h))
    if datos.empty:
        return pd.DataFrame(columns=["motivo", "porciones", "costo_usd"])
    datos["costo_usd"] = datos.apply(
        lambda f: f["porciones"] * (carta.obtener(f["codigo"]).precio if carta.obtener(f["codigo"]) else 0)
        * COSTO_INSUMO, axis=1)
    datos = datos.groupby("motivo", as_index=False)[["porciones", "costo_usd"]].sum()
    datos["costo_usd"] = datos["costo_usd"].round(2)
    return datos.sort_values("costo_usd", ascending=False).reset_index(drop=True)


def sugerencia_preparacion(tabla, dia_semana, margen=0.10):
    """Regla simple (no es IA): cuanto preparar un dia segun lo que se vendio ese mismo dia.

    Sugerido = promedio vendido en ese dia de la semana + un margen de seguridad.
    Se compara con lo que se prepara habitualmente para ver cuantas porciones se ahorran.
    """
    datos = tabla[(tabla["dia_semana"] == dia_semana) & (tabla["preparado"] > 0)]
    if datos.empty:
        return pd.DataFrame()
    resultado = datos.groupby(["plato", "franja", "codigo"], as_index=False).agg(
        preparado_habitual=("preparado", "mean"), vendido_promedio=("vendido", "mean"))
    resultado["sugerido"] = resultado["vendido_promedio"].map(
        lambda v: math.ceil(v * (1 + margen)))
    resultado["preparado_habitual"] = resultado["preparado_habitual"].round().astype(int)
    resultado["vendido_promedio"] = resultado["vendido_promedio"].round(1)
    resultado["ahorro_porciones"] = (resultado["preparado_habitual"] - resultado["sugerido"]).clip(lower=0)
    return resultado.drop(columns="codigo")


def simular_ahorro(costo_periodo_usd, reduccion_pct, dias_periodo):
    """Cuanto se ahorraria por mes y por año si el desperdicio bajara un porcentaje."""
    por_dia = costo_periodo_usd / max(dias_periodo, 1)
    ahorro_dia = por_dia * reduccion_pct / 100
    return {"mes_usd": round(ahorro_dia * 30, 2), "anio_usd": round(ahorro_dia * 365, 2)}


def sincronizar_reales(carta=None):
    """Pasa lo registrado en este modulo a la tabla que leen todas las pantallas de Analisis.

    Convierte la tabla de tabla_desperdicio() al contrato de datos (estacion, evento,
    categoria, almacenamiento, etc.) y la guarda en registros_desperdicio con origen
    "real", reemplazando lo que habia de esa clase. Los datos de prueba que genera
    scripts/generar_datos.py no se pasan: el año simulado ya lo trae datos_analisis.

    Para el desperdicio se usa la misma regla que el resto del analisis: del sobrante solo
    se tira la parte que no se aprovecha segun como se guarda el plato, y si alguien anoto
    una merma mayor, se respeta lo anotado.
    """
    from modulos.datos_analisis import (COLUMNAS, FERIADOS, PROPORCION_COSTO,
                                        SE_TIRA_DEL_SOBRANTE, estacion_de, guardar_registros)
    from modulos.menu import Carta

    carta = carta or Carta()
    with _Conexion() as con:
        simulados = {tuple(f) for f in con.execute(
            "SELECT fecha, franja, codigo FROM preparado WHERE origen = 'simulado' "
            "UNION SELECT fecha, franja, codigo FROM mermas WHERE origen = 'simulado'")}
        motivos = {(f[0], f[1], f[2]): f[3] for f in con.execute(
            "SELECT fecha, franja, codigo, motivo FROM mermas WHERE origen = 'real' ORDER BY id")}
        con.execute("DELETE FROM registros_desperdicio WHERE origen = 'real'")

    tabla = tabla_desperdicio(datetime(2000, 1, 1), datetime.now(), carta)
    filas = []
    for f in tabla.itertuples():
        dia = f.fecha.date()
        clave = (dia.strftime(FORMATO_DIA), f.franja, f.codigo)
        producto = carta.obtener(f.codigo)
        if clave in simulados or producto is None or f.franja not in FRANJAS:
            continue
        tirado = max(round(f.sobrante_estimado * SE_TIRA_DEL_SOBRANTE.get(producto.almacenamiento, 1)),
                     f.merma_registrada)
        filas.append({
            "fecha": clave[0], "dia_semana": f.dia_semana, "franja": f.franja,
            "estacion": estacion_de(dia),
            "tipo_evento": "Feriado" if dia in FERIADOS else "Día normal",
            "plato": producto.nombre, "categoria": producto.categoria,
            "almacenamiento": producto.almacenamiento, "preparado": int(f.preparado),
            "vendido": int(f.vendido), "desperdicio": int(tirado),
            "costo_usd": round(tirado * producto.precio * PROPORCION_COSTO, 2),
            "motivo": motivos.get(clave, "Sobró de la preparación") if tirado else "Sin desperdicio",
            "origen": "real",
        })
    if filas:
        guardar_registros(pd.DataFrame(filas, columns=COLUMNAS))
    return len(filas)
