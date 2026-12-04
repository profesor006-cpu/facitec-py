"""Pantallas de la parte Operación de KaruTech (mesas, mozo, cocina, caja, etc.).

Son las mismas pantallas de siempre, ahora llamadas desde el menú de app.py:
    mostrar("Mozo")
Usa las mismas clases y la misma base de datos que la version de consola.
"""
import base64
import re
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import altair as alt
import pandas as pd
import streamlit as st

from main import siguiente_paso
from modulos.base_datos import (asignar_mesa_cliente, cargar_mesas, cliente_de_mesa, clientes_de_hoy,
                                clientes_sin_mesa_hoy, guardar_mesas, listar_mozos,
                                platos_vendidos_desde, registrar_cliente, registrar_mozo,
                                ventas_desde)
from modulos.caja import IVA, calcular_cuenta, cerrar_cuenta
from modulos.menu import Carta
from modulos.mesa import MAX_CAPACIDAD, MAX_NUMERO_MESA, Mesa
from modulos.mozo import (ANULADA, COBRADA, EN_PREPARACION, ENTREGADA, LISTA, PENDIENTE,
                          Mozo)
from modulos.pagina_desperdicio import mostrar_desperdicio
from modulos.pass_ import LIMITE_DEMORA, Pass

# Acepta lo mismo que pedir_texto en la consola, letras, espacios y - ' .
NOMBRE_VALIDO = re.compile(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü' .-]+$")
ICONOS = {PENDIENTE: "🟡", EN_PREPARACION: "🟠", LISTA: "🟢", ENTREGADA: "🔵", COBRADA: "⚪",
          ANULADA: "❌"}

AZUL_GRAFICO = "#A65D3F"  # color de marca KaruTech (terracota); nombre historico
COLORES_LOCALES = {
    "KaruTech": AZUL_GRAFICO,
    "Aroma Lanches": "#FF6600",
    "El Artesano": "#141010",
    "Drei Schritte": "#0F8B80",
}
LOGO_KARUTECH = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "Logo_KaruTech_ladrillos_terracota_y_llama_naranja.png"
)
ICONOS_MODULOS = {
    "Inicio": "inicio.png",
    "Clientes": "clientes.png",
    "Mesas": "mesas.png",
    "Menú": "menu.png",
    "Mozo": "mozo.png",
    "Cocina": "cocina.png",
    "Caja": "caja.png",
    "Reportes": "reportes.png",
    "Panel principal": "panel_principal.png",
    "Calidad de datos": "calidad_datos.png",
    "Tipos de comida": "tipos_comida.png",
    "Almacenamiento": "almacenamiento.png",
    "Eventos y estaciones": "eventos_estaciones.png",
    "Clasificación": "clasificacion.png",
    "Comparar locales": "comparar_locales.png",
    "Recomendaciones": "recomendaciones.png",
    "Desperdicio": "desperdicio.png",
    "Mesas y clientes": "mesas_clientes.png",
    "Caja y menú": "caja_menu.png",
    "Datasets": "datasets.png",
}


def ruta_icono_modulo(modulo):
    return Path(__file__).resolve().parent.parent / "assets" / "sidebar" / ICONOS_MODULOS[modulo]


def formatear_modulo(modulo):
    contenido = base64.b64encode(ruta_icono_modulo(modulo).read_bytes()).decode("ascii")
    return f"![{modulo}](data:image/png;base64,{contenido}) {modulo}"


def mostrar_titulo_modulo(texto, modulo):
    contenido = base64.b64encode(ruta_icono_modulo(modulo).read_bytes()).decode("ascii")
    st.markdown(
        f'<h1>{texto} <img src="data:image/png;base64,{contenido}" '
        f'alt="Icono de {modulo}" style="width:40px;height:40px;object-fit:contain;'
        'vertical-align:middle;display:inline-block"></h1>',
        unsafe_allow_html=True,
    )


def escala_locales(locales):
    colores = COLORES_LOCALES | {
        local: ["#DB2777", "#64748B", "#65A30D"][i % 3]
        for i, local in enumerate(sorted(set(locales) - COLORES_LOCALES.keys()))
    }
    return alt.Scale(domain=list(colores), range=list(colores.values()))


def grafico_por_local(tabla, medida):
    grafico = alt.Chart(tabla).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("Restaurante:N", title="Local", axis=alt.Axis(labelAngle=0)),
        y=alt.Y(field=medida, type="quantitative", title=medida),
        color=alt.Color("Restaurante:N", scale=escala_locales(tabla["Restaurante"]), legend=None),
        tooltip=[alt.Tooltip("Restaurante:N", title="Local"),
                 alt.Tooltip(field=medida, type="quantitative", format=",.2~f")],
    )
    st.altair_chart(grafico, use_container_width=True)







