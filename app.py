"""Interfaz web de KaruTech hecha con Streamlit.

El menu lateral tiene dos partes:
  Analisis   lo que se ve primero: el analisis de desperdicio que pide la propuesta.
  Operacion  lo que ya funcionaba: mesas, mozo, cocina, caja y el registro de desperdicio.

Cada pantalla de Analisis vive en su propio archivo dentro de paginas/ (ver ANALISIS).
Si el archivo todavia no existe, el menu muestra una pantalla "en construccion" y la
pantalla aparece sola cuando el archivo se sube. Solo se edita este archivo para
agregar o renombrar pantallas.

Se ejecuta con:  py -m streamlit run app.py
"""
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import streamlit as st
from PIL import Image

from modulos import operacion

RAIZ = Path(__file__).resolve().parent
LOGO_KARUTECH = RAIZ / "assets" / "Logo_KaruTech_ladrillos_terracota_y_llama_naranja.png"

st.set_page_config(page_title="KaruTech", page_icon="🍽️", layout="wide")

st.markdown("""
<style>

    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1500px;
    }

    h1, h2, h3 {
        color: #141010;
        font-weight: 700;
    }

    [data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2CDBB;
        border-radius: 15px;
        padding: 1.2rem;
        box-shadow: 0 3px 10px rgba(20, 16, 16, 0.05);
        transition: all 0.2s ease;
    }

    [data-testid="stMetric"]:hover {
        border-color: #FF6600;
        box-shadow: 0 5px 15px rgba(20, 16, 16, 0.09);
        transform: translateY(-2px);
    }

    [data-testid="stMetricLabel"] {
        color: #6B5A50;
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #141010;
        font-weight: 750;
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid #E2CDBB;
    }

    button[data-testid$="Primary"]:not(:disabled) {
        background: #FF6600;
        border: 1px solid #A65D3F;
        color: #FFFFFF;
        border-radius: 10px;
        font-weight: 650;
    }

    button[data-testid$="Primary"]:hover:not(:disabled) {
        background: #E55A00;
        color: #FFFFFF;
    }

    button[data-testid$="Primary"]:focus-visible {
        outline: 2px solid #A65D3F;
        outline-offset: 2px;
    }

    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        border: 1px solid #E2CDBB;
        border-radius: 12px;
        overflow: hidden;
    }

    hr {
        border-color: #EBD9C9;
    }

    [data-testid="stSidebar"] [data-testid="stPageLink"] img {
        width: 28px;
        height: 28px;
        max-height: none;
        object-fit: contain;
        vertical-align: middle;
    }

    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {
        border-radius: 10px;
        color: #141010;
        min-height: 36px;
    }

    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover {
        background: #FBE3D0;
    }

    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"][aria-current="page"] {
        background: #FBD9BF;
        font-weight: 700;
    }

    .st-key-karutech-titulo-analisis h1::after {
        content: "";
        display: inline-block;
        width: 1.1em;
        height: 1.1em;
        margin-inline-start: 0.25em;
        vertical-align: middle;
        background: var(--karutech-icono-titulo) center / contain no-repeat;
    }
</style>
""", unsafe_allow_html=True)


# Pantallas de Analisis: (titulo, archivo dentro de paginas/, módulo del icono PNG, url)
ANALISIS = [
    ("Panel principal", "panel_principal.py", "Panel principal", "panel"),
    ("Calidad de datos", "calidad_datos.py", "Calidad de datos", "calidad-de-datos"),
    ("Tipos de comida", "tipos_comida.py", "Tipos de comida", "tipos-de-comida"),
    ("Almacenamiento", "almacenamiento.py", "Almacenamiento", "almacenamiento"),
    ("Eventos y estaciones", "eventos_estaciones.py", "Eventos y estaciones", "eventos-y-estaciones"),
    ("Clasificación", "clasificacion.py", "Clasificación", "clasificacion"),
    ("Comparar locales", None, "Comparar locales", "comparar-locales"),
    ("Recomendaciones", "recomendaciones.py", "Recomendaciones", "recomendaciones"),
]

