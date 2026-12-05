"""Base de datos SQLite del restaurante.

Aca se guardan la carta, las mesas, los clientes, las comandas y las ventas,
todo en el archivo datos/restaurante.db. Los montos estan en dolares (ver moneda.py).
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from modulos.moneda import de_guaranies, redondear

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
RUTA_BD = os.path.join(CARPETA, "restaurante.db")
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS productos (
    codigo         TEXT PRIMARY KEY,
    nombre         TEXT NOT NULL,
    precio         REAL NOT NULL,
    disponible     INTEGER NOT NULL DEFAULT 1,
    categoria      TEXT NOT NULL DEFAULT 'Sin categoría',
    almacenamiento TEXT NOT NULL DEFAULT 'Ambiente'
);
CREATE TABLE IF NOT EXISTS registros_desperdicio (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha          TEXT NOT NULL,
    dia_semana     TEXT NOT NULL,
    franja         TEXT NOT NULL,
    estacion       TEXT NOT NULL,
    tipo_evento    TEXT NOT NULL,
    plato          TEXT NOT NULL,
    categoria      TEXT NOT NULL,
    almacenamiento TEXT NOT NULL,
    preparado      INTEGER NOT NULL,
    vendido        INTEGER NOT NULL,
    desperdicio    INTEGER NOT NULL,
    costo_usd      REAL NOT NULL,
    motivo         TEXT NOT NULL,
    origen         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mesas (
    numero    INTEGER PRIMARY KEY,
    capacidad INTEGER NOT NULL,
    estado    TEXT NOT NULL DEFAULT 'Libre'
);
CREATE TABLE IF NOT EXISTS clientes (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT NOT NULL,
    mesa    INTEGER,
    llegada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comandas (
    numero INTEGER PRIMARY KEY,
    mesa   INTEGER NOT NULL,
    mozo   TEXT NOT NULL,
    hora   TEXT NOT NULL,
    estado TEXT NOT NULL,
    cliente TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS items (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    comanda  INTEGER NOT NULL REFERENCES comandas(numero) ON DELETE CASCADE,
    codigo   TEXT NOT NULL,
    cantidad INTEGER NOT NULL,
    obs      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS mozos (
    nombre TEXT PRIMARY KEY,
    alta   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ventas (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha    TEXT NOT NULL,
    mesa     INTEGER NOT NULL,
    comandas TEXT NOT NULL,
    subtotal REAL NOT NULL,
    iva      REAL NOT NULL,
    total    REAL NOT NULL
);
"""


@contextmanager
def conexion():
    """Abre la base, confirma los cambios si todo salio bien y la cierra siempre.

    Si algo falla en medio de una operacion, sqlite deshace todo lo que se habia
    escrito en ella, asi la base nunca queda a medio guardar.
    """
    nueva = not os.path.exists(RUTA_BD)
    os.makedirs(CARPETA, exist_ok=True)
    con = sqlite3.connect(RUTA_BD)
    con.row_factory = sqlite3.Row   # permite leer las columnas por nombre: fila["precio"]
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(ESQUEMA)
        _actualizar_esquema(con)
        if nueva:
            _importar_json(con)
        with con:
            yield con
    finally:
        con.close()


def _actualizar_esquema(con):
    """Agrega a una base ya creada las columnas que se sumaron despues."""
    columnas = {fila["name"] for fila in con.execute("PRAGMA table_info(comandas)")}
    if "cliente" not in columnas:
        con.execute("ALTER TABLE comandas ADD COLUMN cliente TEXT NOT NULL DEFAULT ''")
    columnas = {fila["name"] for fila in con.execute("PRAGMA table_info(productos)")}
    if "categoria" not in columnas:
        con.execute("ALTER TABLE productos ADD COLUMN categoria TEXT NOT NULL DEFAULT 'Sin categoría'")
    if "almacenamiento" not in columnas:
        con.execute("ALTER TABLE productos ADD COLUMN almacenamiento TEXT NOT NULL DEFAULT 'Ambiente'")
    _pasar_a_dolares(con)
    con.commit()


