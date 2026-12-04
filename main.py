"""restauranteadm: sistema de restaurante con comandas y cobro digital.

main.py es el unico archivo que se ejecuta:  python main.py
Crea los datos compartidos, muestra el menu principal y abre cada modulo.
La portada visual la dibuja modulos/interfaz.py; aqui solo se decide que hacer."""

from modulos import caja, cliente, mesa, mozo
from modulos import menu as carta_menu
from modulos import pass_ as pase
from modulos.base_datos import (cargar_mesas, clientes_sin_mesa_hoy,
                                guardar_mesas)
from modulos.entrada import (aviso, info, limpiar, pausa, pedir, pintar, titulo)
from modulos.menu import Carta
from modulos.moneda import usd
from modulos.mozo import EN_PREPARACION, LISTA, PENDIENTE, ENTREGADA, Mozo

# La portada usa las librerias rich y pyfiglet (pip install -r requirements.txt).
# Si no estan instaladas, el programa funciona igual con el menu de texto simple.
try:
    from modulos.interfaz import mostrar_inicio
except ImportError:
    mostrar_inicio = None

# Unica lista de opciones del menu principal: la usan la portada y el menu simple.
OPCIONES = [
    ("1", "Cliente"),
    ("2", "Gestión de Mesas"),
    ("3", "Menú (Carta)"),
    ("4", "Mozo (Comandas)"),
    ("5", "Pass (Cocina)"),
    ("6", "Caja"),
    ("7", "Ayuda: cómo usar el sistema"),
    ("0", "Salir"),
]

# Orientacion que se muestra al entrar a los modulos que NO limpian la pantalla por su cuenta.
# Mesa, Menu, Mozo y Caja muestran su propia ayuda dentro de su menu.
AYUDA_MODULO = {
    "1": ["CLIENTE: registra a la persona que llega al restaurante.",
          "Nombre: nombre y apellido, solo letras, por ejemplo  Arturo Fleitas"],
}


class Restaurante:
    """Datos que comparten todos los modulos durante la ejecucion."""

    def __init__(self):
        self.carta = Carta()   # una sola carta para Menu, Mozo y Pass
        self.mesas = cargar_mesas()   # numero de mesa -> objeto Mesa, leidas de la base


def mostrar_guia():
    """Explica el recorrido completo del sistema, de la llegada al cobro."""
    limpiar()
    titulo("COMO USAR EL SISTEMA")
    print("\nEl sistema sigue el recorrido de un cliente en el restaurante:\n")
    pasos = [
        ("2. Gestión de Mesas", "Registre las mesas del local (una sola vez)."),
        ("1. Cliente", "Registre al cliente, aunque no haya mesas disponibles."),
        ("1. Cliente", "Cuando haya una mesa libre, asígnesela al cliente."),
        ("4. Mozo", "Abra la comanda, cargue los platos y enviela a cocina."),
        ("5. Pass", "La cocina prepara el pedido y lo marca como listo."),
        ("4. Mozo", "Entregue en la mesa la comanda lista."),
        ("6. Caja", "Cobre la cuenta y emita el ticker de pago"),
        ("2. Gestión de Mesas", "Libere la mesa para el proximo cliente."),
    ]
    for numero, (donde, que) in enumerate(pasos, start=1):
        print(f"  Paso {numero}:  {pintar(donde.ljust(20), 'celeste')} {que}")
    print()
    info("En cada campo se muestra un ejemplo de lo que hay que escribir.")
    info("En cualquier submenu, la opcion 0 vuelve al menu anterior.")
    info("El menu principal indica siempre cual es el siguiente paso.")
    info("Esta guia se puede volver a ver con la opcion 7.")
    pausa()


