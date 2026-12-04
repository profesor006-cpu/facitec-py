"""Pantalla Eventos y estaciones del análisis de desperdicio.

Responde una pregunta de la propuesta: cómo cambia el desperdicio según la época del año
y lo que pasa ese día (feriado, partido, cumpleaños). Arturo la conecta al menú de
Análisis; mientras tanto se puede abrir sola con:
    py -m streamlit run paginas/eventos_estaciones.py
"""
import os
import sys

# Al abrirla sola, Python no encuentra la carpeta modulos si no se agrega la raiz del proyecto
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import altair as alt
import streamlit as st

from modulos.datos_analisis import ESTACIONES, EVENTOS, FRANJAS, datos_analisis
from modulos.moneda import usd

AZUL = "#A65D3F"
DESTACADO = "#FF6600"
CON_ARTICULO = {"Almuerzo": "el almuerzo", "Merienda": "la merienda", "Cena": "la cena"}
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
ORIGENES = {"Simulados": "simulado", "Registrados en el sistema": "real"}


def con_coma(valor):
    return f"{valor:.1f}".replace(".", ",")


def pct(valor):
    return f"{valor:.1f} %".replace(".", ",")


def porcentaje(tabla):
    preparado = tabla["preparado"].sum()
    return 100 * tabla["desperdicio"].sum() / preparado if preparado else 0


def resumen(tabla, columna, orden):
    """Porcentaje de desperdicio y perdida por dia para cada valor de una columna."""
    grupos = tabla.groupby(columna).agg(preparado=("preparado", "sum"), desperdicio=("desperdicio", "sum"),
                                        costo_usd=("costo_usd", "sum"), dias=("fecha", "nunique"))
    grupos = grupos.reindex([o for o in orden if o in grupos.index])
    grupos["porcentaje"] = 100 * grupos["desperdicio"] / grupos["preparado"]
    grupos["costo_por_dia"] = grupos["costo_usd"] / grupos["dias"]
    return grupos.reset_index()


