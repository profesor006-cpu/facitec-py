"""Cálculos y presentación compartidos por las pantallas de desperdicio."""
import altair as alt
import streamlit as st

from modulos.datos_analisis import datos_analisis


def cargar_datos():
    origen = st.radio("Origen de los datos", ["Simulados", "Registrados"], horizontal=True)
    datos = datos_analisis(origen={"Simulados": "simulado", "Registrados": "real"}[origen])
    if origen == "Simulados":
        st.info("Datos simulados para la demostración de KaruTech.")
    if datos.empty:
        st.warning("No hay registros para el origen seleccionado.")
        st.stop()
    return datos


def agrupar_merma(datos, campo):
    resumen = (datos.groupby(campo, as_index=False)
               .agg(preparado=("preparado", "sum"), desperdicio=("desperdicio", "sum")))
    resumen["porcentaje"] = 100 * resumen["desperdicio"].div(
        resumen["preparado"].where(resumen["preparado"] > 0))
    return resumen.sort_values("porcentaje", ascending=False)


def porcentaje_texto(valor):
    return f"{valor:.1f} %".replace(".", ",")


def grafico_merma(resumen, campo, etiqueta, altura):
    grafico = alt.Chart(resumen).mark_bar(color="#A65D3F", cornerRadiusEnd=4).encode(
        x=alt.X("porcentaje:Q", title="% de porciones preparadas"),
        y=alt.Y(f"{campo}:N", title=None, sort="-x"),
        tooltip=[alt.Tooltip(f"{campo}:N", title=etiqueta),
                 alt.Tooltip("desperdicio:Q", title="Porciones desperdiciadas"),
                 alt.Tooltip("porcentaje:Q", title="Desperdicio (%)", format=".1f")],
    ).properties(height=altura)
    st.altair_chart(grafico, use_container_width=True)