def _pasar_a_dolares(con):
    """Convierte a dolares una base que se creo cuando el sistema usaba guaranies.

    La base guarda en user_version si ya se convirtio, asi se hace una sola vez. Los platos
    de la carta inicial toman su precio nuevo en dolares y los demas se convierten con la
    cotizacion fija; por ejemplo, la pizza de 60.000 Gs. pasa a US$ 10,00.
    """
    if con.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return
    from modulos.menu import INICIALES, PRECIOS_EN_GUARANIES   # evita la importacion circular

    for fila in con.execute("SELECT codigo, precio FROM productos").fetchall():
        if PRECIOS_EN_GUARANIES.get(fila["codigo"]) == fila["precio"]:
            precio = INICIALES[fila["codigo"]][1]
        else:
            precio = de_guaranies(fila["precio"])
        con.execute("UPDATE productos SET precio = ? WHERE codigo = ?", (precio, fila["codigo"]))

    for fila in con.execute("SELECT id, subtotal, iva, total FROM ventas").fetchall():
        con.execute("UPDATE ventas SET subtotal = ?, iva = ?, total = ? WHERE id = ?",
                    (de_guaranies(fila["subtotal"]), de_guaranies(fila["iva"]),
                     de_guaranies(fila["total"]), fila["id"]))

    columnas = {fila["name"] for fila in con.execute("PRAGMA table_info(registros_desperdicio)")}
    if "costo_gs" in columnas:
        con.execute("ALTER TABLE registros_desperdicio RENAME COLUMN costo_gs TO costo_usd")
    # El año simulado se vuelve a generar ya en dolares; los registros reales se convierten
    con.execute("DELETE FROM registros_desperdicio WHERE origen = 'simulado'")
    for fila in con.execute("SELECT id, costo_usd FROM registros_desperdicio").fetchall():
        con.execute("UPDATE registros_desperdicio SET costo_usd = ? WHERE id = ?",
                    (de_guaranies(fila["costo_usd"]), fila["id"]))
    con.execute("PRAGMA user_version = 1")


def _importar_json(con):
    """La primera vez, trae a la base lo que ya estaba guardado en los JSON viejos.

    Los JSON son de cuando el sistema usaba guaranies, asi que los precios se convierten.
    """
    menu_json = os.path.join(CARPETA, "menu.json")
    comandas_json = os.path.join(CARPETA, "comandas.json")
    try:
        if os.path.exists(menu_json):
            with open(menu_json, encoding="utf-8") as archivo:
                for codigo, p in json.load(archivo).items():
                    con.execute("INSERT OR IGNORE INTO productos (codigo, nombre, precio, disponible)"
                                " VALUES (?, ?, ?, ?)",
                                (codigo, p["nombre"], de_guaranies(p["precio"]), int(p["disponible"])))
        if os.path.exists(comandas_json):
            with open(comandas_json, encoding="utf-8") as archivo:
                for c in json.load(archivo):
                    con.execute("INSERT OR IGNORE INTO comandas (numero, mesa, mozo, hora, estado)"
                                " VALUES (?, ?, ?, ?, ?)",
                                (c["numero"], c["mesa"], c["mozo"], c["hora"], c["estado"]))
                    con.executemany(
                        "INSERT INTO items (comanda, codigo, cantidad, obs) VALUES (?, ?, ?, ?)",
                        [(c["numero"], i["codigo"], i["cantidad"], i.get("obs", "")) for i in c["items"]])
        con.commit()
    except (OSError, json.JSONDecodeError, KeyError):
        # Si un JSON viejo esta dañado no se importa, pero la base igual se crea
        con.rollback()


# La clase Mesa no cambia, ahora solo se guarda y se lee desde la base

def cargar_mesas():
    from modulos.mesa import Mesa   # se importa aca para no crear una dependencia circular
    mesas = {}
    with conexion() as con:
        for fila in con.execute("SELECT numero, capacidad, estado FROM mesas ORDER BY numero"):
            mesa = Mesa(fila["numero"], fila["capacidad"])
            mesa.estado = fila["estado"]
            mesas[mesa.numero] = mesa
    return mesas


def guardar_mesas(mesas):
    with conexion() as con:
        con.executemany(
            """INSERT INTO mesas (numero, capacidad, estado) VALUES (?, ?, ?)
               ON CONFLICT(numero) DO UPDATE SET capacidad = excluded.capacidad,
                                                 estado = excluded.estado""",
            [(m.numero, m.capacidad, m.estado) for m in mesas.values()])


# Los clientes y las ventas solo se agregan, nunca se reescriben

def registrar_cliente(nombre, mesa=None):
    """Registra un cliente y devuelve su ID.

    ``mesa`` se conserva por compatibilidad con los llamadores anteriores. Si se
    indica, el alta y la asignacion se confirman juntas o se revierten juntas.
    """
    with conexion() as con:
        con.execute("BEGIN IMMEDIATE")
        cursor = con.execute(
            "INSERT INTO clientes (nombre, mesa, llegada) VALUES (?, NULL, ?)",
            (nombre, datetime.now().strftime(FORMATO_FECHA)))
        cliente_id = cursor.lastrowid
        if mesa is not None:
            _asignar_mesa(con, cliente_id, mesa)
        return cliente_id


def clientes_de_hoy():
    hoy = datetime.now().strftime("%Y-%m-%d")
    with conexion() as con:
        return [dict(f) for f in con.execute(
            "SELECT nombre, mesa, llegada FROM clientes WHERE llegada LIKE ? ORDER BY id DESC",
            (hoy + "%",))]