def grafico_barras(tabla, columna, titulo_eje):
    """Barras del porcentaje de desperdicio, con la mas alta en otro color."""
    tabla = tabla.assign(mayor=tabla["porcentaje"] == tabla["porcentaje"].max(),
                         texto=tabla["porcentaje"].map(con_coma))
    base = alt.Chart(tabla).encode(
        x=alt.X(f"{columna}:N", sort=list(tabla[columna]), title=titulo_eje, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("porcentaje:Q", title="Desperdicio (% de lo preparado)"),
        tooltip=[alt.Tooltip(f"{columna}:N", title=titulo_eje),
                 alt.Tooltip("porcentaje:Q", title="Desperdicio (%)", format=".1f"),
                 alt.Tooltip("costo_por_dia:Q", title="Pérdida por día (US$)", format=",.2f"),
                 alt.Tooltip("dias:Q", title="Días")])
    barras = base.mark_bar(cornerRadiusEnd=4).encode(
        color=alt.condition("datum.mayor", alt.value(DESTACADO), alt.value(AZUL)))
    etiquetas = base.mark_text(dy=-8, fontSize=13).encode(text="texto:N")
    return (barras + etiquetas).properties(height=300)


def mostrar():
    st.title("Eventos y estaciones")
    st.caption("¿Cómo cambia el desperdicio según la época del año y lo que pasa ese día?")

    # Los simulados y los registrados no se mezclan: unos pocos registros de prueba
    # cambiarian los porcentajes de todo el año
    eleccion = st.radio("Datos", list(ORIGENES), horizontal=True)
    todos = datos_analisis(origen=ORIGENES[eleccion])
    if todos.empty:
        st.info("Todavía no hay desperdicio registrado en el sistema. Se anota en Registrar desperdicio.")
        return

    # La barra solo ofrece los meses que tienen datos, asi no se puede elegir un periodo vacio
    meses = sorted(todos["fecha"].dt.to_period("M").unique())
    nombres = [f"{MESES[m.month - 1]} {m.year % 100:02d}" for m in meses]
    c1, c2 = st.columns([3, 2])
    if len(meses) > 1:
        primero, ultimo = c1.select_slider("Período", options=nombres, value=(nombres[0], nombres[-1]))
    else:
        primero = ultimo = nombres[0]
        c1.caption(f"Período: {nombres[0]}")
    franjas = c2.multiselect("Franja", FRANJAS, default=FRANJAS)
    mes = todos["fecha"].dt.to_period("M")
    datos = todos[(mes >= meses[nombres.index(primero)]) & (mes <= meses[nombres.index(ultimo)])
                  & todos["franja"].isin(franjas)]
    if datos.empty:
        st.warning("No hay registros con esos filtros.")
        return
    if eleccion == "Simulados":
        st.info("Estos datos son simulados: sirven para probar el análisis, no son de un restaurante real.")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Desperdicio", pct(porcentaje(datos)))
    m2.metric("Porciones tiradas", f"{datos['desperdicio'].sum():,}".replace(",", "."))
    # En el indicador va sin centavos para que entre; el monto exacto queda en la ayuda
    m3.metric("Pérdida estimada", usd(datos["costo_usd"].sum(), 0), help=usd(datos["costo_usd"].sum()))
    m4.metric("Días analizados", datos["fecha"].nunique())

    estaciones = resumen(datos, "estacion", ESTACIONES)
    eventos = resumen(datos, "tipo_evento", EVENTOS)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Por estación")
        st.altair_chart(grafico_barras(estaciones, "estacion", "Estación"), use_container_width=True)
    with c2:
        st.subheader("Por tipo de evento")
        st.altair_chart(grafico_barras(eventos, "tipo_evento", "Evento"), use_container_width=True)

    st.subheader("Mes a mes")
    mensual = datos.assign(mes=datos["fecha"].dt.to_period("M").dt.to_timestamp())
    mensual = mensual.groupby("mes").agg(preparado=("preparado", "sum"), desperdicio=("desperdicio", "sum"),
                                         estacion=("estacion", "first")).reset_index()
    mensual["porcentaje"] = 100 * mensual["desperdicio"] / mensual["preparado"]
    mensual["etiqueta"] = [f"{MESES[m.month - 1]} {m.year % 100:02d}" for m in mensual["mes"]]
    linea = alt.Chart(mensual).mark_line(point=True, color=AZUL).encode(
        x=alt.X("etiqueta:N", sort=list(mensual["etiqueta"]), title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("porcentaje:Q", title="Desperdicio (%)"),
        tooltip=[alt.Tooltip("etiqueta:N", title="Mes"), alt.Tooltip("estacion:N", title="Estación"),
                 alt.Tooltip("porcentaje:Q", title="Desperdicio (%)", format=".1f")])
    st.altair_chart(linea.properties(height=260), use_container_width=True)

    st.subheader("Estación y evento juntos")
    cruce = datos.groupby(["estacion", "tipo_evento"]).agg(preparado=("preparado", "sum"),
                                                          desperdicio=("desperdicio", "sum")).reset_index()
    cruce["porcentaje"] = 100 * cruce["desperdicio"] / cruce["preparado"]
    cruce["texto"] = cruce["porcentaje"].map(con_coma)
    calor = alt.Chart(cruce).encode(
        x=alt.X("tipo_evento:N", sort=EVENTOS, title="Evento", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("estacion:N", sort=ESTACIONES, title="Estación"))
    celdas = calor.mark_rect().encode(
        color=alt.Color("porcentaje:Q", title="Desperdicio (%)", scale=alt.Scale(scheme="oranges")),
        tooltip=[alt.Tooltip("estacion:N", title="Estación"), alt.Tooltip("tipo_evento:N", title="Evento"),
                 alt.Tooltip("porcentaje:Q", title="Desperdicio (%)", format=".1f")])
    numeros = calor.mark_text(fontSize=14).encode(text="texto:N")
    st.altair_chart((celdas + numeros).properties(height=230), use_container_width=True)

    st.subheader("Conclusiones")
    for linea_texto in conclusiones(datos, estaciones, eventos):
        st.markdown(f"- {linea_texto}")


def conclusiones(datos, estaciones, eventos):
    """Arma las conclusiones con los numeros del periodo elegido."""
    textos = []
    if len(estaciones) > 1:
        peor = estaciones.loc[estaciones["porcentaje"].idxmax()]
        mejor = estaciones.loc[estaciones["porcentaje"].idxmin()]
        textos.append(f"**{peor['estacion']}** es la estación con más desperdicio ({pct(peor['porcentaje'])} de lo "
                      f"preparado) y **{mejor['estacion']}** la de menos ({pct(mejor['porcentaje'])}).")
        if peor["estacion"] == "Verano":
            ambiente = datos[(datos["estacion"] == "Verano") & (datos["almacenamiento"] == "Ambiente")]
            if not ambiente.empty:
                textos.append(f"En verano, lo que se guarda a temperatura ambiente pierde el "
                              f"{pct(porcentaje(ambiente))}: conviene refrigerarlo o preparar menos.")

    normal = datos[datos["tipo_evento"] == "Día normal"]
    agotado_normal = (normal["vendido"] == normal["preparado"]).groupby(normal["franja"]).mean()
    for evento in ("Feriado", "Partido", "Cumpleaños"):
        del_evento = datos[datos["tipo_evento"] == evento]
        if del_evento.empty or normal.empty:
            continue
        # Se compara lo que vende cada plato en cada franja contra un dia normal
        venta = (del_evento.groupby(["franja", "plato"])["vendido"].mean()
                 / normal.groupby(["franja", "plato"])["vendido"].mean()).groupby("franja").mean().dropna()
        agotado = (del_evento["vendido"] == del_evento["preparado"]).groupby(del_evento["franja"]).mean()
        fila = eventos[eventos["tipo_evento"] == evento].iloc[0]
        partes = []
        if not venta.empty and venta.min() < 0.95:
            franja = venta.idxmin()
            partes.append(f"se vende {100 * (1 - venta[franja]):.0f} % menos en {CON_ARTICULO[franja]}, "
                          "así que conviene preparar menos")
        # Cuando viene mas gente no se puede vender mas de lo preparado: se nota en que la comida se termina
        mas_agotado = (agotado - agotado_normal.reindex(agotado.index)).dropna()
        if not mas_agotado.empty and mas_agotado.max() > 0.15:
            franja = mas_agotado.idxmax()
            partes.append(f"en {CON_ARTICULO[franja]} la comida se termina el {100 * agotado[franja]:.0f} % de las "
                          f"veces (un día normal, el {100 * agotado_normal[franja]:.0f} %), así que conviene "
                          "preparar más")
        if partes:
            coma = "" if partes[0].startswith("se ") else ","
            textos.append(f"Los días de **{evento.lower()}**{coma} {'; '.join(partes)}. Desperdicio de esos días: "
                          f"{pct(fila['porcentaje'])}.")
    return textos

mostrar()
