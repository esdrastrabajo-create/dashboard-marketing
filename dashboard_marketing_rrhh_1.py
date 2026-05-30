import os
import sys
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output

# ==========================================
# 1. CONFIGURACIÓN DE DATOS Y ENTORNO
# ==========================================

try:
    FILE_PATH = [f for f in os.listdir('.') if f.startswith('Inteligencia') and f.endswith('.xlsx')][0]
    print(f"[→] Cargando datos desde: {FILE_PATH}")
    df_raw = pd.read_excel(FILE_PATH)
    print(f"[→] {len(df_raw):,} registros cargados exitosamente.")
except Exception as e:
    print(f"[X] ERROR CRÍTICO: No se encontró el archivo de Excel en la carpeta.")
    sys.exit(1)

# Estandarizar nombres de columnas
df_raw.columns = [c.strip() for c in df_raw.columns]

# Forzar conversión de fechas y extraer año de control
df_raw['fecha_contacto'] = pd.to_datetime(df_raw['fecha_contacto'], errors='coerce')
df_raw['año'] = df_raw['fecha_contacto'].dt.year.fillna(2024).astype(int)

# Normalización total de estados para evitar fallas de tipeo
def mapear_estado(val):
    v = str(val).lower().strip()
    if 'conv' in v: return 'Convertido'
    if 'perd' in v: return 'Perdido'
    if 'seg' in v: return 'En seguimiento'
    if 'nuev' in v: return 'Nuevo'
    return 'Nuevo'

df_raw['estado_lead'] = df_raw['estado_lead'].apply(mapear_estado)

# Colores Corporativos (Modo Oscuro)
C = {
    "bg": "#0B0F19",       
    "surface": "#1E293B",  
    "text": "#F8FAFC",     
    "muted": "#94A3B8",    
    "accent": "#38BDF8",   
    "success": "#34D399",  
    "warning": "#FB7185",  
    "neutral": "#64748B"   
}
FONT = "Segoe UI, -apple-system, BlinkMacSystemFont, Roboto, sans-serif"

LAYOUT = {
    "paper_bgcolor": C["bg"],
    "plot_bgcolor": C["bg"],
    "font": {"family": FONT, "color": C["text"]},
    "margin": {"l": 40, "r": 20, "t": 50, "b": 40},
    "showlegend": False
}

# ==========================================
# 2. FUNCIONES DE PROCESAMIENTO Y GRÁFICOS
# ==========================================

def procesar_datos(df, anio, industria, tamano):
    dff = df.copy()
    if anio != "Todos":
        dff = dff[dff['año'] == int(anio)]
    if industria != "Todos":
        dff = dff[dff['industria'] == industria]
    if tamano != "Todos":
        dff = dff[dff['tamaño_empresa'] == tamano]
    return dff

def generar_kpis(df):
    total = len(df)
    if total == 0:
        return "0", "0.0%", "0", "0", "0"
    
    convertidos = sum(df['estado_lead'] == 'Convertido')
    perdidos = sum(df['estado_lead'] == 'Perdido')
    en_proceso = sum(df['estado_lead'] == 'En seguimiento')
    nuevos = sum(df['estado_lead'] == 'Nuevo')
    
    tasa_conv = (convertidos / total) * 100
    return f"{total:,}", f"{tasa_conv:.1f}%", f"{en_proceso:,}", f"{nuevos:,}", f"{perdidos:,}"

def fig_canales(df):
    if len(df) == 0:
        return go.Figure().update_layout(**LAYOUT, title="Sin datos")
        
    counts = df['canal_origen'].value_counts().reset_index()
    counts.columns = ['canal', 'cantidad']
    counts = counts.sort_values(by='cantidad', ascending=True)
    
    fig = go.Figure(go.Bar(
        x=counts['cantidad'], y=counts['canal'], orientation='h',
        marker_color=C["accent"], text=counts['cantidad'], textposition='outside',
        hovertemplate="<b>%{y}</b><br>Leads: %{x}<extra></extra>"
    ))
    fig.update_layout(**LAYOUT, title=dict(text="Volumen de Leads por Canal", font=dict(size=14, color=C["text"])))
    fig.update_xaxes(showgrid=True, gridcolor="#1E293B", zeroline=False)
    fig.update_yaxes(showgrid=False)
    return fig

