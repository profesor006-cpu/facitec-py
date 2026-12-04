"""Pantalla de Streamlit del modulo Desperdicio.

Tiene tres pestanas: Registrar (lo que se prepara y lo que se tira), Analisis
(indicadores y graficos) y Que preparar (una sugerencia simple, sin IA).
La logica esta en desperdicio.py; aca solo se arma lo que se ve.
"""
from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from modulos.desperdicio import (COSTO_INSUMO, DIAS, FRANJAS, MOTIVOS, PREFIJO_BEBIDAS,
                                 franja_actual, hay_datos_simulados, por_dia_y_franja,
                                 por_motivo, por_plato, registrar_merma, registrar_preparado,
                                 registros_de_hoy, resumen, simular_ahorro,
                                 sugerencia_preparacion, tabla_desperdicio)

COLOR = "#A65D3F"
COLOR_ALERTA = "#FF6600"


def _gs(valor):
    """Formatea guaranies con punto de miles: 1234567 -> Gs. 1.234.567"""
    return "Gs. " + f"{int(valor):,}".replace(",", ".")


def _platos(carta):
    """Solo los platos de comida; las bebidas no generan merma."""
    return {c: p.nombre for c, p in carta.productos.items() if not c.startswith(PREFIJO_BEBIDAS)}


def _pestana_registrar(carta):
    platos = _platos(carta)
    franjas = list(FRANJAS)
    por_defecto = franjas.index(franja_actual()) if franja_actual() in franjas else 0
    izquierda, derecha = st.columns(2)

    with izquierda:
        st.subheader("Lo que preparé")
        st.caption("La cocina anota cuántas porciones preparó. El sistema ya sabe cuántas se "
                   "vendieron y calcula lo que sobró.")
        with st.form("form_preparado", clear_on_submit=True):
            codigo = st.selectbox("Plato", list(platos), format_func=platos.get, key="prep_plato")
            franja = st.selectbox("Franja", franjas, index=por_defecto, key="prep_franja")
            porciones = st.number_input("Porciones preparadas (ej. 12)", min_value=1, step=1,
                                        value=10, key="prep_porciones")
            if st.form_submit_button("Guardar preparado"):
                registrar_preparado(codigo, int(porciones), franja=franja)
                st.success(f"Guardado: {int(porciones)} porciones de {platos[codigo]}.")

    with derecha:
        st.subheader("Lo que se tiró")
        st.caption("Anotá cada merma con su motivo, así se sabe por qué se desperdicia.")
        with st.form("form_merma", clear_on_submit=True):
            codigo = st.selectbox("Plato", list(platos), format_func=platos.get, key="merma_plato")
            porciones = st.number_input("Porciones descartadas (ej. 3)", min_value=1, step=1,
                                        value=1, key="merma_porciones")
            motivo = st.selectbox("Motivo", MOTIVOS, key="merma_motivo")
            quien = st.text_input("Quién lo registra (ej. Lucas)", key="merma_quien")
            nota = st.text_input("Nota, opcional (ej. se cortó la heladera)", key="merma_nota")
            if st.form_submit_button("Guardar merma"):
                registrar_merma(codigo, int(porciones), motivo, quien, nota)
                st.success(f"Guardado: {int(porciones)} porciones de {platos[codigo]} ({motivo.lower()}).")

    preparado, mermas = registros_de_hoy()
    st.subheader("Registrado hoy")
    if preparado.empty and mermas.empty:
        st.info("Todavía no se anotó nada hoy.")
    for titulo, tabla in (("Preparado", preparado), ("Mermas", mermas)):
        if not tabla.empty:
            tabla = tabla.copy()
            tabla["codigo"] = tabla["codigo"].map(lambda c: platos.get(c, c))
            st.caption(titulo)
            st.dataframe(tabla.rename(columns={"codigo": "plato"}), hide_index=True,
                         use_container_width=True)


def _rango(periodo):
    hasta = datetime.now()
    dias = {"Últimos 7 días": 7, "Últimos 30 días": 30, "Últimos 60 días": 60}[periodo]
    return hasta - timedelta(days=dias), hasta, dias


