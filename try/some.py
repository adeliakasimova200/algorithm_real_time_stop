import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

# ==========================================
# 1. НАСТРОЙКИ ПУТЕЙ
# ==========================================
WELL_ID = '617'
TELEMETRY_DIR = Path('data/downtime_sample_100') / 'UNITEK' / WELL_ID
UNITED_FILE = TELEMETRY_DIR / 'united_617.csv'
OPERATOR_DIR = Path('data/downtime_sample_100') / 'АРМИТС' / WELL_ID
OPERATOR_FILE = OPERATOR_DIR / 'Простои.csv'
OUTPUT_FILE = TELEMETRY_DIR / 'matched_stops_final.csv'

plt.style.use('dark_background')
COLOR_TEAL = '#00FFC2'
COLOR_PURPLE = '#9D4EDD'
COLOR_RED = '#FF4C4C'
COLOR_YELLOW = '#FFD700'

# ==========================================
# 2. ЗАГРУЗКА ОПЕРАТОРА (УМНЫЙ ПАРСЕР)
# ==========================================
print("1. Загрузка оператора...")
try:
    try:
        df_ops = pd.read_csv(OPERATOR_FILE, sep=';', engine='python', on_bad_lines='warn')
    except:
        try:
            df_ops = pd.read_csv(OPERATOR_FILE, sep=',', engine='python', on_bad_lines='warn')
        except:
            df_ops = pd.read_csv(OPERATOR_FILE, sep=None, engine='python', on_bad_lines='warn')
    
    col_op_stop = 'Дата_остановки'
    col_op_start = 'Дата_пуска'
    
    def detect_format_and_parse(series):
        sample = series.dropna().iloc[0] if not series.dropna().empty else None
        if sample is None:
            return series
        
        sample = str(sample).strip()
        import re
        if re.match(r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}', sample):
            try:
                return pd.to_datetime(series, format='%Y-%m-%d %H:%M:%S', errors='coerce').dt.tz_localize(None)
            except:
                try:
                    return pd.to_datetime(series, format='%Y-%m-%d %H:%M', errors='coerce').dt.tz_localize(None)
                except:
                    return pd.to_datetime(series, dayfirst=False, errors='coerce').dt.tz_localize(None)
        
        date_parts = re.split(r'[./-]', sample.split()[0])
        if len(date_parts) >= 2:
            first_part = int(date_parts[0])
            second_part = int(date_parts[1])
            
            if first_part > 12:
                try:
                    return pd.to_datetime(series, format='%d.%m.%Y %H:%M:%S', errors='coerce').dt.tz_localize(None)
                except:
                    return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)
            elif second_part > 12:
                try:
                    return pd.to_datetime(series, format='%m/%d/%Y %H:%M:%S', errors='coerce').dt.tz_localize(None)
                except:
                    return pd.to_datetime(series, dayfirst=False, errors='coerce').dt.tz_localize(None)
            else:
                return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)
        
        return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)
    
    df_ops[col_op_stop] = detect_format_and_parse(df_ops[col_op_stop])
    df_ops[col_op_start] = detect_format_and_parse(df_ops[col_op_start])
    df_ops = df_ops.dropna(subset=[col_op_stop]).sort_values(col_op_stop).reset_index(drop=True)
    
    print(f"Строк оператора: {len(df_ops)}")
    print("\nПервые 5 записей оператора:")
    print(df_ops[[col_op_stop, col_op_start]].head())
    
    overlaps = 0
    for i in range(1, len(df_ops)):
        prev_end = df_ops.loc[i-1, col_op_start]
        curr_start = df_ops.loc[i, col_op_stop]
        if pd.notna(prev_end) and pd.notna(curr_start) and prev_end > curr_start:
            overlaps += 1
            print(f"  [!] Наложение: {df_ops.loc[i-1, col_op_stop]} -> {prev_end} и {curr_start} -> {df_ops.loc[i, col_op_start]}")
    
    if overlaps == 0:
        print("Наложений не найдено.")
        
except Exception as e:
    print(f"Ошибка: {e}")
    exit()

# ==========================================
# 3. ПОИСК НУЛЕЙ И РАСЧЕТ ПОРОГОВ (90%)
# ==========================================
print("\n2. Поиск нулей и расчет порогов (90%)...")
df_tel = pd.read_csv(UNITED_FILE)
df_tel['dt'] = pd.to_datetime(df_tel['dt']).dt.tz_localize(None) 
df_wide = df_tel.pivot_table(index='dt', columns='alias', values='value', aggfunc='first').sort_index()

