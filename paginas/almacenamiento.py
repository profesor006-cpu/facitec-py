"""Compara el desperdicio según el método de almacenamiento."""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modulos.resumen_desperdicio import (
    agrupar_merma, cargar_datos, grafico_merma, porcentaje_texto,
)


def mostrar():
    st.title("Almacenamiento")
    datos = cargar_datos()
    resumen = agrupar_merma(datos, "almacenamiento")
    servicios = (datos[["almacenamiento", "fecha", "franja"]].drop_duplicates()
                 .groupby("almacenamiento").size())
    resumen["servicios"] = resumen["almacenamiento"].map(servicios)
    resumen["promedio"] = resumen["desperdicio"] / resumen["servicios"]

    st.caption("Cada servicio corresponde a una fecha y una franja. El promedio suma "
               "las porciones descartadas, incluso si se registraron varios platos.")
    medibles = resumen.dropna(subset=["porcentaje"])
    if not medibles.empty:
        grafico_merma(medibles, "almacenamiento", "Almacenamiento", 180)
    vista = resumen.rename(columns={
        "almacenamiento": "Almacenamiento",
        "preparado": "Porciones preparadas",
        "desperdicio": "Porciones desperdiciadas",
        "servicios": "Servicios registrados",
        "promedio": "Desperdicio por servicio",
        "porcentaje": "Desperdicio (%)",
    })
    st.dataframe(vista, hide_index=True, use_container_width=True, column_config={
        "Desperdicio (%)": st.column_config.NumberColumn(format="%.1f"),
        "Desperdicio por servicio": st.column_config.NumberColumn(format="%.2f"),
    })

    st.subheader("Conclusión")
    if len(medibles) >= 2:
        mayor, menor = medibles.iloc[0], medibles.iloc[-1]
        st.write(f"La tasa observada va de {porcentaje_texto(menor.porcentaje)} "
                 f"en {menor.almacenamiento.lower()} a {porcentaje_texto(mayor.porcentaje)} "
                 f"en {mayor.almacenamiento.lower()}. La comparación reúne los platos "
                 "registrados en cada método.")
    else:
        st.write("Se necesitan porciones preparadas en dos métodos para comparar sus tasas.")


mostrar()
