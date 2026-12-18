import pandas as pd
from pathlib import Path

# --- НАСТРОЙКИ ---
WELL_ID = '617'
MANUFACTURER = 'UNITEK'
BASE_DIR = Path('data/downtime_sample_100') / MANUFACTURER / WELL_ID
CSV_DIR = BASE_DIR / 'csv_files'
OUTPUT_FILE = BASE_DIR / 'united_617.csv'

# Список тегов, которые нам нужны для анализа
target_tags = [
    '4x012D Input_active_power',          # Мощность
    '4x010D F_out',                       # Частота
    '4x010E I_out_fc',                    # Ток
    '4x0109 Ped_load',                    # Загрузка
    '4x0908 stat_Work_time_last_start_hour' # Часы работы
]

print("Чтение и объединение файлов...")
csv_files = sorted(CSV_DIR.glob('*.csv'))
dfs = []

for f in csv_files:
    # Читаем файл
    df = pd.read_csv(f)
    # Оставляем только нужные теги, чтобы не забивать память
    df = df[df['alias'].isin(target_tags)]
    if not df.empty:
        dfs.append(df)
        print(f"  Обработан: {f.name} (оставлено строк: {len(df)})")

df_united = pd.concat(dfs, ignore_index=True)

# Преобразуем время и удаляем пустые
df_united['dt'] = pd.to_datetime(df_united['dt'], errors='coerce')
df_united = df_united.dropna(subset=['dt']).sort_values('dt')

# Сохраняем в единый CSV
df_united.to_csv(OUTPUT_FILE, index=False, encoding='utf-8-sig')
print(f"\nГотово! Объединенный файл сохранен: {OUTPUT_FILE}")
print(f"Всего строк в объединенном файле: {len(df_united):,}")