df_wide['4x010D F_out'] = df_wide['4x010D F_out'].clip(lower=0)
df_wide['4x0109 Ped_load'] = df_wide['4x0109 Ped_load'].clip(lower=0)

working_mask = df_wide['4x010D F_out'] > 40
avg_freq = df_wide.loc[working_mask, '4x010D F_out'].mean()
avg_load = df_wide.loc[working_mask, '4x0109 Ped_load'].mean()
print(f"Средняя частота: {avg_freq:.1f} Гц, Средняя загрузка: {avg_load:.1f}%")

freq_90 = avg_freq * 0.9
load_90 = avg_load * 0.9
freq_zero = 2.0
load_zero = 5.0
print(f"Порог 90%: частота {freq_90:.1f} Гц, загрузка {load_90:.1f}%")
print(f"Порог нуля: частота {freq_zero} Гц, загрузка {load_zero}%")

# ==========================================
# 4. ПОИСК ЯКОРЕЙ И РАСШИРЕНИЕ ДО 90%
# ==========================================
print("\n3. Поиск якорей и расширение...")

freq_is_zero = (df_wide['4x010D F_out'] < freq_zero).fillna(False)
load_is_zero = (df_wide['4x0109 Ped_load'] < load_zero).fillna(False)
is_anchor = freq_is_zero & load_is_zero

anchor_intervals = []
start_time = None
for time, anchored in is_anchor.items():
    if anchored and start_time is None:
        start_time = time
    elif not anchored and start_time is not None:
        anchor_intervals.append((start_time, time))
        start_time = None
if start_time is not None:
    anchor_intervals.append((start_time, df_wide.index[-1]))

print(f"Найдено якорей: {len(anchor_intervals)}")

# Расширяем до 90%
expanded_dips = []
for anchor_start, anchor_end in anchor_intervals:
    idx = df_wide.index.get_loc(anchor_start)
    start_idx = idx
    while start_idx > 0:
        freq_val = df_wide['4x010D F_out'].iloc[start_idx]
        load_val = df_wide['4x0109 Ped_load'].iloc[start_idx]
        if freq_val >= freq_90 or load_val >= load_90:
            break
        start_idx -= 1
    
    idx = df_wide.index.get_loc(anchor_end)
    end_idx = idx
    while end_idx < len(df_wide) - 1:
        freq_val = df_wide['4x010D F_out'].iloc[end_idx]
        load_val = df_wide['4x0109 Ped_load'].iloc[end_idx]
        if freq_val >= freq_90 or load_val >= load_90:
            break
        end_idx += 1
    
    expanded_dips.append((df_wide.index[start_idx], df_wide.index[end_idx]))

print(f"После расширения: {len(expanded_dips)} падений")

# ==========================================
# 5. РАСЧЕТ МЕДИАНЫ И ПОРОГОВ ДЛЯ КОНЦА
# ==========================================
print("\n4. Расчет медианы...")

run_times = []
for i in range(len(expanded_dips) - 1):
    run_time = (expanded_dips[i+1][0] - expanded_dips[i][1]).total_seconds() / 60
    if run_time > 0:
        run_times.append(run_time)

if len(run_times) > 0:
    median_run = np.median(run_times)
    merge_short = max(1, median_run * 0.1)
    merge_long = max(5, median_run * 0.5)
    print(f"Медиана работы: {median_run:.1f} мин")
    print(f"Порог для коротких: {merge_short:.1f} мин")
    print(f"Порог для длинных: {merge_long:.1f} мин")
else:
    median_run = 60
    merge_short = 5
    merge_long = 30

# ==========================================
# 6. УТОЧНЕНИЕ КОНЦА (УЧЕТ СТАБИЛЬНОЙ РАБОТЫ)
# ==========================================
print("\n5. Уточнение конца простоя (стабильная работа)...")

STABLE_TIME = pd.Timedelta(minutes=merge_long)