def mostrar_panel_desperdicio(tabla):
    campos = {"restaurante", "dia", "alimentos_preparados_kg", "alimentos_descartados_kg"}
    if not campos.issubset(tabla.columns):
        return False

    st.subheader("Desperdicio de comida")
    if "origen" in tabla and tabla["origen"].astype(str).str.contains("simulad", case=False).any():
        st.caption("El archivo incluye datos simulados.")
    datos = tabla.dropna(subset=["restaurante", "dia"]).copy()
    pesos = ["alimentos_preparados_kg", "alimentos_descartados_kg"]
    for campo in pesos:
        datos[campo] = pd.to_numeric(datos[campo], errors="coerce")
    datos = datos.dropna(subset=pesos)
    if datos.empty:
        st.info("No se encontraron registros con pesos válidos.")
        return True

    semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    filtros = st.columns(4)
    local = filtros[0].selectbox("Local", ["Todos", *datos["restaurante"].unique()],
                                key="desperdicio_local")
    if local != "Todos":
        datos = datos.loc[datos["restaurante"].eq(local)]
    dias = sorted(datos["dia"].unique(), key=lambda dia: semana.index(dia) if dia in semana else 7)
    dia = filtros[1].selectbox("Día de la semana", ["Todos", *dias], key="desperdicio_dia")
    if dia != "Todos":
        datos = datos.loc[datos["dia"].eq(dia)]
    productos = datos["producto"].dropna().unique() if "producto" in datos else []
    producto = filtros[2].selectbox("Producto", ["Todos", *sorted(productos)],
                                    disabled=not len(productos), key="desperdicio_producto")
    if producto != "Todos":
        datos = datos.loc[datos["producto"].eq(producto)]
    unidad = filtros[3].selectbox("Unidad de peso", ["kg", "g"], key="desperdicio_unidad")
    if "producto" not in datos:
        st.caption("Este CSV contiene totales diarios. Para filtrar por producto, abrí el CSV detallado.")
    if datos.empty:
        st.info("No hay registros para estos filtros.")
        return True

    factor = 1000 if unidad == "g" else 1
    preparado = f"Comida preparada ({unidad})"
    descartado = f"Comida descartada ({unidad})"
    porcentaje = "Desperdicio (%)"
    datos = datos.copy()
    datos[preparado] = (datos[pesos[0]] * factor).round(3)
    datos[descartado] = (datos[pesos[1]] * factor).round(3)
    datos[porcentaje] = (100 * datos[descartado] / datos[preparado].where(datos[preparado] > 0)).round(2)
    total_preparado = datos[preparado].sum()
    total_descartado = datos[descartado].sum()
    tasa = 100 * total_descartado / total_preparado if total_preparado else None
    m1, m2, m3 = st.columns(3)
    m1.metric(preparado, f"{total_preparado:.2f}")
    m2.metric(descartado, f"{total_descartado:.2f}")
    m3.metric(porcentaje, f"{tasa:.2f} %" if tasa is not None else "Sin datos")
    rotulos = {"restaurante": "Local", "dia": "Día", "producto": "Producto",
               "clientes": "Clientes", "concurrencia": "Concurrencia",
               "desperdicio_g_por_cliente": "Desperdicio por cliente (g)"}
    columnas = [c for c in rotulos if c in datos]
    st.dataframe(datos[columnas + [preparado, descartado, porcentaje]].rename(columns=rotulos),
                 hide_index=True)

    diario = datos.groupby(["dia", "restaurante"], as_index=False)[[preparado, descartado]].sum()
    diario[porcentaje] = (100 * diario[descartado] / diario[preparado].where(diario[preparado] > 0)).round(2)
    indicador = st.radio("Indicador del gráfico", [descartado, porcentaje], horizontal=True,
                         key="desperdicio_indicador")
    grafico = alt.Chart(diario).mark_bar().encode(
        x=alt.X("dia:N", title="Día de la semana", sort=semana),
        xOffset="restaurante:N",
        y=alt.Y(f"{indicador}:Q", title=indicador),
        color=alt.Color("restaurante:N", title="Local",
                        scale=escala_locales(diario["restaurante"])),
        tooltip=[alt.Tooltip("restaurante:N", title="Local"), alt.Tooltip("dia:N", title="Día"),
                 alt.Tooltip(f"{indicador}:Q", title=indicador, format=".2f")],
    )
    st.altair_chart(grafico, use_container_width=True)
    return True


def mostrar_graficos_datasets(tabla):
    columnas = set(tabla.columns)
    if tabla.empty:
        return False
    if {"restaurante", "puesto", "salario_real_gs", "salario_simulado_gs"} <= columnas:
        mostrar_comparativo_salarios(tabla)
    elif {"restaurante", "categoria", "precio_promedio_gs", "registros"} <= columnas:
        categoria = st.selectbox("Categoría", tabla["categoria"].dropna().unique())
        datos = tabla.loc[tabla["categoria"].eq(categoria)].copy()
        st.caption("Precios de carta. KaruTech corresponde al menú inicial del repositorio.")
        mostrar_barras_comparativas(datos, "precio_promedio_gs", "Precio promedio (Gs.)")
    elif {"restaurante", "orden_dia", "dia", "horas_atencion_publicadas"} <= columnas:
        dia = st.selectbox("Día", tabla.sort_values("orden_dia")["dia"].dropna().unique())
        datos = tabla.loc[tabla["dia"].eq(dia)].copy()
        st.caption("Los turnos que terminan de madrugada se cuentan en el día de apertura.")
        if "estado" in datos:
            pendientes = datos.loc[datos["estado"].str.contains("por confirmar", na=False), "restaurante"]
            if not pendientes.empty:
                st.caption("Horario publicado pendiente de confirmación: " + ", ".join(pendientes))
        mostrar_barras_comparativas(datos, "horas_atencion_publicadas", "Horas de atención")
    elif {"restaurante", "producto", "categoria", "presentacion", "precio_gs"} <= columnas:
        mostrar_grafico_menu(tabla)
    else:
        return False
    return True


def mostrar_barras_comparativas(datos, campo, etiqueta):
    grafico = datos[["restaurante", campo]].copy()
    grafico[campo] = pd.to_numeric(grafico[campo], errors="coerce")
    faltantes = grafico.loc[grafico[campo].isna(), "restaurante"]
    if not faltantes.empty:
        st.caption("Sin datos: " + ", ".join(faltantes))
    grafico = grafico.dropna(subset=[campo])
    if grafico.empty:
        st.info("No hay valores para graficar en esta selección.")
    else:
        grafico_por_local(grafico.rename(columns={"restaurante": "Restaurante", campo: etiqueta}),
                          etiqueta)


