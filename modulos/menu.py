from modulos.base_datos import conexion
from modulos.entrada import (error, info, limpiar, ok, pausa, pedir,
                             pedir_entero, titulo)
from modulos.moneda import usd


# Precios en dolares, parecidos a los de un restaurante comun de la region
INICIALES = {
    "P1": ("Pizza Napolitana", 10.00),
    "P2": ("Hamburguesa clásica", 6.00),
    "P3": ("Lasaña", 8.50),
    "P4": ("Milanesa con papas", 8.00),
    "P5": ("Lomito completo", 9.00),
    "P6": ("Sopa paraguaya", 3.00),
    "B1": ("Agua mineral", 1.50),
    "B2": ("Coca-Cola", 2.00),
    "B3": ("Jugo natural", 2.50),
}

# Precios que tenia la carta inicial cuando el sistema usaba guaranies. Solo se usan para
# reconocer esos platos en una base vieja y darles el precio nuevo de arriba
PRECIOS_EN_GUARANIES = {"P1": 60000, "P2": 35000, "P3": 52000, "P4": 50000, "P5": 55000,
                        "P6": 18000, "B1": 8000, "B2": 12000, "B3": 15000}

# Tipo de comida y forma de guardarla de cada plato, para el analisis de desperdicio
DETALLES = {
    "P1": ("Pastas y masas", "Refrigerado"),
    "P2": ("Minutas", "Refrigerado"),
    "P3": ("Pastas y masas", "Refrigerado"),
    "P4": ("Minutas", "Congelado"),
    "P5": ("Minutas", "Refrigerado"),
    "P6": ("Comida típica", "Ambiente"),
    "B1": ("Bebidas", "Ambiente"),
    "B2": ("Bebidas", "Ambiente"),
    "B3": ("Bebidas", "Refrigerado"),
}
SIN_CATEGORIA = "Sin categoría"


class Producto:

    def __init__(self, codigo, nombre, precio, disponible=True, categoria=None, almacenamiento=None):
        self.codigo = codigo
        self.nombre = nombre
        self.precio = precio
        self.disponible = disponible
        # Si no se indica, se toma de DETALLES; un producto nuevo queda sin categoria
        categoria_conocida, almacenamiento_conocido = DETALLES.get(codigo, (SIN_CATEGORIA, "Ambiente"))
        self.categoria = categoria or categoria_conocida
        self.almacenamiento = almacenamiento or almacenamiento_conocido

    def mostrar_informacion(self):
        estado = "" if self.disponible else "  (AGOTADO)"
        print(f"  {self.codigo}  {self.nombre:<24} {usd(self.precio):>11}{estado}")


class Carta:

    def __init__(self):
        self.productos = {}
        self.cargar()

    def cargar(self):
        """Lee la carta de la base, o la crea con los productos iniciales la primera vez."""
        with conexion() as con:
            filas = con.execute(
                "SELECT codigo, nombre, precio, disponible, categoria, almacenamiento"
                " FROM productos ORDER BY rowid").fetchall()
        if not filas:
            for codigo, (nombre, precio) in INICIALES.items():
                self.productos[codigo] = Producto(codigo, nombre, precio)
            self.guardar()
            return
        sin_detalle = False
        for fila in filas:
            # Una base creada antes de estas columnas trae la categoria vacia y se completa sola
            categoria = None if fila["categoria"] == SIN_CATEGORIA else fila["categoria"]
            almacenamiento = None if categoria is None else fila["almacenamiento"]
            sin_detalle = sin_detalle or categoria is None
            self.productos[fila["codigo"]] = Producto(
                fila["codigo"], fila["nombre"], fila["precio"], bool(fila["disponible"]),
                categoria, almacenamiento)
        if sin_detalle:
            self.guardar()

    def guardar(self):
        """Guarda la carta completa; si un producto ya existe, solo se actualiza."""
        with conexion() as con:
            con.executemany(
                """INSERT INTO productos (codigo, nombre, precio, disponible, categoria, almacenamiento)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(codigo) DO UPDATE SET nombre = excluded.nombre,
                       precio = excluded.precio, disponible = excluded.disponible,
                       categoria = excluded.categoria, almacenamiento = excluded.almacenamiento""",
                [(p.codigo, p.nombre, p.precio, int(p.disponible), p.categoria, p.almacenamiento)
                 for p in self.productos.values()])

    def obtener(self, codigo):
        return self.productos.get(codigo.upper())

    def mostrar(self, solo_disponibles=False):
        print("\n--- CARTA DEL RESTAURANTE ---")
        for producto in self.productos.values():
            if solo_disponibles and not producto.disponible:
                continue
            producto.mostrar_informacion()

    def buscar(self, texto):
        """Busca por nombre recorriendo toda la carta con búsqueda lineal."""
        texto = texto.lower()
        return [p for p in self.productos.values() if texto in p.nombre.lower()]

    def ordenar_por_precio(self):
        """Ordena los productos de menor a mayor precio con el método burbuja."""
        lista = list(self.productos.values())
        for i in range(len(lista) - 1):
            for j in range(len(lista) - 1 - i):
                if lista[j].precio > lista[j + 1].precio:
                    lista[j], lista[j + 1] = lista[j + 1], lista[j]
        return lista

    def combo_optimo(self, presupuesto):
        """Arma el combo que mejor aprovecha el presupuesto con programación dinámica.

        Es el problema de la mochila: cada producto entra entero o no entra. La tabla
        guarda la solución de cada subproblema para no tener que recalcularla.
        """
        # Se trabaja en centavos para que la tabla tenga columnas enteras; con un
        # presupuesto de US$ 20 son 2.000 columnas, que se recorren rapido
        lista = [p for p in self.productos.values() if p.disponible]
        pesos = [round(p.precio * 100) for p in lista]
        # Si el presupuesto alcanza para toda la carta, la tabla no necesita ser mas ancha;
        # sin este limite, US$ 100.000 serian diez millones de columnas y se trabaria
        capacidad = min(round(presupuesto * 100), sum(pesos))
        if capacidad <= 0 or not lista:
            return [], 0

        # dp[i][w] es el mayor gasto posible con los primeros i productos y capacidad w
        dp = [[0] * (capacidad + 1) for _ in range(len(lista) + 1)]
        for i in range(1, len(lista) + 1):
            for w in range(capacidad + 1):
                if pesos[i - 1] <= w:
                    dp[i][w] = max(pesos[i - 1] + dp[i - 1][w - pesos[i - 1]], dp[i - 1][w])
                else:
                    dp[i][w] = dp[i - 1][w]

        # Recorriendo la tabla hacia atrás se sabe qué productos entraron: si el valor
        # cambió al sumar el producto i, es porque ese producto fue elegido
        elegidos, w = [], capacidad
        for i in range(len(lista), 0, -1):
            if dp[i][w] != dp[i - 1][w]:
                elegidos.append(lista[i - 1])
                w -= pesos[i - 1]
        elegidos.reverse()
        return elegidos, dp[len(lista)][capacidad] / 100

    def cambiar_disponibilidad(self, codigo):
        producto = self.obtener(codigo)
        if producto:
            producto.disponible = not producto.disponible
            self.guardar()
        return producto