final_dips = []
for start, end in expanded_dips:
    current_end = end
    idx = df_wide.index.get_loc(end)
    
    while idx < len(df_wide) - 1:
        next_dip = None
        for s, e in expanded_dips:
            if s > current_end:
                next_dip = (s, e)
                break
        
        if next_dip is None:
            break
            
        if (next_dip[0] - current_end) < STABLE_TIME:
            current_end = next_dip[1]
        else:
            break
    
    final_dips.append((start, current_end))

print(f"После уточнения: {len(final_dips)} падений")

# ==========================================
# 7. СКЛЕЙКА И ФИЛЬТРАЦИЯ
# ==========================================
print("\n6. Склейка и фильтрация...")

# Первая склейка
merged_raw = []
if final_dips:
    curr_start, curr_end = final_dips[0]
    for next_start, next_end in final_dips[1:]:
        gap = next_start - curr_end
        if gap < pd.Timedelta(minutes=merge_short):
            curr_end = max(curr_end, next_end)
        else:
            merged_raw.append((curr_start, curr_end))
            curr_start, curr_end = next_start, next_end
    merged_raw.append((curr_start, curr_end))

print(f"После первой склейки: {len(merged_raw)}")

# Фильтрация шума
durations = [(end - start).total_seconds() / 60 for start, end in merged_raw]
durations = np.array(durations)

if len(durations) > 0:
    sorted_durs = np.sort(durations)
    bins = np.logspace(np.log10(max(0.1, sorted_durs[0])), np.log10(sorted_durs[-1]), num=20)
    hist, bin_edges = np.histogram(sorted_durs, bins=bins)
    max_idx = np.argmax(hist)
    threshold = bin_edges[max_idx + 1] * 1.5 if max_idx < len(bin_edges) - 1 else 5.0
    threshold = max(1.0, min(threshold, 30.0))
    MIN_STOP_DURATION = pd.Timedelta(minutes=threshold)
else:
    MIN_STOP_DURATION = pd.Timedelta(minutes=5)

filtered_dips = [(s, e) for s, e in merged_raw if (e - s) >= MIN_STOP_DURATION]
print(f"После фильтрации: {len(filtered_dips)}")

# Вторая склейка
merged_dips = []
if filtered_dips:
    curr_start, curr_end = filtered_dips[0]
    for next_start, next_end in filtered_dips[1:]:
        gap = next_start - curr_end
        if gap < pd.Timedelta(minutes=merge_long):
            curr_end = max(curr_end, next_end)
        else:
            merged_dips.append((curr_start, curr_end))
            curr_start, curr_end = next_start, next_end
    merged_dips.append((curr_start, curr_end))

print(f"После второй склейки: {len(merged_dips)}")

# ==========================================
# 8. ДОПОЛНИТЕЛЬНАЯ ПРОВЕРКА ПОТЕРЯННЫХ ЯКОРЕЙ
#    (по пропускам данных вокруг якоря)
# ==========================================
print("\n7. Проверка потерянных якорей (по пропускам)...")

# Собираем все якоря, которые не вошли в итоговые простои
final_stops_set = set(merged_dips)
lost_anchors = [a for a in anchor_intervals if a not in final_stops_set]

print(f"Всего якорей: {len(anchor_intervals)}")
print(f"В итоговых простоях: {len(final_stops_set)}")
print(f"Потерянных якорей: {len(lost_anchors)}")

# Порог пропуска = медиана длительности найденных простоев
if len(merged_dips) > 0:
    stop_durations = [(end - start).total_seconds() / 60 for start, end in merged_dips]
    median_stop_duration = np.median(stop_durations)
    print(f"Медиана длительности найденных простоев: {median_stop_duration:.1f} мин")
    GAP_THRESHOLD = pd.Timedelta(minutes=max(5, min(median_stop_duration * 0.25, 60)))
else:
    GAP_THRESHOLD = pd.Timedelta(minutes=15)

print(f"Порог пропуска: {GAP_THRESHOLD}")

recovered_stops = []

