import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

# --- НАСТРОЙКИ ---
WELL_ID = '617'
BASE_DIR = Path('data/downtime_sample_100') / 'UNITEK' / WELL_ID
UNITED_FILE = BASE_DIR / 'united_617.csv'

# Цвета
plt.style.use('dark_background')
COLOR_TEAL = '#00FFC2'
COLOR_PURPLE = '#9D4EDD'
COLOR_BLUE = '#00B4D8'
COLOR_LIME = '#C1FF72'
COLOR_RED = '#FF4C4C'

# 1. Загрузка
print("Загрузка данных...")
df_united = pd.read_csv(UNITED_FILE)
df_united['dt'] = pd.to_datetime(df_united['dt'])

df_wide = df_united.pivot_table(
    index='dt', 
    columns='alias', 
    values='value', 
    aggfunc='first'
).sort_index()

print(f"Диапазон данных: {df_wide.index.min()} — {df_wide.index.max()}")
print(f"Всего точек: {len(df_wide)}")

# 2. Построение 4 графиков за ВЕСЬ ПЕРИОД
fig, axes = plt.subplots(4, 1, figsize=(20, 14), sharex=True)

params = [
    ('4x012D Input_active_power', 'Мощность (кВт)', COLOR_TEAL),
    ('4x010D F_out', 'Частота (Гц)', COLOR_PURPLE),
    ('4x010E I_out_fc', 'Ток (А)', COLOR_LIME),
    ('4x0109 Ped_load', 'Загрузка Ped_load (%)', COLOR_BLUE)
]

for i, (col, title, color) in enumerate(params):
    ax = axes[i]
    if col in df_wide.columns:
        # Для общего вида используем тонкую линию и интерполяцию
        df_wide[col].interpolate().plot(ax=ax, color=color, linewidth=0.8)
        ax.set_ylabel(title, fontsize=12, color=color)
        ax.grid(color='gray', linestyle='--', alpha=0.3)
        
        # Добавляем горизонтальные пороги
        if 'Input_active_power' in col:
            ax.axhline(y=5, color=COLOR_RED, linestyle=':', linewidth=1)
        elif 'F_out' in col:
            ax.axhline(y=10, color=COLOR_RED, linestyle=':', linewidth=1)
        elif 'I_out_fc' in col:
            ax.axhline(y=20, color=COLOR_RED, linestyle=':', linewidth=1)
        elif 'Ped_load' in col:
            ax.axhline(y=5, color=COLOR_RED, linestyle=':', linewidth=1)
    else:
        ax.text(0.5, 0.5, f'{col} не найден', transform=ax.transAxes, ha='center')

axes[0].set_title(f'Параметры работы скважины {WELL_ID} за весь период', fontsize=18, weight='bold')
axes[-1].set_xlabel('Дата', fontsize=12)

# Форматируем ось X для месяцев
for ax in axes:
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=7)) # каждую неделю
    ax.tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.show()