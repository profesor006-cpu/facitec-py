from modulos.base_datos import (asignar_mesa_cliente, cargar_mesas,
                                clientes_sin_mesa_hoy, registrar_cliente)
from modulos.entrada import (aviso, error, info, limpiar, ok, pausa, pedir,
                             pedir_entero, pedir_opcion, pedir_texto, titulo)


# Representa a una persona que llega al restaurante.
class Cliente:

    def __init__(self, nombre):
        self.nombre = nombre
        self.mesa = None

    def sentarse(self, mesa):
        self.mesa = mesa

    def mostrar_informacion(self):
        print("\n--- INFORMACION DEL CLIENTE ---")
        print(f"Nombre: {self.nombre}")
        if self.mesa is not None:
            print(f"Mesa: {self.mesa.numero}")
        else:
            print("Mesa: Sin asignar")


def _registrar():
    nombre = pedir_texto("Nombre del cliente", "Arturo Fleitas", minimo=3,
                         maximo=40, solo_letras=True)
    if nombre is None:
        return

    cliente = Cliente(nombre)
    cliente.id = registrar_cliente(nombre)
    print()
    ok("Cliente registrado correctamente; queda pendiente de asignación de mesa.")
    cliente.mostrar_informacion()


def _mostrar_pendientes(clientes):
    if not clientes:
        aviso("No hay clientes de hoy pendientes de mesa.")
        return
    for cliente in clientes:
        print(f"  #{cliente['id']}  {cliente['nombre']}  "
              f"({cliente['llegada'][11:16]})")


def _asignar(restaurante):
    pendientes = clientes_sin_mesa_hoy()
    if not pendientes:
        aviso("No hay clientes de hoy pendientes de mesa.")
        return

    mesas = cargar_mesas()
    libres = [mesa for mesa in mesas.values() if mesa.estado == "Libre"]
    if not libres:
        aviso("No hay mesas disponibles. El cliente sigue registrado sin mesa.")
        return

    titulo("ASIGNAR MESA A UN CLIENTE")
    info("Clientes de hoy sin mesa:")
    _mostrar_pendientes(pendientes)
    id_cliente = pedir_entero("ID del cliente", str(pendientes[0]["id"]), minimo=1)
    if id_cliente is None:
        return
    if not any(cliente["id"] == id_cliente for cliente in pendientes):
        error("El ID no corresponde a un cliente de hoy pendiente de mesa.")
        return

    print("\nMesas disponibles:")
    for mesa in libres:
        print(f"  Mesa {mesa.numero} ({mesa.capacidad} personas)")
    numero_mesa = pedir_entero("Numero de mesa", str(libres[0].numero), minimo=1)
    if numero_mesa is None:
        return
    if numero_mesa not in {mesa.numero for mesa in libres}:
        error("La mesa no existe o no está disponible.")
        return

    try:
        asignar_mesa_cliente(id_cliente, numero_mesa)
    except ValueError as exc:
        error(str(exc))
        return

    # main.py conserva mesas en memoria y las vuelve a guardar al salir del módulo.
    # Recargar aquí evita que esa copia antigua revierta la asignación de SQLite.
    if restaurante is not None and hasattr(restaurante, "mesas"):
        restaurante.mesas.clear()
        restaurante.mesas.update(cargar_mesas())
    cliente = next(c for c in pendientes if c["id"] == id_cliente)
    ok(f"Mesa {numero_mesa} asignada a {cliente['nombre']}.")


def menu(restaurante=None):
    """Registra clientes y permite asignarles mesas más adelante."""
    while True:
        limpiar()
        titulo("MODULO CLIENTE")
        print("1. Registrar cliente (sin asignar mesa)")
        print("2. Asignar mesa a un cliente de hoy")
        print("3. Consultar clientes de hoy sin mesa")
        print("0. Volver al menu principal\n")
        opcion = pedir_opcion("Opcion", "0123", "1")

        if opcion == "0":
            break
        if opcion == "1":
            _registrar()
        elif opcion == "2":
            _asignar(restaurante)
        elif opcion == "3":
            titulo("CLIENTES DE HOY SIN MESA")
            _mostrar_pendientes(clientes_sin_mesa_hoy())
        pausa()