# Pantallas de Operacion: (titulo, modulos de operacion.py que muestra, módulo del icono PNG, url)
OPERACION = [
    ("Resumen del día", ["Inicio"], "Inicio", "resumen"),
    ("Registrar desperdicio", ["Desperdicio"], "Desperdicio", "registrar-desperdicio"),
    ("Cocina y mozo", ["Mozo", "Cocina"], "Mozo", "cocina-y-mozo"),
    ("Mesas y clientes", ["Mesas", "Clientes"], "Mesas y clientes", "mesas-y-clientes"),
    ("Caja y menú", ["Caja", "Menú"], "Caja y menú", "caja-y-menu"),
    ("Reportes", ["Reportes"], "Reportes", "reportes"),
]


def pantalla_operacion(modulos):
    """Pantalla de Operacion: una sola, o varias en pestañas."""
    def dibujar():
        if len(modulos) == 1:
            operacion.mostrar(modulos[0])
        else:
            for pestana, modulo in zip(st.tabs(modulos), modulos):
                with pestana:
                    operacion.mostrar(modulo)
    return dibujar


def pantalla_comparar_locales():
    operacion.mostrar("Datasets", titulo="Comparar locales")


def pantalla_en_construccion(titulo, archivo):
    def dibujar():
        st.title(titulo)
        st.info(f"Esta pantalla todavía no está lista. Aparece sola cuando se sube "
                f"`paginas/{archivo}`.")
    return dibujar


def paginas_de_analisis():
    paginas = []
    for titulo, archivo, _, url in ANALISIS:
        if archivo is None:
            destino = pantalla_comparar_locales
        elif (RAIZ / "paginas" / archivo).exists():
            destino = str(RAIZ / "paginas" / archivo)
        else:
            destino = pantalla_en_construccion(titulo, archivo)
        paginas.append(st.Page(destino, title=titulo, url_path=url,
                               default=(url == "panel")))
    return paginas


def paginas_de_operacion():
    return [st.Page(pantalla_operacion(modulos), title=titulo, url_path=url)
            for titulo, modulos, _, url in OPERACION]


st.logo(str(LOGO_KARUTECH), size="large")
st.sidebar.caption("De la mesa a la caja")
# El mozo elegido se guarda en la sesion y no en el campo, asi no se pierde al cambiar de pagina
st.session_state.setdefault("mozo_actual", None)
if st.session_state.mozo_actual:
    st.sidebar.success(f"Mozo en turno: {st.session_state.mozo_actual}")

@lru_cache(maxsize=None)
def imagen_icono(modulo):
    """Reutiliza los PNG existentes en un tamaño adecuado para la interfaz."""
    with Image.open(operacion.ruta_icono_modulo(modulo)) as original:
        icono = original.convert("RGBA")
    icono.thumbnail((96, 96), Image.Resampling.LANCZOS)
    archivo = BytesIO()
    icono.save(archivo, format="PNG", optimize=True)
    return "data:image/png;base64," + b64encode(archivo.getvalue()).decode("ascii")


analisis = paginas_de_analisis()
operaciones = paginas_de_operacion()
menu = st.navigation({"Análisis": analisis, "Operación": operaciones}, position="hidden")

with st.sidebar:
    for seccion, paginas, opciones in (
        ("Análisis", analisis, ANALISIS),
        ("Operación", operaciones, OPERACION),
    ):
        st.markdown(f"**{seccion}**")
        for pagina, (titulo, _, icono, _) in zip(paginas, opciones):
            st.page_link(pagina, label=f"![]({imagen_icono(icono)}) {titulo}")

# Comparar locales y las pantallas de operación ya muestran su PNG junto al título.
iconos_analisis = {
    pagina.url_path: icono
    for pagina, (_, archivo, icono, _) in zip(analisis, ANALISIS)
    if archivo is not None
}
if menu.url_path in iconos_analisis:
    imagen = imagen_icono(iconos_analisis[menu.url_path])
    st.markdown(
        f'<style>.st-key-karutech-titulo-analisis {{'
        f'--karutech-icono-titulo: url("{imagen}");'
        '}</style>',
        unsafe_allow_html=True,
    )
    with st.container(key="karutech-titulo-analisis"):
        menu.run()
else:
    menu.run()