def cliente_de_mesa(numero_mesa):
    """Nombre del cliente que esta hoy en esa mesa, o vacio si no hay ninguno.

    Una mesa tambien se puede ocupar sin registrar cliente. Por eso, si el ultimo
    cliente de la mesa ya pago y la mesa no tiene comandas abiertas, se toma como
    que ese cliente ya se fue y no se lo sugiere para la ocupacion nueva.
    """
    hoy = datetime.now().strftime("%Y-%m-%d")
    with conexion() as con:
        cliente = con.execute(
            "SELECT nombre, llegada FROM clientes WHERE mesa = ? AND llegada LIKE ?"
            " ORDER BY id DESC LIMIT 1", (numero_mesa, hoy + "%")).fetchone()
        if cliente is None:
            return ""
        abierta = con.execute(
            "SELECT 1 FROM comandas WHERE mesa = ? AND estado NOT IN ('cobrada', 'anulada') LIMIT 1",
            (numero_mesa,)).fetchone()
        pago_despues = con.execute(
            "SELECT 1 FROM ventas WHERE mesa = ? AND fecha > ? LIMIT 1",
            (numero_mesa, cliente["llegada"])).fetchone()
    return "" if pago_despues and not abierta else cliente["nombre"]


def clientes_sin_mesa_hoy():
    """Devuelve los clientes registrados hoy que todavía no tienen mesa."""
    hoy = datetime.now().strftime("%Y-%m-%d")
    with conexion() as con:
        return [dict(f) for f in con.execute(
            "SELECT id, nombre, llegada FROM clientes "
            "WHERE mesa IS NULL AND llegada LIKE ? ORDER BY id DESC",
            (hoy + "%",))]


def _asignar_mesa(con, cliente_id, numero_mesa):
    """Valida y asigna una mesa usando la transacción activa de ``con``."""
    cliente = con.execute("SELECT mesa FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    if cliente is None:
        raise ValueError(f"No existe el cliente #{cliente_id}.")
    if cliente["mesa"] is not None:
        raise ValueError(f"El cliente #{cliente_id} ya tiene una mesa asignada.")

    mesa = con.execute("SELECT estado FROM mesas WHERE numero = ?", (numero_mesa,)).fetchone()
    if mesa is None:
        raise ValueError(f"No existe la mesa {numero_mesa}.")
    if mesa["estado"] != "Libre":
        raise ValueError(f"La mesa {numero_mesa} no está libre.")

    # El bloqueo inmediato serializa las asignaciones concurrentes; las condiciones
    # en ambos UPDATE también comprueban que el estado no haya cambiado.
    actualizada = con.execute(
        "UPDATE mesas SET estado = 'Ocupada' WHERE numero = ? AND estado = 'Libre'",
        (numero_mesa,))
    if actualizada.rowcount != 1:
        raise ValueError(f"La mesa {numero_mesa} ya no está disponible.")
    actualizado = con.execute(
        "UPDATE clientes SET mesa = ? WHERE id = ? AND mesa IS NULL",
        (numero_mesa, cliente_id))
    if actualizado.rowcount != 1:
        raise ValueError(f"El cliente #{cliente_id} ya tiene una mesa asignada.")


def asignar_mesa_cliente(cliente_id, numero_mesa):
    """Asigna una mesa existente y libre a un cliente aún sin mesa.

    El vínculo del cliente y el cambio de estado de la mesa son atómicos.
    ``ValueError`` describe por qué no se pudo completar la asignación.
    """
    with conexion() as con:
        con.execute("BEGIN IMMEDIATE")
        _asignar_mesa(con, cliente_id, numero_mesa)


def registrar_mozo(nombre):
    """Agrega un mozo al plantel; si ya estaba registrado no lo duplica."""
    with conexion() as con:
        con.execute("INSERT OR IGNORE INTO mozos (nombre, alta) VALUES (?, ?)",
                    (nombre, datetime.now().strftime(FORMATO_FECHA)))


def listar_mozos():
    with conexion() as con:
        return [f["nombre"] for f in con.execute("SELECT nombre FROM mozos ORDER BY nombre")]


def registrar_venta(mesa, numeros_comandas, subtotal, iva, total):
    with conexion() as con:
        con.execute(
            "INSERT INTO ventas (fecha, mesa, comandas, subtotal, iva, total) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().strftime(FORMATO_FECHA), mesa,
             ",".join(str(n) for n in numeros_comandas),
             redondear(subtotal), redondear(iva), redondear(total)))


def ventas_desde(fecha):
    with conexion() as con:
        return [dict(f) for f in con.execute(
            "SELECT fecha, mesa, comandas, subtotal, iva, total FROM ventas"
            " WHERE fecha >= ? ORDER BY id DESC", (fecha.strftime(FORMATO_FECHA),))]


def platos_vendidos_desde(fecha):
    """Suma las unidades de cada plato en las comandas entregadas o cobradas."""
    with conexion() as con:
        return [dict(f) for f in con.execute(
            """SELECT p.nombre AS plato, SUM(i.cantidad) AS cantidad
               FROM items i
               JOIN comandas c ON c.numero = i.comanda
               JOIN productos p ON p.codigo = i.codigo
               WHERE c.estado IN ('entregada', 'cobrada') AND c.hora >= ?
               GROUP BY p.nombre
               ORDER BY cantidad DESC""",
            (fecha.strftime(FORMATO_FECHA),))]