for anchor_start, anchor_end in lost_anchors:
    idx = df_wide.index.get_loc(anchor_start)
    start_idx = idx
    left_gap = pd.Timedelta(0)
    if start_idx > 0:
        left_gap = df_wide.index[start_idx] - df_wide.index[start_idx - 1]
    
    idx_end = df_wide.index.get_loc(anchor_end)
    end_idx = idx_end
    right_gap = pd.Timedelta(0)
    if end_idx < len(df_wide) - 1:
        right_gap = df_wide.index[end_idx + 1] - df_wide.index[end_idx]
    
    has_long_gap = (left_gap > GAP_THRESHOLD) or (right_gap > GAP_THRESHOLD)
    
    if has_long_gap:
        # Ищем первое значение > 90% в обе стороны
        idx = df_wide.index.get_loc(anchor_start)
        start_idx = idx
        while start_idx > 0:
            freq_val = df_wide['4x010D F_out'].iloc[start_idx]
            load_val = df_wide['4x0109 Ped_load'].iloc[start_idx]
            if freq_val >= freq_90 or load_val >= load_90:
                break
            start_idx -= 1
        
        idx = df_wide.index.get_loc(anchor_end)
        end_idx = idx
        while end_idx < len(df_wide) - 1:
            freq_val = df_wide['4x010D F_out'].iloc[end_idx]
            load_val = df_wide['4x0109 Ped_load'].iloc[end_idx]
            if freq_val >= freq_90 or load_val >= load_90:
                break
            end_idx += 1
        
        recovered_start = df_wide.index[start_idx]
        recovered_end = df_wide.index[end_idx]
        recovered_stops.append((recovered_start, recovered_end))
        print(f"  [+] Восстановлен якорь: {anchor_start} -> {anchor_end} (пропуск: {max(left_gap, right_gap)})")

print(f"Восстановлено остановок: {len(recovered_stops)}")

if recovered_stops:
    merged_dips.extend(recovered_stops)
    merged_dips = sorted(merged_dips, key=lambda x: x[0])

print(f"Итого остановок после проверки: {len(merged_dips)}")


# ==========================================
# 8.5. ПОВТОРНАЯ СКЛЕЙКА ПОСЛЕ ВОССТАНОВЛЕНИЯ
# ==========================================
print("\n8. Повторная склейка после восстановления...")

# Объединяем все остановки (19 + восстановленные)
all_dips = sorted(merged_dips, key=lambda x: x[0])

# Первая склейка (merge_short)
merged_again_short = []
if all_dips:
    curr_start, curr_end = all_dips[0]
    for next_start, next_end in all_dips[1:]:
        gap = next_start - curr_end
        if gap < pd.Timedelta(minutes=merge_short):
            curr_end = max(curr_end, next_end)
        else:
            merged_again_short.append((curr_start, curr_end))
            curr_start, curr_end = next_start, next_end
    merged_again_short.append((curr_start, curr_end))

print(f"После первой склейки (merge_short={merge_short:.1f} мин): {len(merged_again_short)}")

# Вторая склейка (merge_long)
merged_again_long = []
if merged_again_short:
    curr_start, curr_end = merged_again_short[0]
    for next_start, next_end in merged_again_short[1:]:
        gap = next_start - curr_end
        if gap < pd.Timedelta(minutes=merge_long):
            curr_end = max(curr_end, next_end)
        else:
            merged_again_long.append((curr_start, curr_end))
            curr_start, curr_end = next_start, next_end
    merged_again_long.append((curr_start, curr_end))

print(f"После второй склейки (merge_long={merge_long:.1f} мин): {len(merged_again_long)}")

# Заменяем merged_dips на склеенные
merged_dips = merged_again_long
print(f"Итого остановок после повторной склейки: {len(merged_dips)}")


# ==========================================
# 9. ИТЕРАТИВНЫЙ ПОИСК
# ==========================================
print("\n8. Сопоставление...")
df_ops = df_ops.sort_values(col_op_stop).reset_index(drop=True)
merged_dips = sorted(merged_dips, key=lambda x: x[0])

matched_real = []
op_idx = len(df_ops) - 1
dip_idx = len(merged_dips) - 1

while op_idx >= 0 and dip_idx >= 0:
    op_row = df_ops.iloc[op_idx]
    op_start = op_row[col_op_stop]
    op_end = op_row[col_op_start]
    dip_start, dip_end = merged_dips[dip_idx]
    if pd.notna(op_end):
        overlap = (dip_start <= op_end) and (dip_end >= op_start)
    else:
        overlap = abs((dip_start - op_start).total_seconds()) < 30 * 24 * 3600
    if overlap:
        matched_real.append((op_idx, dip_start, dip_end))
        op_idx -= 1
        dip_idx -= 1
    else:
        if dip_start > op_start:
            op_idx -= 1
        else:
            dip_idx -= 1

