"""Построение графиков."""

"""
Интерактивная визуализация телеметрии УЭЦН с помощью Plotly.

Отображает:
- частоту и нагрузку;
- ток двигателя;
- давление на приёме;
- вибрацию;
- обнаруженные остановки;
- события АРМИТС (если переданы).

График можно масштабировать, перемещать и сохранять в HTML.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import OP_COL_STOP
from utils import setup_logger


def plot_signals(
    df,
    well_id="unknown",
    operator_events=None,
    output_path=None,
):
    """
    Строит интерактивный график телеметрии.

    Параметры:
        df:
            Временная таблица после detect_stops().
            Обязательный столбец: dt.

        well_id:
            Номер скважины.

        operator_events:
            Необязательная таблица событий АРМИТС.

        output_path:
            Необязательный путь для сохранения HTML.

    Возвращает:
        Объект plotly.graph_objects.Figure.
    """
    logger = setup_logger(well_id, name="visualizer")

    if df is None or df.empty:
        logger.warning("Нет данных для построения графика.")
        return None

    if "dt" not in df.columns:
        raise ValueError(
            "Для построения графика необходим столбец dt."
        )

    data = df.copy()

    data["dt"] = pd.to_datetime(
        data["dt"],
        errors="coerce",
        format="mixed",
    )

    data = (
        data.dropna(subset=["dt"])
        .sort_values("dt")
        .reset_index(drop=True)
    )

    if data.empty:
        logger.warning("Нет корректных временных меток.")
        return None

    panels = [
        ("frequency", "Частота", "Гц"),
        ("load", "Нагрузка", "%"),
        ("current", "Ток двигателя", "А"),
        ("pressure", "Давление на приёме", "кгс/см²"),
        ("vibration", "Вибрация", "мм/с"),
    ]

    available_panels = [
        panel for panel in panels
        if panel[0] in data.columns
        and data[panel[0]].notna().any()
    ]

    if not available_panels:
        logger.warning("В таблице нет доступных сигналов.")
        return None

    # Частота и нагрузка отображаются на одной панели,
    # остальные показатели — на отдельных.
    rows = []
    if any(name in data.columns for name in ["frequency", "load"]):
        rows.append(("frequency_load", "Частота и нагрузка"))

    for name, title, _ in panels:
        if name in ("frequency", "load"):
            continue

        if name in data.columns and data[name].notna().any():
            rows.append((name, title))

    fig = make_subplots(
        rows=len(rows),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.045,
        subplot_titles=[title for _, title in rows],
    )

    row_by_name = {
        name: index + 1
        for index, (name, _) in enumerate(rows)
    }

    # Частота и нагрузка.
    if "frequency_load" in row_by_name:
        row = row_by_name["frequency_load"]

        if "frequency" in data.columns:
            fig.add_trace(
                go.Scatter(
                    x=data["dt"],
                    y=data["frequency"],
                    name="Частота",
                    mode="lines",
                    connectgaps=False,
                ),
                row=row,
                col=1,
            )

        if "load" in data.columns:
            fig.add_trace(
                go.Scatter(
                    x=data["dt"],
                    y=data["load"],
                    name="Нагрузка",
                    mode="lines",
                    connectgaps=False,
                ),
                row=row,
                col=1,
            )

    # Остальные показатели.
    units = {
        "current": "А",
        "pressure": "кгс/см²",
        "vibration": "мм/с",
    }

    titles = {
        "current": "Ток двигателя",
        "pressure": "Давление на приёме",
        "vibration": "Вибрация",
    }

    for name in ["current", "pressure", "vibration"]:
        if name not in row_by_name:
            continue

        fig.add_trace(
            go.Scatter(
                x=data["dt"],
                y=data[name],
                name=titles[name],
                mode="lines",
                connectgaps=False,
                hovertemplate=(
                    "%{x}<br>"
                    + titles[name]
                    + ": %{y:.3f} "
                    + units[name]
                    + "<extra></extra>"
                ),
            ),
            row=row_by_name[name],
            col=1,
        )

    # Отметки остановок, подтверждённых детектором.
    if "stop_candidate" in data.columns:
        stop_points = data[
            data["stop_candidate"].fillna(False).astype(bool)
        ]

        if not stop_points.empty:
            stop_row = row_by_name.get(
                "frequency_load",
                1,
            )

            fig.add_trace(
                go.Scatter(
                    x=stop_points["dt"],
                    y=stop_points["frequency"]
                    if "frequency" in stop_points.columns
                    else [0] * len(stop_points),
                    name="Кандидаты на остановку",
                    mode="markers",
                    marker=dict(
                        symbol="x",
                        size=9,
                    ),
                    hovertemplate=(
                        "Кандидат на остановку<br>"
                        "%{x}<extra></extra>"
                    ),
                ),
                row=stop_row,
                col=1,
            )

    # Отметки событий АРМИТС.
    if operator_events is not None and not operator_events.empty:
        if OP_COL_STOP in operator_events.columns:
            events = pd.to_datetime(
                operator_events[OP_COL_STOP],
                errors="coerce",
                format="mixed",
            ).dropna()

            for event_time in events:
                fig.add_vline(
                    x=event_time,
                    line_dash="dash",
                    line_width=1,
                    line_color="orange",
                    opacity=0.7,
                )

    # Общий вид графика.
    fig.update_layout(
        title=f"Телеметрия УЭЦН — скважина {well_id}",
        template="plotly_dark",
        height=max(650, 230 * len(rows)),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
        margin=dict(
            l=70,
            r=35,
            t=110,
            b=65,
        ),
    )

    fig.update_xaxes(
        showgrid=True,
        rangeslider_visible=False,
    )

    fig.update_yaxes(
        showgrid=True,
        zeroline=False,
    )

    # Ползунок выбора временного интервала — внизу.
    fig.update_xaxes(
        rangeslider_visible=True,
        row=len(rows),
        col=1,
    )

    # Сохранение интерактивного HTML.
    if output_path is not None:
        output_file = Path(output_path)
        output_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        fig.write_html(
            str(output_file),
            include_plotlyjs=True,
            full_html=True,
        )

        logger.info(
            "График сохранён: %s",
            output_file,
        )

    logger.info(
        "График построен. Панелей: %s.",
        len(rows),
    )

    return fig

