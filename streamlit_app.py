import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path

from config import (
    BASE_DATA_DIR,
    TELEMETRY_MANUFACTURER,
    OPERATOR_MANUFACTURER,
    FREQ_COL,
    LOAD_COL,
)
from data_loader import load_telemetry, load_operator
from detector import detect_stops
from matcher import match_events

# ============================================================
# Настройка страницы
# ============================================================
st.set_page_config(
    page_title="Анализ остановок УЭЦН",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .block-container {padding-top: 1rem; padding-bottom: 1rem;}

    .stApp {
        background-color: #0e1117;
        color: #e6e6e6;
    }

    .metric-card {
        background: #1a1f2b;
        border-radius: 14px;
        padding: 18px 20px;
        border: 1px solid #2a3140;
        box-shadow: 0 2px 6px rgba(0,0,0,0.25);
    }
    .metric-value {
        font-size: 30px;
        font-weight: 700;
        color: #00FFC2;
        line-height: 1.1;
    }
    .metric-label {
        font-size: 13px;
        color: #9aa4b2;
        margin-top: 4px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# Сканирование доступных скважин
# ============================================================
@st.cache_data
def get_available_wells():
    tel_dir = BASE_DATA_DIR / TELEMETRY_MANUFACTURER
    op_dir = BASE_DATA_DIR / OPERATOR_MANUFACTURER
    if not tel_dir.exists() or not op_dir.exists():
        return []
    tel_wells = {p.name for p in tel_dir.iterdir() if p.is_dir()}
    op_wells = {p.name for p in op_dir.iterdir() if p.is_dir()}
    return sorted(
        tel_wells & op_wells,
        key=lambda x: int(x) if str(x).isdigit() else str(x),
    )


wells = get_available_wells()

if not wells:
    st.error("Не найдено скважин с данными UNITEK и АРМИТС.")
    st.stop()

# ============================================================
# Боковая панель
# ============================================================
with st.sidebar:
    st.title("Управление")

    well_id = st.selectbox(
        "Скважина",
        options=wells,
        index=0,
        help="Выберите скважину для анализа",
    )

    st.divider()
    st.subheader("Что показывать")

    show_freq = st.checkbox("Частота", value=True)
    show_load = st.checkbox("Загрузка", value=True)
    show_found = st.checkbox("Найденные остановки", value=True)
    show_operator = st.checkbox("Интервалы оператора", value=True)

    st.divider()
    st.subheader("Диапазон дат")

    date_start = st.date_input(
        "Начало",
        value=pd.Timestamp("2025-05-01").date(),
    )
    date_end = st.date_input(
        "Конец",
        value=pd.Timestamp("2025-10-31").date(),
    )

    st.divider()
    st.caption("Данные: UNITEK + АРМИТС")


# ============================================================
# Пайплайн
# ============================================================
@st.cache_data(show_spinner=False)
def run_pipeline(well_id: str):
    df_wide = load_telemetry(well_id)
    df_ops, col_stop, col_start, col_type = load_operator(well_id)

    det = detect_stops(df_wide)
    stops = det["stops"]

    df_match = match_events(
        df_ops, col_stop, col_start, col_type,
        stops, df_wide, det["thresholds"],
    )

    return {
        "df_wide": df_wide,
        "df_ops": df_ops,
        "df_match": df_match,
        "stops": stops,
        "thresholds": det["thresholds"],
        "median": det["median"],
        "min_stop_duration": det["min_stop_duration"],
        "recovered": det["recovered"],
        "ambiguous": det["ambiguous"],
        "col_stop": col_stop,
        "col_start": col_start,
    }


with st.spinner(f"Обработка скважины {well_id}..."):
    result = run_pipeline(well_id)

# ============================================================
# Сохранение CSV в папку АРМИТС/{well_id}
# ============================================================
op_dir = BASE_DATA_DIR / OPERATOR_MANUFACTURER / str(well_id)
op_dir.mkdir(parents=True, exist_ok=True)

csv_path = op_dir / f"matched_{well_id}.csv"
result["df_match"].to_csv(csv_path, index=False, encoding="utf-8-sig")


# ============================================================
# Построение графика
# ============================================================
def build_figure(result, show_freq, show_load, show_found,
                 show_operator, start, end, well_id):
    df_wide = result["df_wide"]
    df_ops = result["df_ops"]
    stops = result["stops"]
    thresholds = result["thresholds"]
    col_stop = result["col_stop"]
    col_start = result["col_start"]

    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end) + pd.Timedelta(days=1)
    mask = (df_wide.index >= start_ts) & (df_wide.index <= end_ts)
    df_plot = df_wide[mask]

    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        subplot_titles=(
            f"Скважина {well_id} — частота ({len(stops)} остановок)",
            "Загрузка",
            "Интервалы (верх — найдено, низ — оператор)",
        ),
        vertical_spacing=0.06,
        row_heights=[0.30, 0.30, 0.40],
    )

    # --- Частота ---
    if show_freq and FREQ_COL in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=df_plot.index, y=df_plot[FREQ_COL],
                mode="lines", name="Частота",
                line=dict(color="#9D4EDD", width=1),
            ),
            row=1, col=1,
        )
        fig.add_hline(
            y=thresholds["freq_90"],
            line_dash="dot", line_color="orange",
            annotation_text="90%",
            annotation_position="top right",
            row=1, col=1,
        )

    # --- Загрузка ---
    if show_load and LOAD_COL in df_plot.columns:
        fig.add_trace(
            go.Scatter(
                x=df_plot.index, y=df_plot[LOAD_COL],
                mode="lines", name="Загрузка",
                line=dict(color="#00FFC2", width=1),
            ),
            row=2, col=1,
        )
        fig.add_hline(
            y=thresholds["load_90"],
            line_dash="dot", line_color="orange",
            annotation_text="90%",
            annotation_position="top right",
            row=2, col=1,
        )

    # --- Красные зоны на верхних панелях ---
    if show_found:
        for s, e in stops:
            if e < start_ts or s > end_ts:
                continue
            fig.add_vrect(
                x0=s, x1=e,
                fillcolor="red", opacity=0.25,
                line_width=0, row=1, col=1,
            )
            fig.add_vrect(
                x0=s, x1=e,
                fillcolor="red", opacity=0.25,
                line_width=0, row=2, col=1,
            )

    # --- Нижняя панель: найдено (верхний уровень) ---
    # Каждый интервал — отдельный прямоугольник через add_shape с yref="y3"
    if show_found:
        for s, e in stops:
            if e < start_ts or s > end_ts:
                continue
            fig.add_shape(
                type="rect",
                xref="x3", yref="y3",
                x0=s, x1=e,
                y0=1.5, y1=2.5,
                fillcolor="red", opacity=0.6,
                line=dict(width=0),
            )

    # --- Нижняя панель: оператор (нижний уровень) ---
    if show_operator:
        for _, row in df_ops.iterrows():
            op_start = row[col_stop]
            op_end = row[col_start]
            if pd.isna(op_start):
                continue
            if op_start > end_ts:
                continue
            if pd.notna(op_end) and op_end < start_ts:
                continue
            if pd.notna(op_end):
                fig.add_shape(
                    type="rect",
                    xref="x3", yref="y3",
                    x0=op_start, x1=op_end,
                    y0=0.0, y1=1.0,
                    fillcolor="gold", opacity=0.7,
                    line=dict(width=0),
                )
            else:
                fig.add_shape(
                    type="line",
                    xref="x3", yref="y3",
                    x0=op_start, x1=op_start,
                    y0=0.0, y1=1.0,
                    line=dict(color="gold", width=2, dash="dash"),
                )

    # --- Оси нижней панели ---
    fig.update_yaxes(
        range=[-0.2, 2.7],
        tickvals=[0.5, 2.0],
        ticktext=["Оператор", "Найдено"],
        title_text="",
        row=3, col=1,
    )

    # --- Масштабирование (rangeselector) ---
    fig.update_xaxes(
        rangeselector=dict(
            buttons=[
                dict(count=1, label="1д", step="day", stepmode="backward"),
                dict(count=7, label="7д", step="day", stepmode="backward"),
                dict(count=1, label="1м", step="month", stepmode="backward"),
                dict(count=3, label="3м", step="month", stepmode="backward"),
                dict(step="all", label="Всё"),
            ],
            bgcolor="#1a1f2b",
            activecolor="#00FFC2",
            font=dict(color="#e6e6e6"),
        ),
        row=1, col=1,
    )

    # --- Подписи дат на всех панелях ---
    fig.update_xaxes(showticklabels=True, showgrid=True,
                     gridcolor="#222833", row=1, col=1)
    fig.update_xaxes(showticklabels=True, showgrid=True,
                     gridcolor="#222833", row=2, col=1)
    fig.update_xaxes(showticklabels=True, showgrid=True,
                     gridcolor="#222833", title_text="Дата",
                     row=3, col=1)

    # --- Layout ---
    fig.update_layout(
        height=900,
        template="plotly_dark",
        hovermode="x unified",
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02,
                    xanchor="right", x=1),
        margin=dict(l=50, r=30, t=80, b=40),
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        font=dict(color="#e6e6e6"),
    )

    return fig


