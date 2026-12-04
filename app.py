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
from pathlib import Path

import streamlit as st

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

    [data-testid="stSidebar"] [role="radiogroup"] label {
        border-radius: 10px;
        padding: 0.5rem 0.7rem;
        line-height: 1.6;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label img {
        width: 24px;
        height: 24px;
        max-height: none;
        object-fit: contain;
        vertical-align: middle;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: #FBD9BF;
        font-weight: 700;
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

    /* Menu lateral en dos partes: Analisis y Operacion */
    [data-testid="stSidebarNav"] {
        padding-top: 0.4rem;
    }

    [data-testid="stNavSectionHeader"],
    [data-testid="stSidebarNav"] header {
        color: #A65D3F;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        font-size: 0.78rem;
    }

    [data-testid="stSidebarNavLink"] {
        border-radius: 10px;
        color: #141010;
    }

    [data-testid="stSidebarNavLink"]:hover {
        background: #FBE3D0;
    }

    [data-testid="stSidebarNavLink"][aria-current="page"] {
        background: #FBD9BF;
        border-left: 4px solid #FF6600;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)


# Pantallas de Analisis: (titulo, archivo dentro de paginas/, icono, url)
ANALISIS = [
    ("Panel principal", "panel_principal.py", ":material/dashboard:", "panel"),
    ("Calidad de datos", "calidad_datos.py", ":material/fact_check:", "calidad-de-datos"),
    ("Tipos de comida", "tipos_comida.py", ":material/restaurant:", "tipos-de-comida"),
    ("Almacenamiento", "almacenamiento.py", ":material/ac_unit:", "almacenamiento"),
    ("Eventos y estaciones", "eventos_estaciones.py", ":material/event:", "eventos-y-estaciones"),
    ("Clasificación", "clasificacion.py", ":material/traffic:", "clasificacion"),
    ("Comparar locales", None, ":material/compare_arrows:", "comparar-locales"),
    ("Recomendaciones", "recomendaciones.py", ":material/lightbulb:", "recomendaciones"),
]

# Pantallas de Operacion: (titulo, modulos de operacion.py que muestra, icono, url)
OPERACION = [
    ("Resumen del día", ["Inicio"], ":material/home:", "resumen"),
    ("Registrar desperdicio", ["Desperdicio"], ":material/delete_sweep:", "registrar-desperdicio"),
    ("Cocina y mozo", ["Mozo", "Cocina"], ":material/soup_kitchen:", "cocina-y-mozo"),
    ("Mesas y clientes", ["Mesas", "Clientes"], ":material/table_restaurant:", "mesas-y-clientes"),
    ("Caja y menú", ["Caja", "Menú"], ":material/point_of_sale:", "caja-y-menu"),
    ("Reportes", ["Reportes"], ":material/bar_chart:", "reportes"),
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
    operacion.mostrar("Datasets")


def pantalla_en_construccion(titulo, archivo):
    def dibujar():
        st.title(titulo)
        st.info(f"Esta pantalla todavía no está lista. Aparece sola cuando se sube "
                f"`paginas/{archivo}`.")
    return dibujar


def paginas_de_analisis():
    paginas = []
    for titulo, archivo, icono, url in ANALISIS:
        if archivo is None:
            destino = pantalla_comparar_locales
        elif (RAIZ / "paginas" / archivo).exists():
            destino = str(RAIZ / "paginas" / archivo)
        else:
            destino = pantalla_en_construccion(titulo, archivo)
        paginas.append(st.Page(destino, title=titulo, icon=icono, url_path=url,
                               default=(url == "panel")))
    return paginas


def paginas_de_operacion():
    return [st.Page(pantalla_operacion(modulos), title=titulo, icon=icono, url_path=url)
            for titulo, modulos, icono, url in OPERACION]


st.logo(str(LOGO_KARUTECH), size="large")
st.sidebar.caption("De la mesa a la caja")
# El mozo elegido se guarda en la sesion y no en el campo, asi no se pierde al cambiar de pagina
st.session_state.setdefault("mozo_actual", None)
if st.session_state.mozo_actual:
    st.sidebar.success(f"Mozo en turno: {st.session_state.mozo_actual}")

menu = st.navigation({"Análisis": paginas_de_analisis(), "Operación": paginas_de_operacion()},
                     expanded=True)
menu.run()