while op_idx >= 0:
    matched_real.append((op_idx, pd.NaT, pd.NaT))
    op_idx -= 1

if len(matched_real) == 0:
    for i in range(len(df_ops)):
        matched_real.append((i, pd.NaT, pd.NaT))

matched_real.sort(key=lambda x: x[0])
df_result = pd.DataFrame()
df_result['Operator_Start'] = df_ops[col_op_stop]
df_result['Operator_End'] = df_ops[col_op_start]
df_result['Real_Start'] = [r[1] for r in matched_real]
df_result['Real_End'] = [r[2] for r in matched_real]

print(f"Сопоставлено: {df_result['Real_Start'].notna().sum()} из {len(df_ops)}")

# ==========================================
# 10. ВИЗУАЛИЗАЦИЯ
# ==========================================
df_result.to_csv(OUTPUT_FILE, index=False, encoding='utf-8-sig')

print("\nПостроение графиков...")
mask = (df_wide.index >= '2025-05-01') & (df_wide.index <= '2025-10-31')
df_plot = df_wide[mask].copy()

df_result['Real_Start'] = pd.to_datetime(df_result['Real_Start'])
df_result['Real_End'] = pd.to_datetime(df_result['Real_End'])

fig, axes = plt.subplots(3, 1, figsize=(20, 15), sharex=True)

# --- ГРАФИК 1: ЧАСТОТА ---
ax1 = axes[0]
df_plot['4x010D F_out'].interpolate().plot(ax=ax1, color=COLOR_PURPLE, linewidth=1)
ax1.set_ylabel('Частота (Гц)', fontsize=12, color=COLOR_PURPLE)
ax1.set_title(f'Частота (красным — {len(merged_dips)} итоговых остановок)', fontsize=14, weight='bold')
ax1.set_ylim(bottom=0)
ax1.grid(color='gray', linestyle='--', alpha=0.3)
ax1.axhline(y=freq_90, color='orange', linestyle=':', label='90%')
ax1.legend()

# Рисуем ВСЕ итоговые остановки (после восстановления и повторной склейки)
for start, end in merged_dips:
    if start >= df_plot.index.min() and end <= df_plot.index.max():
        ax1.axvspan(start, end, color=COLOR_RED, alpha=0.6)

# --- ГРАФИК 2: ЗАГРУЗКА ---
ax2 = axes[1]
df_plot['4x0109 Ped_load'].interpolate().plot(ax=ax2, color=COLOR_TEAL, linewidth=1)
ax2.set_ylabel('Загрузка (%)', fontsize=12, color=COLOR_TEAL)
ax2.set_title('Загрузка', fontsize=14, weight='bold')
ax2.set_ylim(bottom=0)
ax2.grid(color='gray', linestyle='--', alpha=0.3)
ax2.axhline(y=load_90, color='orange', linestyle=':', label='90%')
ax2.legend()

# --- ГРАФИК 3: ИНТЕРВАЛЫ ---
ax3 = axes[2]
ax3.set_title('Интервалы (Верхний ряд — Найдено, Нижний ряд — Оператор)', fontsize=14, weight='bold')
ax3.set_ylabel('События', fontsize=12)
ax3.set_yticks([0.25, 0.75])
ax3.set_yticklabels(['Оператор', 'Найдено'])

# Рисуем ВСЕ итоговые остановки на верхнем ряду
for start, end in merged_dips:
    if start >= df_plot.index.min() and end <= df_plot.index.max():
        ax3.axvspan(start, end, ymin=0.5, ymax=1.0, color=COLOR_RED, alpha=0.6)

# Рисуем оператора на нижнем ряду
for _, row in df_ops.iterrows():
    op_start = row[col_op_stop]
    op_end = row[col_op_start]
    if pd.notna(op_end) and op_start >= df_plot.index.min() and op_end <= df_plot.index.max():
        ax3.axvspan(op_start, op_end, ymin=0.0, ymax=0.5, color=COLOR_YELLOW, alpha=0.6)

ax3.set_xlabel('Дата', fontsize=12)
ax3.grid(color='gray', linestyle='--', alpha=0.3)

for ax in axes:
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
    plt.setp(ax.get_xticklabels(), rotation=45)

plt.tight_layout()
plt.show()