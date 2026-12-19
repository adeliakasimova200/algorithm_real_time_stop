
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import OP_COL_STOP
from utils import setup_logger


SIGNAL_GROUPS = {
    "Нагрузка": ["load_1"],
    "Частота": ["frequency_1"],
    "Мощность": ["power_1", "power_2", "power_3"],
    "Ток": ["current_1", "current_2", "current_3", "current_4"],
    "Давление": ["pressure_1", "pressure_2", "pressure_3"],
    "Вибрация": [
        "vibration_1",
        "vibration_2",
        "vibration_3",
        "vibration_4",
        "vibration_5",
    ],
}


def plot_signals(
    df,
    well_id="unknown",
    operator_events=None,
    stop_events=None,
    output_path=None,
    timezone_verified=None,
):
    logger = setup_logger(well_id, name="visualizer")

    if df is None or df.empty:
        logger.warning("Нет данных для графика.")
        return None

    data = df.copy()
    data["dt"] = pd.to_datetime(data["dt"], errors="coerce")
    data = data.dropna(subset=["dt"]).sort_values("dt")

    available = {
        title: [
            column for column in columns
            if column in data.columns and data[column].notna().any()
        ]
        for title, columns in SIGNAL_GROUPS.items()
    }

    available = {
        title: columns
        for title, columns in available.items()
        if columns
    }

    if not available:
        logger.warning("Нет доступных сигналов.")
        return None

    fig = make_subplots(
        rows=len(available),
        cols=1,
        shared_xaxes=True,
        subplot_titles=list(available),
        vertical_spacing=0.04,
    )

    for row, (title, columns) in enumerate(available.items(), 1):
        for column in columns:
            fig.add_trace(
                go.Scatter(
                    x=data["dt"],
                    y=data[column],
                    name=column,
                    mode="lines",
                    connectgaps=False,
                ),
                row=row,
                col=1,
            )

    if stop_events is not None and not stop_events.empty:
        for _, event in stop_events.iterrows():
            start = pd.to_datetime(event["stop_start"], errors="coerce")
            end = pd.to_datetime(event["stop_end"], errors="coerce")

            if pd.notna(start) and pd.notna(end):
                fig.add_vrect(
                    x0=start,
                    x1=end,
                    fillcolor="red",
                    opacity=0.15,
                    line_width=0,
                )

    if operator_events is not None and not operator_events.empty:
        if OP_COL_STOP in operator_events.columns:
            for value in operator_events[OP_COL_STOP]:
                event_time = pd.to_datetime(value, errors="coerce")
                if pd.notna(event_time):
                    if event_time.tzinfo is not None:
                        event_time = event_time.tz_localize(None)

                    fig.add_vline(
                        x=event_time,
                        line_dash="dash",
                        line_color="orange",
                    )

    fig.update_layout(
        title=f"Телеметрия УЭЦН — скважина {well_id}",
        template="plotly_dark",
        height=max(700, 250 * len(available)),
        hovermode="x unified",
    )

    fig.update_xaxes(rangeslider_visible=True)

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.write_html(str(path), include_plotlyjs=True)

    return fig
