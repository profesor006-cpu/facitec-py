# KaruTech

Sistema para restaurantes pequeños que registra el servicio del día (mesas, mozo, cocina y
caja) y analiza cuánta comida se desperdicia, cuándo y por qué, para ayudar a preparar y
comprar mejor.

Proyecto del grupo **FACITEC-PY** para el Samsung Innovation Campus.

## Integrantes

- Arturo Fleitas Arteta (líder)
- Alba Lucía Florentín
- Aracely Cabrera
- Daiane Letícia Horst Bastian

## Problema y objetivo

Muchos restaurantes compran y cocinan sin datos, y lo que sobra termina en la basura. Cada
plato que se tira es dinero que ya se gastó en insumos.

El objetivo de KaruTech es que el restaurante tire menos comida usando sus propios datos:
qué platos se desperdician más, en qué días, en qué época del año y cómo influye la forma de
guardarlos.

## Cómo ejecutarlo

Requiere Python 3.11 o superior.

```
pip install -r requirements.txt
py -m streamlit run app.py
```

En Mac o Linux, usar `python3` en lugar de `py`.

El navegador abre el sistema en `http://localhost:8501`. La base de datos se crea sola en
`datos/restaurante.db` la primera vez.

Para cargar unas semanas de ventas y mermas de prueba en el módulo Desperdicio:

```
py scripts/generar_datos.py
```

También existe una versión de consola: `py main.py`.

## Pantallas

El menú tiene dos partes.

**Análisis**

| Pantalla | Qué muestra |
|---|---|
| Panel principal | Resumen del desperdicio del período y prioridades del último día |
| Calidad de datos | Diagnóstico y limpieza de un CSV: nulos, duplicados y categorías mal escritas |
| Tipos de comida | Desperdicio y oferta de las cartas por categoría |
| Almacenamiento | Desperdicio según se guarde refrigerado, congelado o a temperatura ambiente |
| Eventos y estaciones | Cómo cambia el desperdicio por estación del año, feriados, partidos y cumpleaños |
| Clasificación | Platos clasificados en desperdicio bajo, medio o alto con umbrales ajustables |
| Comparar locales | Precios, salarios y horarios de restaurantes de Katueté comparados con KaruTech |
| Recomendaciones | Cuánto preparar por plato y día, qué comprar menos y cuánto se ahorraría |

**Operación**

| Pantalla | Qué hace |
|---|---|
| Resumen del día | Mesas libres, pedidos en preparación y ventas del día |
| Registrar desperdicio | Lo que se preparó y lo que se tiró en cada servicio |
| Cocina y mozo | Comandas por mesa y su estado en la cocina |
| Mesas y clientes | Ocupar y liberar mesas, y registrar clientes |
| Caja y menú | Cobro con ticket, carta y combo según un presupuesto |
| Reportes | Platos más vendidos del día y de la semana |

## Datos

| Archivo | Contenido |
|---|---|
| `datasets/analisis_desperdicio_ejemplo.csv` | Un año simulado (dic/2025 a nov/2026) de lo preparado, vendido y desperdiciado por plato y franja |
| `datasets/desperdicio_por_producto.csv` | Desperdicio en kilos por producto de cuatro locales durante una semana |
| `datasets/comparacion_precios_promedio.csv` | Precios promedio por categoría en locales de Katueté |
| `datasets/menus_restaurantes_externos (1).csv` | Cartas de restaurantes de Katueté |
| `datasets/comparacion_salarios_restaurantes.csv` | Salarios por puesto en locales de Katueté |
| `datasets/comparacion_horarios_atencion.csv` | Horarios de atención de locales de Katueté |

El año de desperdicio es **simulado**: sirve para probar el análisis y no corresponde a un
restaurante real. Tiene en cuenta las estaciones del hemisferio sur, los feriados de
Paraguay, días de partido y cumpleaños, y una semilla fija para que siempre salgan los
mismos números. Lo que se registra en el sistema queda separado con origen "real".

Todos los montos están en **dólares**, porque el curso reúne alumnos de varios países. Los
precios y salarios reales de Katueté se convirtieron con 1 US$ = 6.000 Gs.

Todas las pantallas de Análisis leen los datos con una sola función,
`datos_analisis(desde, hasta, origen)` de `modulos/datos_analisis.py`, que devuelve estas
columnas: fecha, dia_semana, franja, estacion, tipo_evento, plato, categoria,
almacenamiento, preparado, vendido, desperdicio, costo_usd, motivo y origen.

## Estructura del proyecto

```
app.py              menú principal de Streamlit
main.py             versión de consola
modulos/            lógica del sistema: base de datos, mesas, mozo, caja, menú,
                    desperdicio, moneda y datos para el análisis
paginas/            pantallas de Análisis
datasets/           archivos CSV
scripts/            generador de datos de prueba
assets/             logo e íconos
```

## Herramientas

Python, pandas, Streamlit, Altair, Matplotlib, SQLite y Git/GitHub.

## Resultados con los datos simulados

- Se desperdicia el **11,2 %** de lo que se prepara, con una pérdida estimada de
  **US$ 9.750** en el año.
- El **verano** es la estación con más desperdicio (13,9 %).
- Los **feriados** son los peores días (28,2 %): viene menos gente pero se prepara como un
  día normal.
- Lo que se guarda a **temperatura ambiente** pierde el 16,7 %, contra el 4,8 % de lo
  congelado.

## Limitaciones y próximos pasos

- Los datos de desperdicio son simulados; el siguiente paso es probar el sistema en un local
  real.
- Predecir la demanda de cada plato para sugerir cuánto preparar cada día.
- Registrar desde la cocina lo que se tira, con el motivo.
