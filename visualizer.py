"""Интерактивная визуализация частоты, загрузки и интервалов остановок."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import OP_COL_STOP, OP_COL_START
from utils import setup_logger


def _as_datetime(values):
    return pd.to_datetime(values, errors="coerce", format="mixed")


def _add_event_segments(fig, events, start_col, end_col, y, name, color, row):
    if events is None or events.empty or start_col not in events:
        return
    xs, ys = [], []
    starts = _as_datetime(events[start_col])
    ends = _as_datetime(events[end_col]) if end_col in events else pd.Series(pd.NaT, index=events.index)
    for start, end in zip(starts, ends):
        if pd.isna(start):
            continue
        finish = end if pd.notna(end) and end >= start else start
        xs.extend([start, finish, None])
        ys.extend([y, y, None])
    if xs:
        fig.add_trace(
            go.Scatter(x=xs, y=ys, mode="lines+markers", name=name,
                       line={"color": color, "width": 8},
                       marker={"color": color, "size": 7},
                       connectgaps=False),
            row=row, col=1,
        )


def plot_signals(
    df,
    well_id="unknown",
    operator_events=None,
    stop_events=None,
    output_path=None,
    timezone_verified=None,
    max_points=100000,
):
    log = setup_logger(str(well_id), "visualizer")
    if df is None or df.empty or "dt" not in df:
        return None

    d = df.copy()
    d["dt"] = _as_datetime(d["dt"])
    d = d.dropna(subset=["dt"]).sort_values("dt")
    if len(d) > max_points:
        d = d.iloc[np.linspace(0, len(d) - 1, max_points, dtype="int64")]

    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.08,
        row_heights=[0.38, 0.30, 0.32],
        subplot_titles=["Выходная частота", "Загрузка Ped_load", "Остановки: UNITEK и АРМИТС"],
    )

    frequency_columns = [c for c in ("frequency_out", "frequency_turbine") if c in d and d[c].notna().any()]
    for column in frequency_columns:
        label = "F_out" if column == "frequency_out" else "F_turbine"
        fig.add_trace(
            go.Scatter(x=d["dt"], y=d[column], mode="lines", name=label,
                       connectgaps=False, line={"width": 1}),
            row=1, col=1,
        )
    if "frequency_90pct" in d and d["frequency_90pct"].notna().any():
        fig.add_trace(
            go.Scatter(x=d["dt"], y=d["frequency_90pct"], mode="lines",
                       name="90% рабочего значения частоты",
                       line={"color": "orange", "dash": "dash", "width": 1}),
            row=1, col=1,
        )

    if "load" in d and d["load"].notna().any():
        fig.add_trace(
            go.Scatter(x=d["dt"], y=d["load"], mode="lines", name="Ped_load",
                       connectgaps=False, line={"width": 1}),
            row=2, col=1,
        )
    if "load_90pct" in d and d["load_90pct"].notna().any():
        fig.add_trace(
            go.Scatter(x=d["dt"], y=d["load_90pct"], mode="lines",
                       name="90% рабочего значения загрузки",
                       line={"color": "orange", "dash": "dash", "width": 1}),
            row=2, col=1,
        )

    if stop_events is not None and not stop_events.empty:
        for _, event in stop_events.iterrows():
            start = event.get("stop_start")
            end = event.get("stop_end")
            if pd.notna(start) and pd.notna(end):
                fig.add_vrect(
                    x0=start, x1=end, fillcolor="red", opacity=0.18,
                    line_width=0, row=1, col=1,
                )
                fig.add_vrect(
                    x0=start, x1=end, fillcolor="red", opacity=0.18,
                    line_width=0, row=2, col=1,
                )

    _add_event_segments(fig, stop_events, "stop_start", "stop_end", 1, "Остановки UNITEK", "red", 3)
    _add_event_segments(fig, operator_events, OP_COL_STOP, OP_COL_START, 0, "Простои АРМИТС", "#FFD700", 3)

    fig.update_yaxes(title_text="Частота, Гц", row=1, col=1)
    fig.update_yaxes(title_text="Загрузка, %", row=2, col=1)
    fig.update_yaxes(title_text="События", tickvals=[0, 1], ticktext=["АРМИТС", "UNITEK"], range=[-0.5, 1.5], row=3, col=1)
    fig.update_layout(
        title=f"УЭЦН — скважина {well_id}",
        template="plotly_dark",
        height=900,
        hovermode="x unified",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
    )
    fig.update_xaxes(rangeslider_visible=True, row=3, col=1)

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Встраиваем Plotly в HTML, чтобы график открывался без интернета.
        fig.write_html(str(path), include_plotlyjs=True, full_html=True)
        log.info("График сохранён: %s", path)
    return fig