def fig_pipeline(df):
    if len(df) == 0:
        return go.Figure().update_layout(**LAYOUT, title="Sin datos")
        
    counts = df['estado_lead'].value_counts()
    colores_map = {
        'Convertido': C["success"], 'Perdido': C["warning"],
        'En seguimiento': C["accent"], 'Nuevo': C["neutral"]
    }
    colores_lista = [colores_map.get(x, C["neutral"]) for x in counts.index]
    
    fig = go.Figure(go.Pie(
        labels=counts.index, values=counts.values, hole=0.5,
        marker=dict(colors=colores_lista), textinfo='percent+label',
        hovertemplate="<b>%{label}</b><br>Cantidad: %{value}<extra></extra>"
    ))
    fig.update_layout(**LAYOUT, title=dict(text="Estado del Pipeline del Embudo", font=dict(size=14, color=C["text"])))
    return fig

def fig_tendencia(df):
    """Gráfico corregido de tendencia: conteo simple mensual sin romper el servidor"""
    if len(df) == 0:
        return go.Figure().update_layout(**LAYOUT, title="Sin datos")
        
    df_timeline = df.copy()
    df_timeline['mes_año'] = df_timeline['fecha_contacto'].dt.to_period('M').astype(str)
    
    # Conteo limpio por mes para evitar errores de unstack
    ev = df_timeline.groupby('mes_año').size().reset_index(name='cantidad')
    ev = ev.sort_values('mes_año')
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ev['mes_año'], y=ev['cantidad'], name='Leads',
        mode='lines+markers', line=dict(color=C["accent"], width=3)
    ))
        
    fig.update_layout(**LAYOUT, title=dict(text="Evolución Temporal de Ingreso de Leads", font=dict(size=14, color=C["text"])))
    fig.update_xaxes(showgrid=True, gridcolor="#1E293B")
    fig.update_yaxes(showgrid=True, gridcolor="#1E293B")
    return fig

def fig_tabla(df):
    if len(df) == 0:
        return go.Figure().update_layout(**LAYOUT, title="Sin datos")
        
    ct = pd.crosstab(df['cargo'], df['interés_servicios'], values=df['estado_lead'], 
                     aggfunc=lambda x: (sum(x == 'Convertido') / len(x)) * 100 if len(x) > 0 else 0).fillna(0)
    
    top_cargos = df['cargo'].value_counts().head(10).index
    ct = ct.reindex(top_cargos, fill_value=0)
    
    fig = go.Figure(data=go.Heatmap(
        z=ct.values, x=list(ct.columns), y=list(ct.index),
        colorscale=[[0.0, "#475569"], [0.22, "#1E3A8A"], [0.30, "#0284C7"], [1.0, "#059669"]], 
        showscale=False,
        text=[[f"{val:.1f}%" for val in row] for row in ct.values], texttemplate="%{text}", textfont=dict(size=11, color="#FFFFFF", weight="bold"),
        hovertemplate="Cargo: %{y}<br>Servicio: %{x}<br>Conv: %{z:.1f}%<extra></extra>"
    ))
    
    fig.update_layout(font=dict(family=FONT, color=C["text"]), paper_bgcolor=C["bg"], plot_bgcolor=C["surface"],
                      title=dict(text="Top 10 cargo × servicio (semáforo verde ≥30%)", font=dict(size=13), x=0), margin=dict(l=0, r=0, t=40, b=0), height=360)
    return fig

# ==========================================
# 3. INTERFAZ GRÁFICA (LAYOUT)
# ==========================================

OPC_ANIO = ["Todos"] + sorted([str(x) for x in df_raw['año'].unique()], reverse=True)
OPC_IND = ["Todos"] + sorted([str(x) for x in df_raw['industria'].dropna().unique()])
OPC_TAM = ["Todos"] + sorted([str(x) for x in df_raw['tamaño_empresa'].dropna().unique()])

ST_CARD = {
    "backgroundColor": C["surface"], "borderRadius": "12px",
    "padding": "20px", "boxShadow": "0 4px 6px -1px rgba(0,0,0,0.3)",
    "display": "flex", "flexDirection": "column", "justifyContent": "center"
}
ST_KPI_NUM = {"fontSize": "28px", "fontWeight": "800", "color": C["text"], "marginTop": "4px"}
ST_KPI_LBL = {"fontSize": "12px", "color": C["muted"], "textTransform": "uppercase", "letterSpacing": "1px", "fontWeight": "600"}

app = Dash(__name__)
app.title = "Marketing & RRHH Command Center"

