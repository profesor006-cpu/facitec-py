"""Moneda del sistema.

Todos los montos se guardan y se calculan en dolares, con dos decimales. El curso reune
alumnos de varios paises y el dolar se entiende en todos.

Para mostrar un monto se usa usd(): usd(9.5) da "US$ 9,50" y usd(1234.5) da
"US$ 1.234,50", con punto de miles y coma decimal como se escribe en la region.
"""
SIMBOLO = "US$"

# Cotizacion fija para pasar a dolares los datos que estaban en guaranies: las bases y los
# JSON viejos y los precios reales de los locales de Katuete. Es un valor redondo dentro de
# lo que vario el dolar en Paraguay durante 2026 (entre 5.900 y 6.500 guaranies)
GUARANIES_POR_DOLAR = 6000


def redondear(valor):
    """Deja un monto en centavos para que las sumas no arrastren decimales de mas."""
    return round(float(valor), 2)


def de_guaranies(valor):
    return redondear(valor / GUARANIES_POR_DOLAR)


def usd(valor, decimales=2):
    """Monto listo para mostrar; con decimales=0 sirve para totales grandes."""
    texto = f"{valor:,.{decimales}f}"
    # Python escribe 1,234.50 y aca se escribe 1.234,50: se cambian los dos signos
    texto = texto.replace(",", "#").replace(".", ",").replace("#", ".")
    return f"{SIMBOLO} {texto}"