fig = build_figure(
    result, show_freq, show_load, show_found, show_operator,
    date_start, date_end, well_id,
)

html_path = op_dir / f"matched_{well_id}.html"
fig.write_html(html_path, include_plotlyjs="cdn")

# ============================================================
# Отображение
# ============================================================
st.title(f"Скважина {well_id}")

matched_count = int((~result["df_match"]["ambiguous"]).sum())
total_ops = len(result["df_ops"])
ambiguous_count = int(result["df_match"]["ambiguous"].sum())

c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-value">{len(result['stops'])}</div>
            <div class="metric-label">Найдено остановок</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c2:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-value">{matched_count}</div>
            <div class="metric-label">Сопоставлено (из {total_ops})</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c3:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-value">{ambiguous_count}</div>
            <div class="metric-label">Неоднозначных</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c4:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-value">{result['min_stop_duration']:.1f}</div>
            <div class="metric-label">Порог шума, мин</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.divider()

st.plotly_chart(fig, use_container_width=True)

st.divider()

with st.expander("Таблица сопоставления", expanded=False):
    st.dataframe(
        result["df_match"],
        use_container_width=True,
        height=400,
    )

st.caption(
    f"CSV: {csv_path} | HTML: {html_path} | "
    f"Медиана работы: {result['median']['median_run']:.1f} мин"
)