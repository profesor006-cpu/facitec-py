"""Clasifica los platos con dos umbrales ajustables de desperdicio."""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modulos.resumen_desperdicio import agrupar_merma, cargar_datos, porcentaje_texto

ESTILOS = {
    "🟢 Bajo": "background-color: #DCFCE7; color: #14532D",
    "🟡 Medio": "background-color: #FEF3C7; color: #78350F",
    "🔴 Alto": "background-color: #FEE2E2; color: #7F1D1D",
}


def mostrar():
    st.title("Clasificación")
    datos = cargar_datos()
    izquierda, derecha = st.columns(2)
    bajo = izquierda.number_input("Límite de desperdicio bajo (%)", 0.0, 99.0, 8.0, step=1.0)
    medio = derecha.number_input("Límite de desperdicio medio (%)", 1.0, 100.0, 15.0, step=1.0)
    if bajo >= medio:
        st.warning("El límite de desperdicio bajo debe ser menor que el límite medio.")
        return

    platos = agrupar_merma(datos, "plato")
    rangos = pd.cut(platos["porcentaje"], bins=[float("-inf"), bajo, medio, float("inf")],
                    labels=list(ESTILOS))
    platos["nivel"] = rangos.astype(object).fillna("Sin preparación registrada")
    vista = platos.rename(columns={
        "plato": "Plato",
        "preparado": "Porciones preparadas",
        "desperdicio": "Porciones desperdiciadas",
        "porcentaje": "Desperdicio (%)",
        "nivel": "Nivel",
    })
    estilos = vista.style.apply(lambda nivel: nivel.map(ESTILOS).fillna(""), subset=["Nivel"])
    st.dataframe(estilos, hide_index=True, use_container_width=True, column_config={
        "Desperdicio (%)": st.column_config.NumberColumn(format="%.1f"),
    })

    st.subheader("Conclusión")
    altos = (platos["nivel"] == "🔴 Alto").sum()
    evaluados = platos.dropna(subset=["porcentaje"])
    if evaluados.empty:
        st.write("Se necesitan porciones preparadas para clasificar los platos.")
        return
    mayor = evaluados.iloc[0]
    st.write(f"{altos} de {len(evaluados)} platos evaluados superan el límite medio. "
             f"{mayor.plato} encabeza la tabla con {porcentaje_texto(mayor.porcentaje)}.")


mostrar()
