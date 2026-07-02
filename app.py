"""
Dashboard Automático de Datos
=============================
Sube un CSV o Excel y la app genera KPIs, gráficos interactivos
y un resumen escrito, todo automáticamente. 100% Python, sin APIs de pago.

Cómo correrlo (en tu terminal):
    pip install streamlit pandas plotly openpyxl
    streamlit run app.py

Se abrirá solo en el navegador (normalmente http://localhost:8501).
"""

import streamlit as st
import pandas as pd
import plotly.express as px

# ---------------------------------------------------------------------------
# Configuración general de la página
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Dashboard Automático", page_icon="📊", layout="wide")
st.title("📊 Dashboard Automático de Datos")
st.caption("Sube un archivo y obtén análisis al instante. Sin configurar nada.")


# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------
def cargar_datos(archivo):
    """Lee CSV o Excel según la extensión y devuelve un DataFrame."""
    nombre = archivo.name.lower()
    if nombre.endswith(".csv"):
        # sep=None + engine="python" hace que pandas detecte el separador solo
        return pd.read_csv(archivo, sep=None, engine="python")
    return pd.read_excel(archivo)


def detectar_fechas(df):
    """Intenta convertir columnas de texto a fecha y devuelve las que sí lo son."""
    columnas_fecha = []
    for col in df.columns:
        if df[col].dtype == "object":
            # Probamos a convertir; si la mayoría se convierte bien, es fecha
            convertida = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
            if convertida.notna().mean() > 0.7:  # más del 70% son fechas válidas
                df[col] = convertida
                columnas_fecha.append(col)
    # También incluimos las que ya venían como datetime
    for col in df.select_dtypes(include=["datetime64[ns]"]).columns:
        if col not in columnas_fecha:
            columnas_fecha.append(col)
    return columnas_fecha


def formatear_numero(n):
    """Formatea números grandes de forma legible (1.2K, 3.4M...)."""
    if abs(n) >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if abs(n) >= 1_000:
        return f"{n/1_000:.1f}K"
    return f"{n:,.0f}"


# ---------------------------------------------------------------------------
# Carga del archivo
# ---------------------------------------------------------------------------
archivo = st.file_uploader(
    "Sube tu archivo CSV o Excel",
    type=["csv", "xlsx", "xls"],
    help="Por ejemplo: ventas, pedidos, gastos, cualquier tabla con datos.",
)

if archivo is None:
    st.info("👆 Sube un archivo para empezar. Prueba con una tabla de ventas.")
    st.stop()  # detiene la ejecución hasta que haya archivo

# Leemos los datos
try:
    df = cargar_datos(archivo)
except Exception as e:
    st.error(f"No pude leer el archivo: {e}")
    st.stop()

if df.empty:
    st.warning("El archivo está vacío.")
    st.stop()

# Detectamos tipos de columnas
columnas_fecha = detectar_fechas(df)
columnas_numericas = df.select_dtypes(include=["number"]).columns.tolist()
columnas_categoricas = [
    c for c in df.columns
    if c not in columnas_numericas and c not in columnas_fecha
]


# ---------------------------------------------------------------------------
# Barra lateral: el usuario elige qué analizar (con valores por defecto listos)
# ---------------------------------------------------------------------------
st.sidebar.header("⚙️ Configuración")

metrica = st.sidebar.selectbox(
    "Métrica a analizar (número)",
    options=columnas_numericas if columnas_numericas else ["(no hay columnas numéricas)"],
)

col_fecha = st.sidebar.selectbox(
    "Columna de fecha (opcional)",
    options=["(ninguna)"] + columnas_fecha,
)

col_categoria = st.sidebar.selectbox(
    "Agrupar por categoría (opcional)",
    options=["(ninguna)"] + columnas_categoricas,
)


# ---------------------------------------------------------------------------
# Sección 1: KPIs principales
# ---------------------------------------------------------------------------
st.subheader("Resumen general")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Filas", f"{len(df):,}")
c2.metric("Columnas", len(df.columns))

if columnas_numericas:
    total = df[metrica].sum()
    promedio = df[metrica].mean()
    c3.metric(f"Total {metrica}", formatear_numero(total))
    c4.metric(f"Promedio {metrica}", formatear_numero(promedio))


# ---------------------------------------------------------------------------
# Sección 2: Tendencia en el tiempo
# ---------------------------------------------------------------------------
resumen_texto = []  # aquí acumulamos frases para el resumen automático

if col_fecha != "(ninguna)" and columnas_numericas:
    st.subheader(f"📈 Evolución de {metrica} en el tiempo")

    serie = (
        df.dropna(subset=[col_fecha])
        .groupby(pd.Grouper(key=col_fecha, freq="D"))[metrica]
        .sum()
        .reset_index()
    )

    fig = px.line(serie, x=col_fecha, y=metrica, markers=True)
    fig.update_layout(margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

    # Resumen automático de la tendencia: comparamos primera y última mitad
    if len(serie) >= 2:
        mitad = len(serie) // 2
        primera = serie[metrica].iloc[:mitad].mean()
        segunda = serie[metrica].iloc[mitad:].mean()
        if primera > 0:
            cambio = (segunda - primera) / primera * 100
            direccion = "subió" if cambio >= 0 else "bajó"
            resumen_texto.append(
                f"La métrica **{metrica}** {direccion} un "
                f"**{abs(cambio):.1f}%** entre la primera y la segunda mitad del período."
            )


# ---------------------------------------------------------------------------
# Sección 3: Ranking por categoría
# ---------------------------------------------------------------------------
if col_categoria != "(ninguna)" and columnas_numericas:
    st.subheader(f"🏆 {metrica} por {col_categoria}")

    ranking = (
        df.groupby(col_categoria)[metrica]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )

    fig2 = px.bar(ranking, x=metrica, y=col_categoria, orientation="h")
    fig2.update_layout(margin=dict(t=10, b=10), yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig2, use_container_width=True)

    # Resumen automático del líder
    if not ranking.empty:
        lider = ranking.iloc[0]
        parte = lider[metrica] / df[metrica].sum() * 100 if df[metrica].sum() else 0
        resumen_texto.append(
            f"**{lider[col_categoria]}** es el mayor en {metrica}, "
            f"con {formatear_numero(lider[metrica])} "
            f"(**{parte:.1f}%** del total)."
        )


# ---------------------------------------------------------------------------
# Sección 4: Resumen escrito automático
# ---------------------------------------------------------------------------
if resumen_texto:
    st.subheader("📝 Resumen automático")
    for frase in resumen_texto:
        st.markdown(f"- {frase}")


# ---------------------------------------------------------------------------
# Sección 5: Ver los datos crudos
# ---------------------------------------------------------------------------
with st.expander("🔍 Ver datos"):
    st.dataframe(df, use_container_width=True)
