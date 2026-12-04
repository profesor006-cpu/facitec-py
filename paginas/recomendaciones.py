"""Pantalla Recomendaciones del análisis de desperdicio.

Responde la última pregunta de la propuesta: qué conviene ajustar en la preparación,
en las compras y en el menú. Son reglas simples sobre los datos (promedios y porcentajes),
sin inteligencia artificial: la IA queda para el próximo módulo.

Se puede abrir sola para probarla:
    py -m streamlit run paginas/recomendaciones.py
"""
import math
import os
import sys

# Al abrirla sola, Python no encuentra la carpeta modulos si no se agrega la raiz del proyecto
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import altair as alt
import streamlit as st

from modulos.datos_analisis import datos_analisis

TERRACOTA = "#A65D3F"
NARANJA = "#FF6600"
TINTA = "#141010"


def gs(valor):
    return f"{valor:,.0f} Gs.".replace(",", ".")


def millones(valor):
    return f"{valor / 1_000_000:.1f} M Gs.".replace(".", ",", 1)


def pct(valor):
    return f"{valor:.1f} %".replace(".", ",")


def miles(valor):
    return f"{valor:,.0f}".replace(",", ".")


def porcentaje(parte, total):
    return 100 * parte / total if total else 0.0


def tabla_por_plato_y_dia(datos, margen):
    """Promedio por servicio de cada plato en cada día de la semana y cuánto preparar."""
    t = (datos.groupby(["plato", "dia_semana"])
         .agg(preparado=("preparado", "mean"), vendido=("vendido", "mean"),
              tirado=("desperdicio", "mean"), perdida_gs=("costo_gs", "sum"))
         .reset_index())
    t["desperdicio_pct"] = [porcentaje(a, b) for a, b in zip(t["tirado"], t["preparado"])]
    t["sugerido"] = [math.ceil(v * (1 + margen)) for v in t["vendido"]]
    # solo tiene sentido recomendar preparar menos si hoy se prepara de más
    t = t[t["sugerido"] < t["preparado"].round()].copy()
    t["ahorro_porciones"] = t["preparado"].round() - t["sugerido"]
    return t.sort_values("perdida_gs", ascending=False)


def seccion_preparacion(datos):
    st.subheader("1. Preparación: qué preparar menos y cuándo")
    st.caption("Se compara lo que se prepara por servicio con lo que se vende. La cantidad "
               "sugerida es lo vendido en promedio más un margen de seguridad.")
    margen = st.slider("Margen de seguridad sobre lo vendido", 0, 30, 10, step=5, format="%d %%",
                       help="Con 10 % se prepara un 10 % más de lo que se suele vender.") / 100
    t = tabla_por_plato_y_dia(datos, margen)
    if t.empty:
        st.success("Con este margen no hay platos que convenga preparar en menor cantidad.")
        return
    top = t.head(8)
    for fila in top.head(3).itertuples():
        st.markdown(f"- **{fila.plato}, los {fila.dia_semana.lower()}:** se preparan "
                    f"{fila.preparado:.0f} porciones por servicio y se venden {fila.vendido:.1f}. "
                    f"Preparar **{fila.sugerido}** evitaría tirar {fila.ahorro_porciones:.0f} "
                    f"{'porción' if fila.ahorro_porciones == 1 else 'porciones'} por servicio.")
    top = top.assign(perdida_gs=top["perdida_gs"].map(gs))
    vista = top.rename(columns={
        "plato": "Plato", "dia_semana": "Día", "preparado": "Se prepara (prom.)",
        "vendido": "Se vende (prom.)", "tirado": "Se tira (prom.)",
        "desperdicio_pct": "Desperdicio %", "sugerido": "Preparar",
        "perdida_gs": "Pérdida del año"})
    st.dataframe(
        vista[["Plato", "Día", "Se prepara (prom.)", "Se vende (prom.)", "Se tira (prom.)",
               "Desperdicio %", "Preparar", "Pérdida del año"]],
        hide_index=True, use_container_width=True,
        column_config={
            "Se prepara (prom.)": st.column_config.NumberColumn(format="%.1f"),
            "Se vende (prom.)": st.column_config.NumberColumn(format="%.1f"),
            "Se tira (prom.)": st.column_config.NumberColumn(format="%.1f"),
            "Desperdicio %": st.column_config.NumberColumn(format="%.1f %%"),
        })
    st.caption("Los números son promedios: algún día se venderá más y habrá que cocinar "
               "sobre la marcha. El margen existe para cubrir eso.")


