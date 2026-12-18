# import pandas as pd
# from pathlib import Path

# # --- НАСТРОЙКИ ---
# WELL_ID = '617'
# MANUFACTURER = 'UNITEK'
# BASE_DIR = Path('data/downtime_sample_100') / MANUFACTURER / WELL_ID

# # Создадим папку для CSV, чтобы не смешивать с parquet
# CSV_DIR = BASE_DIR / 'csv_files'
# CSV_DIR.mkdir(exist_ok=True)

# # Находим все parquet-файлы
# parquet_files = sorted(BASE_DIR.glob('*.parquet'))
# print(f"Найдено файлов: {len(parquet_files)}\n")

# # Конвертируем каждый
# for f in parquet_files:
#     print(f"Обработка: {f.name}")
    
#     # Читаем parquet
#     df = pd.read_parquet(f)
    
#     # Формируем имя для CSV (617_2025-05.parquet -> 617_2025-05.csv)
#     csv_name = f.stem + '.csv'
#     csv_path = CSV_DIR / csv_name
    
#     # Сохраняем в CSV (index=False, чтобы не было лишней колонки с индексами)
#     # encoding='utf-8-sig' нужен, чтобы Excel корректно открыл русские буквы, если они есть
#     df.to_csv(csv_path, index=False, encoding='utf-8-sig')
    
#     print(f"  -> Сохранено: {csv_path.name} (строк: {len(df)})")

# print("\nГотово! Все файлы сконвертированы.")

import pandas as pd
from pathlib import Path

# --- НАСТРОЙКИ ---
WELL_ID = '617'
MANUFACTURER = 'UNITEK'
BASE_DIR = Path('data/downtime_sample_100') / MANUFACTURER / WELL_ID
CSV_DIR = BASE_DIR / 'csv_files'

# --- 1. ЧТЕНИЕ ВСЕХ CSV ---
csv_files = sorted(CSV_DIR.glob('*.csv'))
print(f"Найдено файлов: {len(csv_files)}\n")

dfs = []
for f in csv_files:
    df = pd.read_csv(f)
    dfs.append(df)

df_all = pd.concat(dfs, ignore_index=True)
print(f"Всего строк: {len(df_all):,}\n")

# --- 2. ВЫВОД УНИКАЛЬНЫХ ТЕГОВ ---
print("=" * 80)
print("ПОЛНЫЙ СПИСОК УНИКАЛЬНЫХ ПАРАМЕТРОВ (ТЕГОВ):")
print("=" * 80)

# Считаем количество записей для каждого тега
tag_counts = df_all['alias'].value_counts()

# Проходим по каждому тегу и выводим примеры значений
for tag, count in tag_counts.items():
    # Берем 3 первых непустых значения для этого тега
    sample_values = df_all[df_all['alias'] == tag]['value'].dropna().head(3).tolist()
    
    # Форматируем вывод: Название (кол-во записей): примеры
    print(f"{tag:<40} | Записей: {count:<7} | Примеры: {sample_values}")

print("\n" + "=" * 80)
print(f"ВСЕГО УНИКАЛЬНЫХ ТЕГОВ: {len(tag_counts)}")
print("=" * 80)