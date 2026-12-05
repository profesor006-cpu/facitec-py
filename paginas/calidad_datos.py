"""Diagnóstico, limpieza y descarga de datos tabulares."""
from pathlib import Path

import pandas as pd
import streamlit as st

EJEMPLO = Path(__file__).resolve().parents[1] / "datasets" / "analisis_desperdicio_ejemplo.csv"
CATEGORIAS = {
    "pastas": "Pastas y masas",
    "pastas y masas": "Pastas y masas",
    "minutas": "Minutas",
    "bebidas": "Bebidas",
    "comida tipica": "Comida típica",
}
CANTIDADES = ("preparado", "vendido", "desperdicio")
LIMITE_VISTA = 50


def diagnostico(tabla):
    return {"Filas": len(tabla), "Celdas vacías": int(tabla.isna().sum().sum()),
            "Filas duplicadas": int(tabla.duplicated().sum())}


def limpiar(tabla):
    limpia = tabla.replace(r"^\s*$", pd.NA, regex=True)
    campos = ["categoria", "plato", *CANTIDADES]
    obligatorios = [campo for campo in campos if campo in limpia]
    for campo in CANTIDADES:
        if campo in limpia:
            valores = pd.to_numeric(limpia[campo], errors="coerce")
            limpia[campo] = valores.where(valores.ge(0) & valores.lt(float("inf")))

    etiquetas = pd.DataFrame(columns=["Antes", "Después", "Filas corregidas"])
    if "categoria" in limpia:
        antes = limpia["categoria"].astype("string")
        normal = antes.str.strip().str.replace(r"\s+", " ", regex=True)
        claves = (normal.str.casefold().str.normalize("NFKD")
                  .str.replace(r"[\u0300-\u036f]", "", regex=True))
        canonicas = dict(zip(claves.dropna()[::-1], normal[claves.notna()][::-1]))
        canonicas.update(CATEGORIAS)
        despues = claves.map(canonicas)
        cambio = antes.notna() & despues.ne(antes).fillna(False)
        etiquetas = (pd.DataFrame({"Antes": antes[cambio], "Después": despues[cambio]})
                     .value_counts().rename("Filas corregidas").reset_index())
        limpia["categoria"] = despues

    completas = limpia.dropna(subset=obligatorios).dropna(how="all")
    resultado = completas.drop_duplicates()
    return resultado, etiquetas, len(limpia) - len(completas), len(completas) - len(resultado)


def ejemplo_sucio():
    tabla = pd.read_csv(EJEMPLO)
    pastas = tabla.index[tabla["categoria"].eq("Pastas y masas")]
    tabla.loc[pastas[:2], "categoria"] = " pastas "
    tabla.loc[tabla.index[0], "preparado"] = pd.NA
    return pd.concat([tabla, tabla.iloc[[1]]], ignore_index=True)


def mostrar():
    st.title("Calidad de datos")
    st.caption("¿Qué cambia al limpiar un CSV de desperdicio?")
    archivo = st.file_uploader("Cargar un CSV", type=["csv"])
    try:
        if archivo is None:
            tabla = ejemplo_sucio()
            st.info("Demostración con un CSV simulado del proyecto. Se introdujeron vacíos, duplicados y variantes de categorías.")
        else:
            separador = st.selectbox("Separador", [",", ";"])
            tabla = pd.read_csv(archivo, sep=separador, encoding="utf-8-sig",
                                decimal="," if separador == ";" else ".")
            st.caption(f"Archivo cargado: {archivo.name}")
            if "origen" in tabla and tabla["origen"].astype(str).str.strip().str.casefold().eq("simulado").any():
                st.info("El archivo incluye registros simulados.")
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.error("No se pudo leer el CSV. Revisá que tenga encabezados, formato UTF-8 y el separador correcto.")
        return

    tabla = tabla.replace(r"^\s*$", pd.NA, regex=True)
    resultado, cambios, incompletas, duplicadas = limpiar(tabla)
    resumen = pd.DataFrame({"Antes": diagnostico(tabla), "Después": diagnostico(resultado)})
    st.subheader("Diagnóstico y comparación")
    st.dataframe(resumen)
    st.caption("Se descartan filas vacías o con valores faltantes o inválidos en plato, categoría y cantidades. Los campos opcionales quedan como estaban.")
    if not cambios.empty:
        st.write("Variantes de categorías unificadas")
        st.dataframe(cambios, hide_index=True)
    izquierda, derecha = st.columns(2)
    for columna, titulo, vista in [(izquierda, "Antes", tabla), (derecha, "Después", resultado)]:
        columna.markdown(f"**{titulo} · primeras {LIMITE_VISTA} filas**")
        columna.dataframe(vista.head(LIMITE_VISTA), hide_index=True)

    st.download_button("Descargar CSV limpio", resultado.to_csv(index=False).encode("utf-8-sig"),
                       file_name="datos_desperdicio_limpios.csv", mime="text/csv")
    st.subheader("Conclusión")
    st.write(f"Quedaron {len(resultado):,} de {len(tabla):,} filas. Se descartaron "
             f"{incompletas:,} filas incompletas o inválidas y {duplicadas:,} duplicadas. "
             f"Se unificaron categorías en {cambios['Filas corregidas'].sum():,} filas.")


mostrar()