def seccion_compras(datos):
    st.subheader("2. Compras: qué insumos comprar de menos y en qué época")
    st.caption("El desperdicio de cada tipo de comida en cada estación indica dónde "
               "se está comprando de más.")
    t = (datos.groupby(["categoria", "estacion"])
         .agg(preparado=("preparado", "sum"), tirado=("desperdicio", "sum"),
              perdida=("costo_gs", "sum")).reset_index())
    t["desperdicio_pct"] = [porcentaje(a, b) for a, b in zip(t["tirado"], t["preparado"])]
    mapa = alt.Chart(t).mark_rect().encode(
        x=alt.X("estacion:N", title=None, sort=["Verano", "Otoño", "Invierno", "Primavera"]),
        y=alt.Y("categoria:N", title=None),
        color=alt.Color("desperdicio_pct:Q", title="% desperdicio",
                        scale=alt.Scale(range=["#FBF5EE", NARANJA, TERRACOTA])),
        tooltip=["categoria", "estacion", alt.Tooltip("desperdicio_pct:Q", format=".1f"),
                 alt.Tooltip("perdida:Q", format=",.0f", title="Pérdida (Gs.)")])
    texto = mapa.mark_text(fontSize=13).encode(
        text=alt.Text("desperdicio_pct:Q", format=".1f"),
        color=alt.value(TINTA))
    st.altair_chart((mapa + texto).properties(height=200), use_container_width=True)

    peor = t.sort_values("desperdicio_pct", ascending=False).head(3)
    for fila in peor.itertuples():
        st.markdown(f"- **{fila.categoria}, en {fila.estacion.lower()}:** se tira "
                    f"{pct(fila.desperdicio_pct)} de lo preparado ({gs(fila.perdida)} en la época). "
                    f"Conviene comprar menos insumos para esta categoría en esos meses.")
    mejor = t.sort_values("desperdicio_pct").iloc[0]
    st.markdown(f"- **Lo que mejor se compra:** {mejor.categoria} en {mejor.estacion.lower()}, "
                f"con solo {pct(mejor.desperdicio_pct)} de desperdicio.")


def seccion_menu(datos):
    st.subheader("3. Menú: qué platos revisar y cuáles destacar")
    st.caption("Cada plato según cuánto se vende y cuánto desperdicio genera. Se parte "
               "el menú por la mediana de los dos valores.")
    t = (datos.groupby("plato")
         .agg(vendido=("vendido", "sum"), preparado=("preparado", "sum"),
              perdida=("costo_gs", "sum"), categoria=("categoria", "first")).reset_index())
    tirado = datos.groupby("plato")["desperdicio"].sum()
    t["desperdicio_pct"] = [porcentaje(tirado[p], pr) for p, pr in zip(t["plato"], t["preparado"])]
    med_v, med_d = t["vendido"].median(), t["desperdicio_pct"].median()

    def decision(f):
        if f.desperdicio_pct > med_d and f.vendido <= med_v:
            return "Revisar o reformular"
        if f.desperdicio_pct > med_d:
            return "Ajustar la preparación"
        if f.vendido > med_v:
            return "Mantener y destacar"
        return "Mantener"
    t["decision"] = [decision(f) for f in t.itertuples()]

    colores = alt.Scale(domain=["Revisar o reformular", "Ajustar la preparación",
                                "Mantener y destacar", "Mantener"],
                        range=[TERRACOTA, NARANJA, "#0F8B80", "#9A8F86"])
    puntos = alt.Chart(t).mark_circle(size=220).encode(
        x=alt.X("vendido:Q", title="Porciones vendidas en el año"),
        y=alt.Y("desperdicio_pct:Q", title="% desperdicio"),
        color=alt.Color("decision:N", scale=colores, title=None),
        tooltip=["plato", "categoria", "vendido", alt.Tooltip("desperdicio_pct:Q", format=".1f")])
    nombres = puntos.mark_text(align="left", dx=12, fontSize=12).encode(
        text="plato:N", color=alt.value(TINTA))
    st.altair_chart((puntos + nombres).properties(height=320), use_container_width=True)

    revisar = t[t["decision"] == "Revisar o reformular"]
    destacar = t[t["decision"] == "Mantener y destacar"]
    if not revisar.empty:
        st.markdown("- **Revisar o reformular:** " + ", ".join(
            f"{f.plato} ({pct(f.desperdicio_pct)})" for f in revisar.itertuples())
            + ". Se venden menos que la mediana del menú y se tira más que la mediana.")
    if not destacar.empty:
        st.markdown("- **Mantener y destacar:** " + ", ".join(
            f"{f.plato} ({pct(f.desperdicio_pct)})" for f in destacar.itertuples())
            + ". Se venden más que la mediana del menú y se tira menos que la mediana.")
    ajustar = t[t["decision"] == "Ajustar la preparación"]
    if not ajustar.empty:
        st.markdown("- **Ajustar la preparación:** " + ", ".join(
            f.plato for f in ajustar.itertuples())
            + ". Se venden bien pero se prepara de más (ver punto 1).")


