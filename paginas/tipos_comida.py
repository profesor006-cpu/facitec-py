"""Análisis de desperdicio y oferta de las cartas por categoría."""
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from modulos.datos_analisis import datos_analisis
from modulos.menu import Carta

TERRACOTA = "#A65D3F"
NARANJA = "#FF6600"
CARPETA_DATASETS = Path(__file__).resolve().parents[1] / "datasets"
COLUMNAS_CARTA = ["restaurante", "categoria", "producto", "presentacion"]


def resumir(datos):
    resumen = (datos.dropna(subset=["categoria"])
               .groupby("categoria", as_index=False)[["preparado", "desperdicio"]].sum())
    resumen = resumen.loc[resumen["preparado"].gt(0)].copy()
    resumen["porcentaje"] = 100 * resumen["desperdicio"] / resumen["preparado"]
    return resumen.sort_values(["porcentaje", "categoria"], ascending=[False, True])


def texto_extremo(resumen, valor):
    nombres = resumen.loc[resumen["porcentaje"].eq(valor), "categoria"]
    porcentaje = f"{valor:.1f}".replace(".", ",")
    return f"{', '.join(nombres)} ({porcentaje} %)"


def mostrar_desperdicio():
    st.caption("¿Qué categoría pierde la mayor y la menor proporción de lo preparado?")
    origen = st.radio("Origen de los datos", ["Simulado", "Real"], horizontal=True)
    if origen == "Simulado":
        st.info("Los registros de esta vista son simulados.")
    resumen = resumir(datos_analisis(origen=origen.lower()))
    if resumen.empty:
        st.info("Todavía no hay categorías con porciones preparadas para comparar.")
        return

    mayor = resumen["porcentaje"].max()
    menor = resumen["porcentaje"].min()
    grafico = alt.Chart(resumen.assign(mayor=resumen["porcentaje"].eq(mayor))).mark_bar().encode(
        x=alt.X("porcentaje:Q", title="Desperdicio (% de lo preparado)"),
        y=alt.Y("categoria:N", title="Categoría", sort=resumen["categoria"].tolist()),
        color=alt.condition("datum.mayor", alt.value(NARANJA), alt.value(TERRACOTA)),
        tooltip=[alt.Tooltip("categoria:N", title="Categoría"),
                 alt.Tooltip("preparado:Q", title="Porciones preparadas"),
                 alt.Tooltip("desperdicio:Q", title="Porciones desperdiciadas"),
                 alt.Tooltip("porcentaje:Q", title="Desperdicio (%)", format=".2f")],
    )
    st.altair_chart(grafico, width="stretch")
    st.dataframe(resumen.rename(columns={"categoria": "Categoría", "preparado": "Preparadas",
                                        "desperdicio": "Desperdiciadas", "porcentaje": "Desperdicio (%)"})
                 .round({"Desperdicio (%)": 2}), hide_index=True)
    st.subheader("Conclusión")
    if len(resumen) == 1:
        st.write(f"La única categoría comparable es {texto_extremo(resumen, mayor)}.")
    elif mayor == menor:
        st.write(f"Todas las categorías comparables empatan en {mayor:.1f} % de desperdicio.")
    else:
        st.write(f"La mayor proporción corresponde a {texto_extremo(resumen, mayor)} y la menor a "
                 f"{texto_extremo(resumen, menor)}. El porcentaje de cada categoría divide las "
                 "porciones desperdiciadas entre el total de porciones preparadas.")


def mostrar_cartas():
    """Compara la oferta registrada conservando las categorías de cada fuente."""
    internos = pd.DataFrame([
        ("KaruTech", producto.categoria, producto.nombre, "")
        for producto in Carta().productos.values() if producto.disponible
    ], columns=COLUMNAS_CARTA)
    archivos = sorted(CARPETA_DATASETS.glob("menus_restaurantes_externos*.csv"))
    cartas = internos
    if archivos:
        archivo = archivos[0] if len(archivos) == 1 else st.selectbox(
            "CSV de cartas externas", archivos, format_func=lambda ruta: ruta.name)
        try:
            externos = pd.read_csv(archivo, encoding="utf-8-sig")
            requeridos = set(COLUMNAS_CARTA) - {"presentacion"}
            if not requeridos.issubset(externos.columns):
                st.warning("El CSV de cartas externas requiere restaurante, categoría y producto.")
            else:
                externos = externos.reindex(columns=COLUMNAS_CARTA)
                externos["restaurante"] = externos["restaurante"].astype("string").str.strip()
                externos = externos.loc[externos["restaurante"].str.casefold().ne("karutech").fillna(False)]
                cartas = pd.concat([internos, externos], ignore_index=True)
                st.caption(f"Fuentes: menú disponible de KaruTech y {archivo.name}.")
        except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
            st.warning("No se pudo leer la carta externa. Se muestra el menú disponible de KaruTech.")
    else:
        st.info("No se encontró el CSV de cartas externas en datasets. Se muestra el menú de KaruTech.")
    cartas = cartas.copy()
    for campo in COLUMNAS_CARTA:
        cartas[campo] = cartas[campo].astype("string").str.strip()
    cartas = cartas.replace("", pd.NA).dropna(subset=["restaurante", "producto"])
    if cartas.empty:
        st.info("No hay productos de carta para mostrar.")
        return
    cartas["categoria"] = cartas["categoria"].fillna("Sin categoría")
    cartas = cartas.drop_duplicates()
    locales = st.multiselect("Restaurantes", sorted(cartas["restaurante"].unique()),
                             default=sorted(cartas["restaurante"].unique()))
    vista = cartas.loc[cartas["restaurante"].isin(locales)]
    categoria = st.selectbox("Categoría de carta", ["Todas", *sorted(vista["categoria"].unique())])
    if categoria != "Todas":
        vista = vista.loc[vista["categoria"].eq(categoria)]
    if vista.empty:
        st.info("Seleccioná al menos un restaurante con productos en esta vista.")
        return

    resumen = vista.groupby(["restaurante", "categoria"], as_index=False).agg(
        productos=("producto", "nunique"))
    grafico = alt.Chart(resumen).mark_bar().encode(
        x=alt.X("productos:Q", title="Productos distintos", stack=None),
        y=alt.Y("categoria:N", title="Categoría"),
        yOffset="restaurante:N",
        color=alt.Color("restaurante:N", title="Restaurante",
                        scale=alt.Scale(
                            domain=["Aroma Lanches", "Drei Schritte", "El Artesano", "KaruTech"],
                            range=[TERRACOTA, NARANJA, "#00A6C8", "#4D6B51"],
                        )),
        tooltip=["restaurante:N", "categoria:N", "productos:Q"],
    )
    st.altair_chart(grafico, width="stretch")
    st.caption("Se conservan las categorías originales. Los tamaños de un mismo producto cuentan una sola vez por categoría.")
    st.dataframe(vista.sort_values(["restaurante", "categoria", "producto"]).rename(columns={
        "restaurante": "Restaurante", "categoria": "Categoría",
        "producto": "Producto", "presentacion": "Presentación",
    }), hide_index=True)


def mostrar():
    st.title("Tipos de comida")
    vista = st.radio("Vista", ["Desperdicio por categoría", "Cartas por restaurante"], horizontal=True)
    if vista == "Cartas por restaurante":
        mostrar_cartas()
    else:
        mostrar_desperdicio()


mostrar()