def mostrar_grafico_menu(tabla):
    productos = [
        {"restaurante": "KaruTech", "producto": p.nombre, "categoria": "Menú de KaruTech",
         "presentacion": "", "precio_gs": p.precio}
        for p in Carta().productos.values() if p.disponible
    ]
    tabla = pd.concat([tabla.loc[tabla["restaurante"].ne("KaruTech")], pd.DataFrame(productos)],
                      ignore_index=True)
    local = st.selectbox("Restaurante", tabla["restaurante"].dropna().unique())
    datos = tabla.loc[tabla["restaurante"].eq(local)]
    categoria = st.selectbox("Categoría", datos["categoria"].dropna().unique())
    datos = datos.loc[datos["categoria"].eq(categoria)].copy()
    presentacion = datos["presentacion"].fillna("").astype(str)
    datos["Producto"] = datos["producto"] + presentacion.map(lambda valor: f" ({valor})" if valor else "")
    datos["Precio (Gs.)"] = pd.to_numeric(datos["precio_gs"], errors="coerce")
    datos = datos.dropna(subset=["Precio (Gs.)"]).sort_values("Precio (Gs.)")
    if datos.empty:
        st.info("No hay precios para esta selección.")
    else:
        st.dataframe(datos[["Producto", "Precio (Gs.)"]].assign(
            **{"Precio (Gs.)": datos["Precio (Gs.)"].map(gs)}), hide_index=True)
        st.bar_chart(datos, x="Producto", y="Precio (Gs.)",
                     color=COLORES_LOCALES.get(local, AZUL_GRAFICO))


def mostrar_comparativo_salarios(tabla):
    st.subheader("Salarios por puesto")
    puesto = st.selectbox("Puesto", tabla["puesto"].dropna().unique(), key="salarios_puesto")
    datos = tabla.loc[tabla["puesto"].eq(puesto)].copy()
    opciones = {
        "salario_real_gs": "Confirmados",
        "salario_simulado_gs": "Simulados",
    }
    for campo in opciones:
        datos[campo] = pd.to_numeric(datos[campo], errors="coerce")
    disponibles = [campo for campo in opciones if datos[campo].notna().any()]
    if not disponibles:
        st.info("No hay montos para este puesto.")
        return

    campo = st.selectbox("Tipo de dato", disponibles, format_func=opciones.get,
                         key="salarios_tipo")
    if campo == "salario_simulado_gs":
        st.caption("Montos simulados para practicar la comparación.")
    st.caption("Sueldo base mensual bruto en Gs. · Jornada completa · Sin propinas ni adicionales")

    resumen = datos[["restaurante", campo]].rename(
        columns={"restaurante": "Restaurante", campo: "Salario mensual (Gs.)"})
    salario = resumen["Salario mensual (Gs.)"]
    st.dataframe(resumen.assign(**{"Salario mensual (Gs.)": salario.map(gs, na_action="ignore")}),
                 hide_index=True)
    grafico = resumen.dropna(subset=["Salario mensual (Gs.)"])
    grafico_por_local(grafico, "Salario mensual (Gs.)")
    faltantes = resumen.loc[resumen["Salario mensual (Gs.)"].isna(), "Restaurante"]
    if not faltantes.empty:
        st.caption("Sin datos para esta selección: " + ", ".join(faltantes))


def gs(valor):
    """Formatea un monto en guaranies con punto de miles, como se escribe aca."""
    return f"{round(valor):,} Gs.".replace(",", ".")


def avisar(tipo, texto):
    """Guarda un mensaje para mostrarlo despues de recargar la pagina."""
    st.session_state.aviso = (tipo, texto)
    st.rerun()


def mostrar_aviso():
    if "aviso" in st.session_state:
        tipo, texto = st.session_state.pop("aviso")
        {"ok": st.success, "error": st.error}.get(tipo, st.info)(texto)


def sin_cobrar(mozo, numero_mesa):
    return any(c.mesa == numero_mesa and c.estado not in (COBRADA, ANULADA) for c in mozo.comandas)


def agregar_plato(mozo, comanda, carta, codigo, cantidad, obs):
    """Agrega el plato y deja los campos en blanco para cargar el siguiente.

    Se ejecuta como callback del boton porque Streamlit solo permite cambiar el
    valor de un campo antes de volver a dibujarlo.
    """
    comanda.agregar_item(codigo, int(cantidad), obs.strip())
    mozo.guardar(comanda)
    st.session_state[f"cant_{comanda.numero}"] = 1
    st.session_state[f"obs_{comanda.numero}"] = ""
    st.session_state.aviso = ("ok", f"{cantidad} × {carta.obtener(codigo).nombre}"
                                    f" agregado a la comanda #{comanda.numero}.")


def abrir_comanda(mozo, mesa, clave):
    """Abre la comanda y deja vacio el campo del nombre para la siguiente."""
    cliente = st.session_state[clave].strip()
    if not st.session_state.mozo_actual:
        st.session_state.aviso = ("error", "Primero registre o elija el mozo en turno.")
        return
    if len(cliente) > 30:
        st.session_state.aviso = ("error", "El nombre puede tener hasta 30 caracteres.")
        return
    comanda = mozo.nueva_comanda(mesa, cliente)
    st.session_state[clave] = cliente_de_mesa(mesa)
    st.session_state.aviso = ("ok", f"Comanda {comanda.etiqueta()} abierta. Cargue los platos abajo.")