def _pestana_analisis(carta):
    periodo = st.radio("Período", ["Últimos 7 días", "Últimos 30 días", "Últimos 60 días"],
                       horizontal=True, index=1, key="desp_periodo")
    desde, hasta, dias = _rango(periodo)
    tabla = tabla_desperdicio(desde, hasta, carta)
    datos = resumen(tabla)

    if hay_datos_simulados():
        st.info("Estos datos incluyen registros **simulados** para practicar el análisis. "
                "Se borran con `py scripts/generar_datos.py --borrar`.")
    if datos["preparado"] == 0:
        st.warning("Todavía no hay datos para este período. Anotá lo preparado y las mermas en "
                   "la pestaña Registrar, o generá datos de ejemplo con "
                   "`py scripts/generar_datos.py`.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Desperdicio", f"{datos['porcentaje']:.1f} %".replace(".", ","),
              help="Porciones desperdiciadas sobre porciones preparadas.")
    c2.metric("Pérdida estimada", _gs(datos["costo_gs"]),
              help=f"Se calcula con un costo de insumo del {int(COSTO_INSUMO * 100)} % del precio de venta (supuesto).")
    c3.metric("Plato crítico", datos["plato_critico"] or "-")
    c4.metric("Día crítico", datos["dia_critico"] or "-")
    st.caption(f"{datos['desperdicio']} porciones desperdiciadas de {datos['preparado']} preparadas. "
               f"{datos['no_registrado']} de ellas no se anotaron a mano.")

    st.subheader("Qué tiramos más")
    pareto = por_plato(tabla)
    barras = alt.Chart(pareto).mark_bar(color=COLOR_ALERTA).encode(
        x=alt.X("costo_gs:Q", title="Pérdida estimada (Gs.)"),
        y=alt.Y("plato:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, labelFontSize=14)),
        tooltip=["plato", alt.Tooltip("desperdicio:Q", title="Porciones"),
                 alt.Tooltip("costo_gs:Q", title="Pérdida (Gs.)", format=","),
                 alt.Tooltip("acumulado_pct:Q", title="% acumulado")])
    st.altair_chart(barras.properties(height=36 * len(pareto) + 40), use_container_width=True)
    if len(pareto) >= 2:
        n = int((pareto["acumulado_pct"] < 80).sum()) + 1
        st.caption(f"Los {n} primeros platos concentran cerca del "
                   f"{pareto['acumulado_pct'].iloc[min(n, len(pareto)) - 1]:.0f} % de la pérdida.")

    st.subheader("Cuándo se desperdicia")
    calor = por_dia_y_franja(tabla)
    mapa = alt.Chart(calor).mark_rect().encode(
        x=alt.X("franja:N", title=None, sort=list(FRANJAS)),
        y=alt.Y("dia_semana:N", title=None, sort=DIAS),
        color=alt.Color("porcentaje:Q", title="% desperdicio",
                        scale=alt.Scale(scheme="oranges")),
        tooltip=["dia_semana", "franja", alt.Tooltip("porcentaje:Q", title="% desperdicio")])
    texto = mapa.mark_text(fontSize=13).encode(text=alt.Text("porcentaje:Q", format=".0f"),
                                              color=alt.value("black"))
    st.altair_chart((mapa + texto).properties(height=260), use_container_width=True)

    st.subheader("Por qué se tira")
    motivos = por_motivo(desde, hasta, carta)
    if motivos.empty:
        st.caption("Todavía no hay mermas anotadas con motivo en este período.")
    else:
        grafico = alt.Chart(motivos).mark_bar(color=COLOR).encode(
            x=alt.X("costo_gs:Q", title="Pérdida estimada (Gs.)"),
            y=alt.Y("motivo:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260, labelFontSize=14)),
            tooltip=["motivo", "porciones", alt.Tooltip("costo_gs:Q", format=",")])
        st.altair_chart(grafico.properties(height=36 * len(motivos) + 40), use_container_width=True)

    st.subheader("Simulador de ahorro")
    reduccion = st.slider("Si el desperdicio bajara un…", 5, 50, 20, step=5, format="%d %%",
                          key="desp_reduccion")
    ahorro = simular_ahorro(datos["costo_gs"], reduccion, dias)
    s1, s2 = st.columns(2)
    s1.metric("Ahorro por mes", _gs(ahorro["mes_gs"]))
    s2.metric("Ahorro por año", _gs(ahorro["anio_gs"]))

    with st.expander("Ver la tabla completa"):
        vista = tabla.copy()
        vista["fecha"] = vista["fecha"].dt.strftime("%Y-%m-%d")
        st.dataframe(vista.drop(columns="codigo"), hide_index=True, use_container_width=True)


def _pestana_preparar(carta):
    st.caption("Regla simple, sin inteligencia artificial: promedio de lo vendido ese mismo día "
               "de la semana más un margen de seguridad. La predicción con IA llega en el próximo módulo.")
    desde, hasta, _ = _rango("Últimos 60 días")
    tabla = tabla_desperdicio(desde, hasta, carta)
    manana = (datetime.now() + timedelta(days=1)).weekday()
    dia = st.selectbox("Día de la semana", DIAS, index=manana, key="desp_dia")
    margen = st.slider("Margen de seguridad", 0, 20, 5, step=5, format="%d %%", key="desp_margen",
                       help="Un margen más alto evita quedarse sin platos, pero deja más sobrante.")
    sugerencia = sugerencia_preparacion(tabla, dia, margen / 100)
    if sugerencia.empty:
        st.info("Hace falta historial de ese día para sugerir cuánto preparar.")
        return
    st.dataframe(sugerencia.rename(columns={
        "plato": "Plato", "franja": "Franja", "preparado_habitual": "Se prepara hoy",
        "vendido_promedio": "Se vende en promedio", "sugerido": "Sugerido",
        "ahorro_porciones": "Porciones que se evitan"}),
        hide_index=True, use_container_width=True)
    st.metric("Porciones que se evitarían por día", int(sugerencia["ahorro_porciones"].sum()))


def mostrar_desperdicio(carta):
    """Punto de entrada: app.py llama a esta funcion desde el modulo Desperdicio."""
    registrar, analisis, preparar = st.tabs(["Registrar", "Análisis", "Qué preparar"])
    with registrar:
        _pestana_registrar(carta)
    with analisis:
        _pestana_analisis(carta)
    with preparar:
        _pestana_preparar(carta)