def obtener_carta(restaurante):
    """Devuelve la carta del restaurante, y la crea si el módulo se usa solo."""
    if restaurante is None:
        return Carta()
    if getattr(restaurante, "carta", None) is None:
        restaurante.carta = Carta()
    return restaurante.carta


# Texto de ayuda que aparece arriba del menu
AYUDA = [
    "MENU: consulte la carta, busque platos, vea precios y lo más vendido.",
    "Codigos de platos: letra y numero, por ejemplo  P1  (plato) o  B2  (bebida)",
    "Presupuesto: dolares enteros, sin puntos ni comas, por ejemplo  20",
]


def menu(restaurante=None):
    carta = obtener_carta(restaurante)

    # Despues de cada opcion se espera un Enter antes de limpiar, asi se alcanza a leer el resultado
    esperar = False

    while True:
        if esperar:
            pausa()
        limpiar()   # pantalla limpia en cada vuelta: la terminal no se llena de texto
        titulo("MODULO MENU")
        for linea in AYUDA:
            info(linea)
        print("1. Ver carta")
        print("2. Buscar producto")
        print("3. Ordenar por precio")
        print("4. Combo óptimo según presupuesto")
        print("5. Marcar producto agotado o disponible")
        print("6. Reportes de platos más vendidos (gráficos)")
        print("0. Volver")
        opcion = pedir("Opcion", "escriba el numero y Enter, ej.: 1")
        esperar = True
        print()

        if opcion == "1":
            carta.mostrar()

        elif opcion == "2":
            texto = pedir("Buscar", "parte del nombre del plato, ej.: milanesa")
            if not texto:
                # Un texto vacio coincidiria con todos los productos: se avisa en vez de listar todo
                error("No escribió nada para buscar. Escriba parte del nombre\n"
                      "de un plato, por ejemplo: milanesa.")
                continue
            resultados = carta.buscar(texto)
            if not resultados:
                error("No hay ningún producto cuyo nombre contenga ese texto.")
            for producto in resultados:
                producto.mostrar_informacion()

        elif opcion == "3":
            for producto in carta.ordenar_por_precio():
                producto.mostrar_informacion()

        elif opcion == "4":
            # pedir_entero repite la pregunta si hay letras, decimales o un 0, y Enter vacio cancela
            presupuesto = pedir_entero("Presupuesto en US$", "20", minimo=1)
            if presupuesto is None:
                continue
            elegidos, total = carta.combo_optimo(presupuesto)
            if not elegidos:
                error("Con ese presupuesto no alcanza ni para el producto más\n"
                      f"barato de la carta, que cuesta {usd(min(p.precio for p in carta.productos.values()))}.")
                continue
            for producto in elegidos:
                producto.mostrar_informacion()
            ok(f"TOTAL: {usd(total)} (sobra {usd(presupuesto - total)})")

        elif opcion == "5":
            carta.mostrar()
            producto = carta.cambiar_disponibilidad(
                pedir("Codigo", "uno de la lista de arriba, ej.: P1 o B2"))
            if producto is None:
                error("Ese código no está en la carta. Hay que escribir uno de los\n"
                      "que aparecen en la lista de arriba, por ejemplo P1 o B2.")
            else:
                ok(f"{producto.nombre}: "
                   f"{'disponible' if producto.disponible else 'AGOTADO'}")

        elif opcion == "6":
            # Se importa aca y no arriba porque reportes usa el modulo Mozo, que a su
            # vez importa este archivo; asi tampoco hace falta pandas para usar la carta
            try:
                from modulos.reportes import mostrar_reportes
            except ImportError:
                error("Para ver los gráficos hay que instalar pandas y matplotlib:\n"
                      "py -m pip install pandas matplotlib")
                continue
            mostrar_reportes(carta)

        elif opcion == "0":
            break   # vuelve al menu principal sin esperar Enter

        else:
            # Cualquier otra cosa no es una opcion del menu
            error(f"'{opcion}' no es una opción del menú. Escriba uno de los\n"
                  "números de la lista, por ejemplo 1.")