def seccion_almacenamiento_y_eventos(datos):
    st.subheader("4. Almacenamiento y eventos")
    alm = datos.groupby("almacenamiento").agg(
        p=("preparado", "sum"), t=("desperdicio", "sum"), g=("costo_gs", "sum")).reset_index()
    alm["pct"] = [porcentaje(a, b) for a, b in zip(alm["t"], alm["p"])]
    alm = alm.sort_values("pct", ascending=False)
    peor, mejor = alm.iloc[0], alm.iloc[-1]
    st.markdown(f"- **Almacenamiento:** lo guardado como *{peor.almacenamiento.lower()}* pierde "
                f"{pct(peor.pct)}, contra {pct(mejor.pct)} de lo *{mejor.almacenamiento.lower()}*. "
                f"Pasar lo que se pueda a frío o congelado y rotar lo que queda a temperatura "
                f"ambiente reduce lo que se tira.")
    ev = datos.groupby("tipo_evento").agg(p=("preparado", "sum"), t=("desperdicio", "sum")).reset_index()
    ev["pct"] = [porcentaje(a, b) for a, b in zip(ev["t"], ev["p"])]
    base = ev.loc[ev["tipo_evento"] == "Día normal", "pct"]
    peor_ev = ev.sort_values("pct", ascending=False).iloc[0]
    if peor_ev.tipo_evento != "Día normal" and not base.empty:
        st.markdown(f"- **Eventos:** en *{peor_ev.tipo_evento.lower()}* se tira {pct(peor_ev.pct)}, "
                    f"contra {pct(base.iloc[0])} en un día normal. Hay que preparar menos "
                    f"para esas fechas y no asumir que la demanda sube.")
    dia = datos.groupby("dia_semana").agg(p=("preparado", "sum"), t=("desperdicio", "sum")).reset_index()
    dia["pct"] = [porcentaje(a, b) for a, b in zip(dia["t"], dia["p"])]
    peor_dia = dia.sort_values("pct", ascending=False).iloc[0]
    st.markdown(f"- **Día de la semana:** el peor es el {peor_dia.dia_semana.lower()} "
                f"({pct(peor_dia.pct)} de desperdicio).")


def seccion_ahorro(datos):
    st.subheader("5. Cuánto se ahorraría")
    total = datos["costo_gs"].sum()
    dias = datos["fecha"].nunique() or 1
    reduccion = st.slider("Si se reduce el desperdicio en", 5, 50, 20, step=5, format="%d %%")
    ahorro = total * reduccion / 100
    c1, c2, c3 = st.columns(3)
    c1.metric("Pérdida del período", millones(total))
    c2.metric("Ahorro estimado", millones(ahorro))
    c3.metric("Ahorro por mes", millones(ahorro / dias * 30))
    st.caption("El costo es una estimación: se toma el 35 % del precio de venta de cada porción "
               "como costo de los insumos.")


def conclusiones(datos):
    total_prep = datos["preparado"].sum()
    total_tirado = datos["desperdicio"].sum()
    st.subheader("Conclusiones")
    st.markdown(
        f"Se prepararon {miles(total_prep)} porciones y se tiraron {miles(total_tirado)} "
        f"({pct(porcentaje(total_tirado, total_prep))}), una pérdida estimada de "
        f"{miles(datos['costo_gs'].sum())} guaraníes. Las medidas con más efecto son preparar menos "
        f"en los días y platos críticos, ajustar la compra según la estación, revisar los platos "
        f"que se venden poco y desperdician mucho, y guardar mejor lo que hoy queda a "
        f"temperatura ambiente. Estas recomendaciones salen de reglas simples sobre los datos; "
        f"la predicción con inteligencia artificial queda para el próximo módulo.")


st.title("Recomendaciones")
st.caption("¿Qué conviene ajustar en la preparación, las compras y el menú?")

origen = st.radio("Datos", ["Todos", "Solo registrados en el sistema", "Solo simulados"],
                  horizontal=True)
datos = datos_analisis(origen={"Todos": None, "Solo registrados en el sistema": "real",
                               "Solo simulados": "simulado"}[origen])
if datos.empty:
    st.warning("No hay datos para este filtro todavía.")
    st.stop()
if (datos["origen"] == "simulado").any():
    st.info("Estos datos son simulados: sirven para probar el análisis, no son de un "
            "restaurante real.")

conclusiones(datos)
seccion_preparacion(datos)
seccion_compras(datos)
seccion_menu(datos)
seccion_almacenamiento_y_eventos(datos)
seccion_ahorro(datos)
