"""Resume el desperdicio del período y las prioridades del último día registrado."""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modulos.resumen_desperdicio import (
    agrupar_merma, cargar_datos, grafico_merma, porcentaje_texto,
)


def perdida_en_dolares(datos):
    if "costo_usd" in datos:
        from modulos.moneda import usd
        return usd(datos["costo_usd"].sum(min_count=1))
    # Compatibilidad con main mientras se integra el PR de moneda.
    total = datos["costo_gs"].sum(min_count=1) / 6000
    return "US$ " + f"{total:,.2f}".translate(str.maketrans(",.", ".,"))


def recomendaciones_del_dia(datos):
    fecha = datos["fecha"].max()
    if datos["fecha"].isna().all():
        st.info("Se necesita una fecha registrada para calcular las recomendaciones.")
        return
    st.caption(f"Último día registrado · {fecha:%d/%m/%Y}")
    dia = datos.loc[datos["fecha"] == fecha]
    platos = agrupar_merma(dia, "plato").dropna(subset=["porcentaje"])
    platos = platos.loc[platos["desperdicio"] > 0]
    if platos.empty:
        st.info("Ningún plato con preparación registrada tuvo merma ese día.")
        return
    plato = platos.iloc[0]
    metodos = agrupar_merma(dia, "almacenamiento").dropna(subset=["porcentaje"])
    with st.container(border=True):
        st.write(f"**Preparación.** Revisar el tamaño de la próxima tanda de "
                 f"**{plato.plato}**. Ese día se desperdiciaron "
                 f"{plato.desperdicio:g} porciones ({porcentaje_texto(plato.porcentaje)}).")
        if not metodos.empty and metodos.iloc[0].porcentaje > 0:
            metodo = metodos.iloc[0]
            st.write(f"**Almacenamiento.** Revisar la rotación de los platos en "
                     f"**{metodo.almacenamiento.lower()}**. Este método registró "
                     f"{porcentaje_texto(metodo.porcentaje)} de merma.")


def mostrar():
    st.title("Panel principal")
    datos = cargar_datos()
    fechas = datos["fecha"].dropna()
    if not fechas.empty:
        st.caption(f"Período analizado · {fechas.min():%d/%m/%Y} al {fechas.max():%d/%m/%Y}")
    categorias = agrupar_merma(datos, "categoria").dropna(subset=["porcentaje"])
    metodos = agrupar_merma(datos, "almacenamiento").dropna(subset=["porcentaje"])
    preparado = datos["preparado"].sum()
    tasa = datos["desperdicio"].sum() / preparado * 100 if preparado > 0 else None

    costo = "costo_usd" if "costo_usd" in datos else "costo_gs"
    completos = datos.notna().all(axis=1)
    cantidades_validas = (
        (datos[["preparado", "vendido", "desperdicio"]] >= 0).all(axis=1)
        & (datos["vendido"] + datos["desperdicio"] <= datos["preparado"])
        & (datos[costo] >= 0)
    )
    calidad = 100 * (completos & cantidades_validas).mean()
    # Dos filas de dos para que montos como US$ 9.749,76 o "Comida típica" no se corten
    columnas = st.columns(2) + st.columns(2)
    columnas[0].metric("Desperdicio", porcentaje_texto(tasa) if tasa is not None else "Sin datos")
    columnas[1].metric("Pérdida estimada",
                       perdida_en_dolares(datos) if datos[costo].notna().any() else "Sin datos")
    columnas[2].metric("Tipo de comida crítico",
                       categorias.iloc[0].categoria if not categorias.empty else "Sin datos")
    columnas[3].metric("Calidad de datos", porcentaje_texto(calidad),
                       help="Porcentaje de registros completos, con costo y cantidades "
                            "no negativos, y cuya venta más merma no supera lo preparado.")

    izq, der = st.columns(2)
    for columna, titulo, resumen, campo in [
        (izq, "Por tipo de comida", categorias, "categoria"),
        (der, "Por almacenamiento", metodos, "almacenamiento"),
    ]:
        with columna:
            st.subheader(titulo)
            if resumen.empty:
                st.caption("Sin porciones preparadas para calcular el porcentaje.")
            else:
                grafico_merma(resumen, campo, titulo, 180)

    st.subheader("Recomendaciones del día")
    recomendaciones_del_dia(datos)

    st.subheader("Conclusión")
    if categorias.empty:
        st.write("Se necesitan porciones preparadas por categoría para identificar la mayor tasa.")
    else:
        critica = categorias.iloc[0]
        st.write(f"{critica.categoria} registra la mayor tasa de merma del período "
                 f"({porcentaje_texto(critica.porcentaje)}).")


mostrar()
