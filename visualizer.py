import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from config import FREQ_COL, LOAD_COL

COLOR_TEAL = '#00FFC2'
COLOR_PURPLE = '#9D4EDD'
COLOR_RED = '#FF4C4C'
COLOR_YELLOW = '#FFD700'
COLOR_ORANGE = '#FFA500'


def plot_well(df_wide, df_ops, df_match, thresholds, stops,
              col_op_stop, col_op_start, well_id,
              start_date='2025-05-01', end_date='2025-10-31'):
    """Три панели: частота, загрузка, интервалы (найдено + оператор)."""
    plt.style.use('dark_background')

    mask = (df_wide.index >= start_date) & (df_wide.index <= end_date)
    df_plot = df_wide[mask].copy()

    fig, axes = plt.subplots(3, 1, figsize=(20, 15), sharex=True)

    # --- ЧАСТОТА ---
    ax1 = axes[0]
    df_plot[FREQ_COL].interpolate().plot(ax=ax1, color=COLOR_PURPLE, linewidth=1)
    ax1.set_ylabel('Частота (Гц)', fontsize=12, color=COLOR_PURPLE)
    ax1.set_title(
        f'Скважина {well_id} — частота (красным — {len(stops)} остановок)',
        fontsize=14, weight='bold'
    )
    ax1.set_ylim(bottom=0)
    ax1.grid(color='gray', linestyle='--', alpha=0.3)
    ax1.axhline(y=thresholds['freq_90'], color=COLOR_ORANGE,
                linestyle=':', label='90%')
    ax1.legend()

    for start, end in stops:
        if start >= df_plot.index.min() and end <= df_plot.index.max():
            ax1.axvspan(start, end, color=COLOR_RED, alpha=0.6)

    # --- ЗАГРУЗКА ---
    ax2 = axes[1]
    df_plot[LOAD_COL].interpolate().plot(ax=ax2, color=COLOR_TEAL, linewidth=1)
    ax2.set_ylabel('Загрузка (%)', fontsize=12, color=COLOR_TEAL)
    ax2.set_title('Загрузка', fontsize=14, weight='bold')
    ax2.set_ylim(bottom=0)
    ax2.grid(color='gray', linestyle='--', alpha=0.3)
    ax2.axhline(y=thresholds['load_90'], color=COLOR_ORANGE,
                linestyle=':', label='90%')
    ax2.legend()

    # --- ИНТЕРВАЛЫ ---
    ax3 = axes[2]
    ax3.set_title(
        'Интервалы (Верхний ряд — Найдено, Нижний ряд — Оператор)',
        fontsize=14, weight='bold'
    )
    ax3.set_ylabel('События', fontsize=12)
    ax3.set_yticks([0.25, 0.75])
    ax3.set_yticklabels(['Оператор', 'Найдено'])

    for start, end in stops:
        if start >= df_plot.index.min() and end <= df_plot.index.max():
            ax3.axvspan(start, end, ymin=0.5, ymax=1.0,
                        color=COLOR_RED, alpha=0.6)

    for _, row in df_ops.iterrows():
        op_start = row[col_op_stop]
        op_end = row[col_op_start]
        if (pd.notna(op_end)
                and op_start >= df_plot.index.min()
                and op_end <= df_plot.index.max()):
            ax3.axvspan(op_start, op_end, ymin=0.0, ymax=0.5,
                        color=COLOR_YELLOW, alpha=0.6)

    ax3.set_xlabel('Дата', fontsize=12)
    ax3.grid(color='gray', linestyle='--', alpha=0.3)

    for ax in axes:
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        plt.setp(ax.get_xticklabels(), rotation=45)

    plt.tight_layout()
    plt.show()