def anular_comanda(mozo, comanda):
    """Anula la comanda y desmarca la confirmacion para que no quede lista para otra."""
    mozo.cambiar_estado(comanda, ANULADA)
    st.session_state.confirmar_anular = False
    st.session_state.aviso = ("ok", f"Comanda {comanda.etiqueta()} anulada. Ya no aparece en cocina ni en caja.")


def detalle(comanda, carta):
    """Texto corto con los platos de una comanda y sus observaciones."""
    partes = []
    for item in comanda.items:
        producto = carta.obtener(item["codigo"])
        nombre = producto.nombre if producto else item["codigo"]
        partes.append(f"{item['cantidad']} × {nombre}" + (f" ({item['obs']})" if item["obs"] else ""))
    return ", ".join(partes) or "Sin platos todavía"


def mostrar(pagina, titulo=None):
    """Dibuja una pantalla de Operación. Los datos se leen de la base en cada clic."""
    carta = Carta()
    mesas = cargar_mesas()
    registro = Mozo("Sistema")
    mostrar_aviso()

    if pagina == "Inicio":
        # Datos actuales del restaurante
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        libres = sum(1 for m in mesas.values() if m.estado == "Libre")
        ocupadas = sum(1 for m in mesas.values() if m.estado != "Libre")

        en_cocina = len(registro.por_estado(EN_PREPARACION))
        listas = len(registro.por_estado(LISTA))

        ventas_hoy = sum(v["total"] for v in ventas_desde(hoy))

        activas = [
            c for c in registro.comandas
            if c.estado not in (COBRADA, ANULADA)
        ]

        # Encabezado de bienvenida
        logo_inicio, bienvenida = st.columns([1, 3], vertical_alignment="center")
        with logo_inicio:
            st.image(str(LOGO_KARUTECH), width=260, alt="Logotipo oficial de KaruTech")
        with bienvenida:
            mostrar_titulo_modulo("¡Bienvenido!", "Inicio")
            st.caption(
                "Panel de administración · Gestioná tu restaurante "
                "desde un solo lugar."
            )

        st.divider()

        # Próximo paso recomendado
        with st.container(border=True):
            st.markdown("### 💡 Recomendación del sistema")
            st.info(
                siguiente_paso(
                    SimpleNamespace(mesas=mesas, carta=carta)
                )
            )

        # Indicadores principales
        st.markdown("### 📊 Resumen del restaurante")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Mesas disponibles",
            f"{libres} / {len(mesas)}",
            help="Cantidad de mesas que están libres."
        )

        c2.metric(
            "En preparación",
            en_cocina,
            help="Comandas que están siendo preparadas."
        )

        c3.metric(
            "Listas para entregar",
            listas,
            help="Comandas terminadas por la cocina."
        )

        c4.metric(
            "Ventas de hoy",
            gs(ventas_hoy),
            help="Total de ventas registradas desde hoy."
        )

        st.divider()

        # Información operativa
        st.markdown("### 🍴 Actividad del restaurante")

        izquierda, derecha = st.columns(2, gap="large")

        # Estado de las mesas
        with izquierda:
            with st.container(border=True):
                st.markdown("#### 🪑 Estado de las mesas")

                m1, m2 = st.columns(2)
                m1.metric("Libres", libres)
                m2.metric("Ocupadas", ocupadas)

                if mesas:
                    tabla_mesas = pd.DataFrame([
                        {
                            "Mesa": f"Mesa {m.numero}",
                            "Capacidad": f"{m.capacidad} personas",
                            "Estado": (
                                "🟢 Libre"
                                if m.estado == "Libre"
                                else "🔴 Ocupada"
                            )
                        }
                        for m in mesas.values()
                    ])

                    st.dataframe(
                        tabla_mesas,
                        hide_index=True,
                        use_container_width=True
                    )
                else:
                    st.info("Todavía no hay mesas registradas.")

        # Comandas activas
        with derecha:
            with st.container(border=True):
                st.markdown("#### 📋 Comandas en curso")

                st.metric("Total de comandas activas", len(activas))

                if activas:
                    tabla_comandas = pd.DataFrame([
                        {
                            "Comanda": f"#{c.numero}",
                            "Mesa": f"Mesa {c.mesa}",
                            "Estado": f"{ICONOS[c.estado]} {c.estado}"
                        }
                        for c in activas
                    ])

                    st.dataframe(
                        tabla_comandas,
                        hide_index=True,
                        use_container_width=True
                    )
                else:
                    st.success("No hay comandas pendientes.")

        st.divider()

        # Información adicional
        st.markdown("### 📌 Estado operativo")

        a, b, c = st.columns(3)

        a.metric(
            "Total de mesas",
            len(mesas)
        )

        b.metric(
            "Comandas en curso",
            len(activas)
        )

        c.metric(
            "Mozo en turno",
            st.session_state.mozo_actual or "Sin asignar"
        )

        st.caption(
            f"Última actualización: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
        )


    elif pagina == "Clientes":
        mostrar_titulo_modulo("Clientes", "Clientes")
        with st.form("cliente", clear_on_submit=True):
            nombre = st.text_input("Nombre y apellido", placeholder="ej.: Arturo Fleitas")
            if st.form_submit_button("Registrar cliente", type="primary"):
                nombre = nombre.strip()
                if not 3 <= len(nombre) <= 40 or not NOMBRE_VALIDO.match(nombre):
                    avisar("error", "El nombre tiene que tener entre 3 y 40 letras, sin números.")
                registrar_cliente(nombre)
                avisar("ok", f"{nombre} registrado sin asignar una mesa.")

        st.subheader("Asignar mesa")
        pendientes = clientes_sin_mesa_hoy()
        libres = [m.numero for m in mesas.values() if m.estado == "Libre"]
        if pendientes:
            clientes_por_id = {c["id"]: c for c in pendientes}
            nombres = {c["id"]: f"{c['nombre']} · {c['llegada'][11:16]} (#{c['id']})"
                       for c in pendientes}
            cliente_id = st.selectbox("Cliente de hoy sin mesa", nombres,
                                      format_func=nombres.get)
            if libres:
                numero_mesa = st.selectbox("Mesa disponible", libres,
                                           format_func=lambda n: f"Mesa {n}")
                if st.button("Asignar mesa", type="primary"):
                    try:
                        asignar_mesa_cliente(cliente_id, numero_mesa)
                    except ValueError as exc:
                        avisar("error", str(exc))
                    nombre_cliente = clientes_por_id[cliente_id]["nombre"]
                    avisar("ok", f"Mesa {numero_mesa} asignada a {nombre_cliente}.")
            else:
                st.info("No hay mesas disponibles. El cliente permanece registrado sin mesa.")
        else:
            st.caption("No hay clientes de hoy pendientes de mesa.")

        st.subheader("Llegaron hoy")
        clientes = clientes_de_hoy()
        if clientes:
            clientes = [{**c, "llegada": c["llegada"][11:16]} for c in clientes]   # solo la hora
            st.dataframe(pd.DataFrame(clientes).rename(columns={
                "nombre": "Nombre", "mesa": "Mesa", "llegada": "Hora de llegada"}),
                hide_index=True, use_container_width=True)
        else:
            st.caption("Todavía no se registró ningún cliente hoy.")


    elif pagina == "Mesas":
        mostrar_titulo_modulo("Mesas", "Mesas")
        with st.expander("Registrar una mesa nueva", expanded=not mesas):
            with st.form("mesa_nueva", clear_on_submit=True):
                c1, c2 = st.columns(2)
                numero = c1.number_input("Número de mesa", 1, MAX_NUMERO_MESA, 1)
                capacidad = c2.number_input("Capacidad (personas)", 1, MAX_CAPACIDAD, 4)
                if st.form_submit_button("Registrar", type="primary"):
                    if numero in mesas:
                        avisar("error", f"La mesa {numero} ya está registrada.")
                    mesas[numero] = Mesa(numero, capacidad)
                    guardar_mesas(mesas)
                    avisar("ok", f"Mesa {numero} registrada (capacidad {capacidad}).")

        if not mesas:
            st.caption("Todavía no hay mesas. Registre la primera arriba.")
        columnas = st.columns(4)
        for i, mesa in enumerate(mesas.values()):
            with columnas[i % 4].container(border=True):
                libre = mesa.estado == "Libre"
                st.markdown(f"### Mesa {mesa.numero}")
                st.caption(f"{mesa.capacidad} personas")
                st.markdown(("🟢 **Libre**" if libre else "🔴 **Ocupada**"))
                if libre and st.button("Ocupar", key=f"ocupar_{mesa.numero}", use_container_width=True):
                    mesa.ocupar()
                    guardar_mesas(mesas)
                    avisar("ok", f"Mesa {mesa.numero} ocupada.")
                if not libre and st.button("Liberar", key=f"liberar_{mesa.numero}", use_container_width=True):
                    # No se libera una mesa que todavia debe algo: primero se cobra en Caja
                    if sin_cobrar(registro, mesa.numero):
                        avisar("error", f"La mesa {mesa.numero} tiene una comanda sin cobrar."
                                        " Primero cóbrela en Caja.")
                    mesa.liberar()
                    guardar_mesas(mesas)
                    avisar("ok", f"Mesa {mesa.numero} liberada.")


    elif pagina == "Menú":
        mostrar_titulo_modulo("Menú", "Menú")
        tab_carta, tab_combo, tab_disponibles = st.tabs(["Carta", "Combo óptimo", "Disponibilidad"])

        with tab_carta:
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            texto = c1.text_input("Buscar plato", placeholder="ej.: milanesa")
            ordenar = c2.toggle("Ordenar por precio")
            # La busqueda y el orden son los mismos de la consola
            productos = carta.buscar(texto) if texto else list(carta.productos.values())
            if ordenar:
                productos = [p for p in carta.ordenar_por_precio() if p in productos]
            st.dataframe(pd.DataFrame([{
                "Código": p.codigo, "Plato": p.nombre, "Precio": gs(p.precio),
                "Estado": "✅ Disponible" if p.disponible else "⛔ Agotado"} for p in productos]),
                hide_index=True, use_container_width=True)

        with tab_combo:
            st.write("El cliente dice cuánto quiere gastar y el sistema arma el combo que mejor "
                     "aprovecha ese monto, con programación dinámica.")
            presupuesto = st.number_input("Presupuesto en Gs.", min_value=1000, step=5000, value=100000)
            if st.button("Armar combo", type="primary"):
                elegidos, total = carta.combo_optimo(int(presupuesto))
                if not elegidos:
                    st.warning("Con ese presupuesto no alcanza ni para el producto más barato.")
                else:
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Presupuesto", gs(presupuesto))
                    c2.metric("Total del combo", gs(total))
                    c3.metric("Sobra", gs(presupuesto - total))
                    st.dataframe(pd.DataFrame([{"Plato": p.nombre, "Precio": gs(p.precio)}
                                               for p in elegidos]),
                                 hide_index=True, use_container_width=True)

        with tab_disponibles:
            st.caption("Destilde un plato cuando se agote: el mozo ya no lo va a poder pedir.")
            tabla = pd.DataFrame([{"Código": p.codigo, "Plato": p.nombre, "Disponible": p.disponible}
                                  for p in carta.productos.values()])
            editada = st.data_editor(tabla, disabled=["Código", "Plato"], hide_index=True,
                                     use_container_width=True, key="disponibles")
            if not editada.equals(tabla):
                for fila in editada.itertuples():
                    carta.productos[fila.Código].disponible = bool(fila.Disponible)
                carta.guardar()
                avisar("ok", "Disponibilidad actualizada.")


    elif pagina == "Mozo":
        mostrar_titulo_modulo("Mozo", "Mozo")
        plantel = listar_mozos()
        NUEVO = "➕ Registrar un mozo nuevo"
        opciones = plantel + [NUEVO]
        actual = st.session_state.mozo_actual
        elegido = st.selectbox("Mozo en turno", opciones,
                               index=opciones.index(actual) if actual in plantel else len(plantel))
        if elegido == NUEVO:
            st.session_state.mozo_actual = None
            with st.form("nuevo_mozo", clear_on_submit=True):
                c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
                nuevo = c1.text_input("Nombre del mozo nuevo", placeholder="ej.: Lucas Saavedra")
                if c2.form_submit_button("Registrar mozo", use_container_width=True):
                    nuevo = nuevo.strip()
                    if not 2 <= len(nuevo) <= 30 or not NOMBRE_VALIDO.match(nuevo):
                        avisar("error", "El nombre del mozo tiene que tener entre 2 y 30 letras, sin números.")
                    registrar_mozo(nuevo)
                    st.session_state.mozo_actual = nuevo
                    avisar("ok", f"{nuevo} quedó registrado y en turno.")
        else:
            st.session_state.mozo_actual = elegido

        if not st.session_state.mozo_actual:
            st.info("Elija o registre el mozo en turno para empezar a tomar pedidos.")
        else:
            mozo = Mozo(st.session_state.mozo_actual)
            disponibles = [p for p in carta.productos.values() if p.disponible]
            ocupadas = sorted(m.numero for m in mesas.values() if m.estado == "Ocupada")
            pendientes = mozo.por_estado(PENDIENTE)
            listas = mozo.por_estado(LISTA)

            # Un resumen arriba para que el mozo vea de un vistazo donde hay algo que hacer
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Mesas ocupadas", len(ocupadas))
            c2.metric("Por cargar", len(pendientes))
            c3.metric("En cocina", len(mozo.por_estado(EN_PREPARACION)))
            c4.metric("Para entregar", len(listas))

            tab_pedido, tab_entregar, tab_anular = st.tabs(
                ["📝 Tomar pedido", f"🍽️ Para entregar ({len(listas)})", "❌ Anular"])

            with tab_pedido:
                if not ocupadas:
                    st.caption("No hay mesas ocupadas. Ocupe una en Mesas o Clientes.")
                else:
                    def nombre_mesa(numero):
                        por_cargar = sum(1 for c in pendientes if c.mesa == numero)
                        return f"Mesa {numero}" + (f" · {por_cargar} por cargar" if por_cargar else "")

                    mesa_elegida = st.selectbox("Mesa", ocupadas, format_func=nombre_mesa)
                    comandas_mesa = mozo.de_mesa(mesa_elegida)

                    # Lo que la mesa ya pidio y esta en camino, asi nadie carga dos veces lo mismo
                    en_camino = [c for c in comandas_mesa if c.estado != PENDIENTE]
                    if en_camino:
                        st.info(f"La mesa {mesa_elegida} ya pidió:\n\n" + "\n".join(
                            f"- **{c.etiqueta()}** · {ICONOS.get(c.estado, '⚪')} {c.estado} · "
                            f"Mozo {c.mozo} · {detalle(c, carta)}" for c in en_camino))

                    # Las comandas abiertas de la mesa se cargan aca mismo, sin cambiar de lugar
                    for comanda in (c for c in comandas_mesa if c.estado == PENDIENTE):
                        with st.container(border=True):
                            st.markdown(f"**Comanda {comanda.etiqueta()}** · {gs(comanda.calcular_total(carta))}")
                            st.caption(detalle(comanda, carta))
                            c1, c2, c3, c4 = st.columns([3, 1, 2, 1.2], vertical_alignment="bottom")
                            codigo = c1.selectbox("Plato", [p.codigo for p in disponibles],
                                                  key=f"plato_{comanda.numero}",
                                                  format_func=lambda c: f"{c} · {carta.obtener(c).nombre}")
                            # Los valores iniciales van en session_state para que el callback pueda
                            # limpiarlos despues de agregar un plato sin que Streamlit se queje
                            st.session_state.setdefault(f"cant_{comanda.numero}", 1)
                            st.session_state.setdefault(f"obs_{comanda.numero}", "")
                            cantidad = c2.number_input("Cantidad", 1, 20, key=f"cant_{comanda.numero}")
                            obs = c3.text_input("Observación", key=f"obs_{comanda.numero}",
                                                placeholder="ej.: sin cebolla")
                            c4.button("Agregar", key=f"agregar_{comanda.numero}", use_container_width=True,
                                      on_click=agregar_plato, args=(mozo, comanda, carta, codigo, cantidad, obs))
                            if st.button("Enviar a cocina", key=f"enviar_{comanda.numero}", type="primary",
                                         disabled=not comanda.items):
                                mozo.cambiar_estado(comanda, EN_PREPARACION)
                                avisar("ok", f"Comanda {comanda.etiqueta()} enviada a la cocina.")

                    st.markdown("**Nueva comanda para esta mesa**" if comandas_mesa else "**Abrir comanda**")
                    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
                    # El campo arranca con el cliente que tiene la mesa; se cambia solo si pide otra persona
                    clave = f"cliente_mesa_{mesa_elegida}"
                    st.session_state.setdefault(clave, cliente_de_mesa(mesa_elegida))
                    c1.text_input("A nombre de", key=clave, placeholder="ej.: Ana, para cobrar por separado",
                                  help="Viene con el cliente de la mesa. Cámbielo si el pedido es de otra persona.")
                    c2.button("Abrir otra comanda" if comandas_mesa else "Abrir comanda", type="primary",
                              use_container_width=True, on_click=abrir_comanda, args=(mozo, mesa_elegida, clave))

            with tab_entregar:
                if not listas:
                    st.caption("La cocina todavía no terminó ninguna comanda.")
                for comanda in listas:
                    with st.container(border=True):
                        c1, c2 = st.columns([4, 1], vertical_alignment="center")
                        c1.success(f"Lista para entregar · Comanda {comanda.etiqueta()}")
                        c1.write(detalle(comanda, carta))
                        if c2.button("Entregar", key=f"entregar_{comanda.numero}", use_container_width=True):
                            mozo.cambiar_estado(comanda, ENTREGADA)
                            avisar("ok", f"Comanda {comanda.etiqueta()} entregada.")

            with tab_anular:
                anulables = mozo.anulables()
                if not anulables:
                    st.caption("No hay comandas para anular. Solo se anulan las que todavía no se entregaron.")
                else:
                    por_numero = {c.numero: c for c in anulables}
                    numero = st.selectbox("Comanda", list(por_numero), key="anular_comanda",
                                          format_func=lambda n: f"{por_numero[n].etiqueta()} · "
                                                                f"{por_numero[n].estado} · {detalle(por_numero[n], carta)}")
                    seguro = st.checkbox("Confirmo que quiero anular esta comanda", key="confirmar_anular")
                    st.button("Anular comanda", disabled=not seguro, on_click=anular_comanda,
                              args=(mozo, por_numero[numero]))


    elif pagina == "Cocina":
        mostrar_titulo_modulo("Cocina", "Cocina")
        st.caption(f"Orden de salida: la comanda más antigua primero. Desde {LIMITE_DEMORA} minutos"
                   " de espera se marca como demorada.")
        cocina = Pass(carta)
        if not cocina.cola:
            st.info("No hay comandas en cocina. Llegan cuando el mozo usa «Enviar a cocina».")
        for posicion, comanda in enumerate(cocina.cola):
            espera = comanda.minutos_de_espera()
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                encabezado = f"**Comanda {comanda.etiqueta()} · Mozo {comanda.mozo}**"
                if posicion == 0:
                    encabezado = "⭐ Siguiente en salir · " + encabezado
                c1.markdown(encabezado)
                if espera >= LIMITE_DEMORA:
                    c1.error(f"Demorada · {espera} min de espera")
                else:
                    c1.warning(f"En preparación · {espera} min de espera")
                for item in comanda.items:
                    producto = carta.obtener(item["codigo"])
                    c1.write(f"{item['cantidad']} × {producto.nombre if producto else item['codigo']}"
                             + (f" — _{item['obs']}_" if item["obs"] else ""))
                if c2.button("Marcar lista", key=f"lista_{comanda.numero}", type="primary",
                             use_container_width=True):
                    cocina.marcar_lista(comanda)
                    avisar("ok", f"Comanda #{comanda.numero} lista. Avisar al mozo {comanda.mozo}.")


    elif pagina == "Caja":
        mostrar_titulo_modulo("Caja", "Caja")
        entregadas = registro.por_estado(ENTREGADA)
        if not entregadas:
            st.info("No hay mesas con cuenta para cobrar. Aparecen cuando el mozo entrega la comanda.")
        else:
            con_deuda = sorted({c.mesa for c in entregadas})
            numero = st.selectbox("Mesa a cobrar", con_deuda, format_func=lambda m: f"Mesa {m}")
            comandas_mesa = [c for c in entregadas if c.mesa == numero]
            # Con varias comandas se elige cuales cobrar, asi cada uno puede pagar lo suyo
            if len(comandas_mesa) > 1:
                por_numero = {c.numero: c for c in comandas_mesa}
                elegidas = st.multiselect(
                    "Comandas a cobrar", list(por_numero), default=list(por_numero), key=f"cobrar_mesa_{numero}",
                    format_func=lambda n: f"{por_numero[n].etiqueta()} · {gs(por_numero[n].calcular_total(carta))}",
                    help="Deje todas para cobrar la mesa junta, o elija solo las de una persona.")
                comandas_mesa = [por_numero[n] for n in elegidas]
            filas = []
            for c in comandas_mesa:
                for item in c.items:
                    producto = carta.obtener(item["codigo"])
                    precio = producto.precio if producto else 0
                    filas.append({"Comanda": f"#{c.numero} {c.cliente}".strip(), "Plato": producto.nombre if producto else item["codigo"],
                                  "Cantidad": item["cantidad"], "Precio": gs(precio),
                                  "Importe": gs(precio * item["cantidad"])})
            st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)

            # Si la mesa todavia espera algun pedido se avisa, porque no se va a liberar con este cobro
            en_curso = [c for c in registro.de_mesa(numero) if c.estado != ENTREGADA]
            if en_curso:
                st.warning(f"La mesa {numero} todavía tiene pedidos sin entregar: "
                           + ", ".join(f"{c.etiqueta()} ({c.estado})" for c in en_curso)
                           + ". La mesa sigue ocupada hasta que se cobren también.")

            subtotal, impuesto, total = calcular_cuenta(comandas_mesa, carta)
            c1, c2, c3 = st.columns(3)
            c1.metric("Subtotal", gs(subtotal))
            c2.metric(f"IVA ({IVA:.0%})", gs(impuesto))
            c3.metric("Total a pagar", gs(total))
            if st.button("Confirmar cobro", type="primary", disabled=not comandas_mesa):
                cerrar_cuenta(numero, comandas_mesa, registro, mesas, carta)
                guardar_mesas(mesas)
                restantes = registro.de_mesa(numero)
                if restantes:
                    avisar("ok", f"Cobrado {gs(total)}: a la mesa {numero} le quedan {len(restantes)}"
                                 " comanda(s) por cobrar, así que sigue ocupada.")
                avisar("ok", f"Mesa {numero} cobrada ({gs(total)}) y liberada.")

        st.subheader("Ventas de hoy")
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        ventas = ventas_desde(hoy)
        if ventas:
            tabla = pd.DataFrame(ventas)
            tabla["fecha"] = tabla["fecha"].str[11:16]
            for columna in ("subtotal", "iva", "total"):
                tabla[columna] = tabla[columna].map(gs)
            st.dataframe(tabla.rename(columns={"fecha": "Hora", "mesa": "Mesa", "comandas": "Comandas",
                                               "subtotal": "Subtotal", "iva": "IVA", "total": "Total"}),
                         hide_index=True, use_container_width=True)
            st.metric("Total del día", gs(sum(v["total"] for v in ventas)))
        else:
            st.caption("Todavía no hubo cobros hoy.")


    elif pagina == "Reportes":
        mostrar_titulo_modulo("Reportes", "Reportes")
        st.subheader("Platos más vendidos")
        periodo = st.radio("Período", ["Hoy", "Últimos 7 días"], horizontal=True)
        ahora = datetime.now()
        desde = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
        if periodo == "Últimos 7 días":
            desde -= timedelta(days=6)
        vendidos = pd.DataFrame(platos_vendidos_desde(desde))
        if vendidos.empty:
            st.info("No hay comandas entregadas o cobradas en ese período.")
        else:
            mas_vendido = vendidos.iloc[0]
            st.metric("El más pedido", mas_vendido["plato"])
            st.caption(f"{mas_vendido['cantidad']} unidades vendidas")
            grafico = alt.Chart(vendidos).mark_bar(color=AZUL_GRAFICO).encode(
                x=alt.X("cantidad:Q", title="Unidades vendidas"),
                y=alt.Y("plato:N", sort="-x", title=None,
                        axis=alt.Axis(labelLimit=220, labelFontSize=14)),
                tooltip=["plato", "cantidad"])
            etiquetas = grafico.mark_text(align="left", dx=4, fontSize=13).encode(text="cantidad:Q")
            st.altair_chart((grafico + etiquetas).properties(height=36 * len(vendidos) + 40),
                            use_container_width=True)

    elif pagina == "Desperdicio":
        mostrar_titulo_modulo("Registrar desperdicio", "Desperdicio")
        mostrar_desperdicio(carta)

    elif pagina == "Datasets":
        mostrar_titulo_modulo(titulo or "Datasets", titulo or "Datasets")
        carpeta = Path(__file__).resolve().parent / "datasets"
        archivos = sorted(carpeta.glob("*.csv"))
        archivo = st.file_uploader("Cargar CSV para esta sesión", type=["csv"])
        if archivo is None and archivos:
            archivo = st.selectbox("Archivo de datos", archivos,
                                   format_func=lambda ruta: ruta.name)

        if archivo is None:
            st.info("Agregá un CSV a la carpeta datasets o cargalo desde esta pantalla.")
        else:
            separador = st.selectbox("Separador del CSV", [",", ";"])
            try:
                tabla = pd.read_csv(archivo, sep=separador,
                                    decimal="," if separador == ";" else ".",
                                    encoding="utf-8-sig")
            except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, OSError):
                st.error("Verificá que el CSV tenga datos, el separador correcto y formato UTF-8.")
            else:
                if archivo.name == "restaurantes_referencia_simulados.csv":
                    st.info("Datos simulados para practicar el análisis.")
                if not mostrar_panel_desperdicio(tabla):
                    vista = tabla.copy()
                    for campo in vista.columns:
                        if campo.endswith("_gs"):
                            vista[campo] = pd.to_numeric(vista[campo], errors="coerce").map(
                                gs, na_action="ignore")
                    st.dataframe(
                        vista.rename(columns={
                            "restaurante": "Local",
                            "dia": "Día",
                            "categoria": "Categoría",
                            "presentacion": "Presentación",
                            "precio_gs": "Precio (Gs.)",
                            "precio_promedio_gs": "Precio promedio (Gs.)",
                            "precio_minimo_gs": "Precio mínimo (Gs.)",
                            "precio_maximo_gs": "Precio máximo (Gs.)",
                            "salario_real_gs": "Salario confirmado (Gs.)",
                            "salario_simulado_gs": "Salario simulado (Gs.)",
                            "horas_atencion_publicadas": "Horas de atención",
                        }),
                        hide_index=True,
                    )
                    if not mostrar_graficos_datasets(tabla):
                        numericas = tabla.select_dtypes(include="number")
                        if not numericas.empty:
                            st.subheader("Resumen numérico")
                            st.dataframe(numericas.describe().T)
                            columna = st.selectbox("Columna para graficar", numericas.columns)
                            st.bar_chart(tabla, y=columna, color=AZUL_GRAFICO)