app.layout = html.Div(style={"backgroundColor": C["bg"], "minHeight": "100vh", "fontFamily": FONT, "padding": "24px", "color": C["text"]}, children=[
    
    html.Div(style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "borderBottom": "1px solid #1E293B", "paddingBottom": "16px", "marginBottom": "24px"}, children=[
        html.Div([
            html.H1("DASHBOARD DE MARKETING & RRHH", style={"fontSize": "24px", "fontWeight": "800", "letterSpacing": "-0.5px", "margin": "0", "color": C["text"]}),
            html.P("Auditoría de Conversión en Tiempo Real", style={"margin": "4px 0 0 0", "color": C["muted"], "fontSize": "13px"})
        ]),
        html.Div(style={"display": "flex", "gap": "16px"}, children=[
            html.Div(style={"width": "110px"}, children=[
                html.Label("Año", style={"fontSize": "11px", "color": C["muted"], "fontWeight": "700", "display": "block", "marginBottom": "4px"}),
                dcc.Dropdown(id="f-anio", options=OPC_ANIO, value="Todos", clearable=False, style={"color": "#000000"})
            ]),
            html.Div(style={"width": "180px"}, children=[
                html.Label("Industria", style={"fontSize": "11px", "color": C["muted"], "fontWeight": "700", "display": "block", "marginBottom": "4px"}),
                dcc.Dropdown(id="f-industria", options=OPC_IND, value="Todos", clearable=False, style={"color": "#000000"})
            ]),
            html.Div(style={"width": "150px"}, children=[
                html.Label("Tamaño Empresa", style={"fontSize": "11px", "color": C["muted"], "fontWeight": "700", "display": "block", "marginBottom": "4px"}),
                dcc.Dropdown(id="f-tamano", options=OPC_TAM, value="Todos", clearable=False, style={"color": "#000000"})
            ]),
        ])
    ]),
    
    html.Div(style={"display": "grid", "gridTemplateColumns": "repeat(5, 1fr)", "gap": "16px", "marginBottom": "24px"}, children=[
        html.Div(style=ST_CARD, children=[html.Span("Leads Totales", style=ST_KPI_LBL), html.Span(id="kpi-total", style=ST_KPI_NUM)]),
        html.Div(style=ST_CARD, children=[html.Span("Tasa Conversión", style=ST_KPI_LBL), html.Span(id="kpi-tasa", style={**ST_KPI_NUM, "color": C["accent"]})]),
        html.Div(style=ST_CARD, children=[html.Span("En Seguimiento", style=ST_KPI_LBL), html.Span(id="kpi-seg", style=ST_KPI_NUM)]),
        html.Div(style=ST_CARD, children=[html.Span("Nuevos", style=ST_KPI_LBL), html.Span(id="kpi-nuevos", style=ST_KPI_NUM)]),
        html.Div(style=ST_CARD, children=[html.Span("Perdidos", style=ST_KPI_LBL), html.Span(id="kpi-perdidos", style=ST_KPI_NUM)])
    ]),
    
    html.Div(style={"display": "grid", "gridTemplateColumns": "3fr 2fr", "gap": "24px", "marginBottom": "24px"}, children=[
        html.Div(style={"backgroundColor": C["surface"], "borderRadius": "12px", "padding": "16px"}, children=[dcc.Graph(id="g-canales", config={"displayModeBar": False})]),
        html.Div(style={"backgroundColor": C["surface"], "borderRadius": "12px", "padding": "16px"}, children=[dcc.Graph(id="g-pipeline", config={"displayModeBar": False})])
    ]),
    
    html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "24px"}, children=[
        html.Div(style={"backgroundColor": C["surface"], "borderRadius": "12px", "padding": "16px"}, children=[dcc.Graph(id="g-tendencia", config={"displayModeBar": False})]),
        html.Div(style={"backgroundColor": C["surface"], "borderRadius": "12px", "padding": "16px"}, children=[dcc.Graph(id="g-tabla", config={"displayModeBar": False})])
    ])
])

# ==========================================
# 4. CONTROL INTERACTIVO
# ==========================================

@app.callback(
    Output("kpi-total", "children"), Output("kpi-tasa", "children"),
    Output("kpi-seg", "children"), Output("kpi-nuevos", "children"), Output("kpi-perdidos", "children"),
    Output("g-canales", "figure"), Output("g-pipeline", "figure"),
    Output("g-tendencia", "figure"), Output("g-tabla", "figure"),
    Input("f-anio", "value"), Input("f-industria", "value"), Input("f-tamano", "value")
)
def actualizar_dashboard(anio, industria, tamano):
    dff = procesar_datos(df_raw, anio, industria, tamano)
    total, tasa, seg, nuevos, perdidos = generar_kpis(dff)
    return total, tasa, seg, nuevos, perdidos, fig_canales(dff), fig_pipeline(dff), fig_tendencia(dff), fig_tabla(dff)

if __name__ == "__main__":
    app.run(debug=False, port=8050)

    app = Dash(__name__)
server = app.server # <-- AÑADE ESTA LÍNEA JUSTO DEBAJO DE CREAR LA APP