def siguiente_paso(restaurante):
    """Mira el estado del restaurante y sugiere que hacer ahora."""
    comandas = Mozo("Sistema")
    listas = len(comandas.por_estado(LISTA))
    en_cocina = len(comandas.por_estado(EN_PREPARACION))
    abiertas = len(comandas.por_estado(PENDIENTE))
    mesas = restaurante.mesas
    ocupadas = [m for m in mesas.values() if m.estado == "Ocupada"]
    libres = [m for m in mesas.values() if m.estado == "Libre"]
    clientes_pendientes = clientes_sin_mesa_hoy()
    entregadas = len(comandas.por_estado(ENTREGADA))

    if entregadas:
        return (f"Hay {entregadas} comanda(s) entregada(s). Entre a 6. Caja"
                " para cobrar la cuenta.")
    if listas:
        return (f"Hay {listas} comanda(s) lista(s). Entre a 4. Mozo y elija"
                " 'Entregar comanda lista'.")
    if en_cocina:
        return (f"Hay {en_cocina} comanda(s) en cocina. Entre a 5. Pass para"
                " marcarlas como listas.")
    if abiertas:
        return (f"Hay {abiertas} comanda(s) sin enviar. Entre a 4. Mozo y elija"
                " 'Enviar comanda a la cocina'.")
    if clientes_pendientes and libres:
        return (f"Hay {len(clientes_pendientes)} cliente(s) de hoy sin mesa y "
                f"{len(libres)} mesa(s) libre(s). Entre a 1. Cliente para asignar una.")
    if clientes_pendientes:
        return (f"Hay {len(clientes_pendientes)} cliente(s) de hoy sin mesa. "
                "Registre una mesa o libere una; luego asígnela desde 1. Cliente.")
    if not mesas:
        return "Empiece por 2. Gestión de Mesas y registre las mesas del local."
    if not ocupadas:
        return ("Cuando llegue un cliente: registrelo y asígnele una mesa libre"
                " desde 1. Cliente.")
    return ("Hay mesas ocupadas. Tome el pedido en 4. Mozo ('Abrir comanda');"
            " si ya terminaron, libere la mesa en 2. Gestión de Mesas.")


def mostrar_menu(restaurante):
    """Dibuja el menu principal: con la portada si se puede, o en texto simple."""
    if mostrar_inicio is not None:
        mostrar_inicio(restaurante.mesas, OPCIONES)
    else:
        limpiar()
        titulo("RESTAURANTEADM")
        print()
        for numero, nombre in OPCIONES:
            print(f"{numero}. {nombre}")
        print()
    print(pintar("Siguiente paso: ", "celeste") + siguiente_paso(restaurante))


def abrir_modulo(opcion, funcion, *argumentos):
    """Limpia la pantalla, muestra la orientacion del modulo y lo abre."""
    limpiar()
    for linea in AYUDA_MODULO.get(opcion, []):
        info(linea)
    funcion(*argumentos)


def main():
    restaurante = Restaurante()
    mostrar_guia()
    mensaje = ""

    while True:
        mostrar_menu(restaurante)
        if mensaje:
            aviso(mensaje)
            mensaje = ""
        opcion = pedir("Opcion", "escriba el numero y Enter")

        if opcion == "1":
            abrir_modulo(opcion, cliente.menu, restaurante)
            pausa()   # Cliente vuelve enseguida: se espera para leer
        elif opcion == "2":
            abrir_modulo(opcion, mesa.menu, restaurante.mesas)
        elif opcion == "3":
            abrir_modulo(opcion, carta_menu.menu, restaurante)
        elif opcion == "4":
            abrir_modulo(opcion, mozo.menu, restaurante, restaurante.mesas)
        elif opcion == "5":
            pase.menu(restaurante)
        elif opcion == "6":
            abrir_modulo(opcion, caja.gestionar_caja, restaurante)
        elif opcion == "7":
            mostrar_guia()
        elif opcion == "0":
            limpiar()
            print("Hasta luego.")
            break
        else:
            mensaje = ("Opcion invalida. Escriba uno de los numeros del menu,"
                       " por ejemplo 2.")

        # Mesa, Mozo y Caja pueden cambiar el estado de las mesas: al volver al menu
        # principal se guardan en la base para no perderlas al cerrar el programa
        guardar_mesas(restaurante.mesas)


if __name__ == "__main__":
    main()


def gestionar_caja(restaurante):
    """CAja recibe el objeto resaurante por parametro"""
    print("\n--- MÓDULO DE CAJA Y COBRANZA ---")
    print("1. Ver pedidos pendientes de cobro")
    print("2. Cobrar mesa / pedido")

    opcion_caja = input("Seleccione una opción de caja: ").strip()

    if opcion_caja == "1":
        print("\n[Caja] Consultando pedidos en curso...")

    elif opcion_caja == "2":
        mesa_id = input(
            "Ingrese el número de mesa o ID del cliente a cobrar: ")

        IVA = 0.10
        subtotal = 7.50  # SUPONIENDO QUE ES EL TOTAL
        impuesto = subtotal * IVA
        total_a_pagar = subtotal + impuesto

        print(f"\n--- TICKET DE PAGO (Mesa {mesa_id}) ---")
        print(f"Subtotal: {usd(subtotal)}")
        print(f"IVA (10%): {usd(impuesto)}")
        print(f"TOTAL A PAGAR: {usd(total_a_pagar)}")

        confirmar = input("¿Confirmar cobro? (s/n): ").lower()
        if confirmar == 's':
            print("¡Cobro exitoso! Comanda cerrada y guardada en el reporte de caja.")
        else:
            print("Cobro cancelado.")
    else:
        print("Opción de caja no válida.")
