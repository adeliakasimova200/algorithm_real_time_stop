from pathlib import Path

# ==========================================
# ПУТИ
# ==========================================
BASE_DATA_DIR = Path('data/downtime_sample_100')

TELEMETRY_MANUFACTURER = 'UNITEK'
OPERATOR_MANUFACTURER = 'АРМИТС'

# ==========================================
# КОЛОНКИ ТЕЛЕМЕТРИИ
# ==========================================
FREQ_COL = '4x010D F_out'
LOAD_COL = '4x0109 Ped_load'
CURRENT_COL = '4x010E I_out_fc'          # если нет — fallback на 'Ia'
CURRENT_FALLBACK_COL = '4x0105 Ia'
PRESSURE_COL = '4x0129 Pump_intake_pressure_kgs'

# ==========================================
# КОЛОНКИ ОПЕРАТОРА
# ==========================================
OP_STOP_COL = 'Дата_остановки'
OP_START_COL = 'Дата_пуска'
OP_TYPE_COL = 'Причина_простоя'          # если нет — fallback на 'Группа_простоя'
OP_TYPE_FALLBACK_COL = 'Группа_простоя'

# ==========================================
# ПОРОГИ АЛГОРИТМА
# ==========================================
FREQ_ZERO = 2.0
LOAD_ZERO = 5.0

EXPAND_FRACTION = 0.90

MERGE_SHORT_FRACTION = 0.10
MERGE_LONG_FRACTION = 0.50

MIN_STOP_DURATION_MIN = 1.0
MAX_STOP_DURATION_MIN = 30.0

# Восстановление потерянных якорей
GAP_THRESHOLD_FRACTION = 0.25
GAP_THRESHOLD_MIN = 5.0
GAP_THRESHOLD_MAX = 60.0

# Проверка по току
CURRENT_DROP_FRACTION = 0.50

# ==========================================
# СОПОСТАВЛЕНИЕ
# ==========================================
MATCH_WINDOW_HOURS = 24
