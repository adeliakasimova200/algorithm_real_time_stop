
"""
Общая конфигурация проекта обнаружения остановок УЭЦН.

Здесь задаются:
- пути к данным и результатам;
- справочник тегов UNITEK;
- группы измерительных сигналов;
- предварительные параметры анализа;
- настройки сопоставления с АРМИТС;
- настройки визуализации.

Пороговые значения являются экспериментальными.
Их необходимо проверять на фактических данных.
"""

from pathlib import Path


# ============================================================
# 1. ПУТИ ПРОЕКТА
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent

DATA_DIR = PROJECT_DIR / "data"
BASE_DIR = DATA_DIR / "downtime_sample_100"

MANUFACTURER = "UNITEK"
OPERATOR_MANUFACTURER = "АРМИТС"

RESULTS_DIR = PROJECT_DIR / "results"

DETECTED_STOPS_DIR = RESULTS_DIR / "detected_stops"
MATCHED_EVENTS_DIR = RESULTS_DIR / "matched_events"
SIGNAL_QUALITY_DIR = RESULTS_DIR / "signal_quality"
LOGS_DIR = RESULTS_DIR / "logs"
PLOTS_DIR = RESULTS_DIR / "plots"


# ============================================================
# 2. ТЕГИ UNITEK
# Названия alias должны совпадать с исходными данными.
# ============================================================

# ----------------------------
# Электрические параметры
# ----------------------------

TAG_POWER = "4x012D Input_active_power"
TAG_REACTIVE_POWER = "4x012E Input_reactive_power"
TAG_FULL_POWER = "4x012F Input_full_power"

TAG_CURRENT = "4x010E I_out_fc"

TAG_CURRENT_A = "4x0105 Ia"
TAG_CURRENT_B = "4x0106 Ib"
TAG_CURRENT_C = "4x0107 Ic"

TAG_CURRENT_MOTOR_MAX = "4x00F3 Current_motor_max"

TAG_VOLTAGE_AC = "4x0104 Uac"
TAG_VOLTAGE_AB = "4x0102 Uab"
TAG_VOLTAGE_BC = "4x0103 Ubc"
TAG_DC_VOLTAGE = "4x010F Ud"

TAG_LOAD = "4x0109 Ped_load"
TAG_COS_PHI = "4x0108 CosF"

TAG_CURRENT_DISBALANCE = "4x0111 I_disbalance"
TAG_VOLTAGE_DISBALANCE = "4x0112 U_disbalance"

TAG_INSULATION = "4x0101 R_izol"
TAG_OUTPUT_VOLTAGE_TMPN = "4x0119 U_out_tmpn"


# ----------------------------
# Частота
# ----------------------------

TAG_FREQ = "4x010D F_out"
TAG_TURBINE_FREQUENCY = "4x0114 F_turbine"


# ----------------------------
# Расход
# ----------------------------

TAG_FLOWRATE_1 = "4x0075 LC1_current_flowrate"
TAG_FLOWRATE_2 = "4x0085 LC2_current_flowrate"


# ----------------------------
# Давление и гидравлика
# ----------------------------

TAG_PRESSURE = "4x0129 Pump_intake_pressure_kgs"

TAG_OUTPUT_PRESSURE_ACTIVE = "4x0116 P_out_active"
TAG_OUTPUT_PRESSURE_FULL = "4x0117 P_out_full"

TAG_BOTTOMHOLE_PRESSURE = "4x0610 Bottomhole pressure"
TAG_CURRENT_PUMP_HEAD = "4x0602 Current pump head"


# ----------------------------
# Температуры
# ----------------------------

TAG_MOTOR_TEMPERATURE = "4x0126 Motor_winding_temperature"
TAG_OIL_TEMPERATURE = "4x011B Motor_oil_temperature"
TAG_FC_TEMPERATURE = "4x0110 T_rad_fc"
TAG_INTAKE_TEMPERATURE = "4x011A Pump_intake_temperature"
TAG_DISCHARGE_TEMPERATURE = "4x0120 Pump_discharge_temperature"


# ----------------------------
# Вибрация
# Каждый показатель анализируется отдельно.
# ----------------------------

TAG_VIBRATION_X = "4x011C Vibration_X"
TAG_VIBRATION_Y = "4x011D Vibration_Y"
TAG_VIBRATION_Z = "4x0128 Vibration_Z"
TAG_VIBRATION_XY = "4x0127 Vibration_XY"
TAG_VIBRATION_XYZ = "4x0122 Vibration_XYZ"


# ----------------------------
# Служебные параметры
# ----------------------------

TAG_WORK_TIME_MINUTE = "4x0909 stat_Work_time_lasr_start_minute"
TAG_WORK_TIME_HOUR = "4x0908 stat_Work_time_last_start_hour"
TAG_TOTAL_WORK_TIME = "4x0903 stat_Work_time_total"

TAG_ACTIVE_ALARMS_1 = "4x008B Active_alarms_1"
TAG_ACTIVE_ALARMS_2 = "4x008D Active_alarms_2"


# ----------------------------
# Версии прошивок
# ----------------------------

TAG_DHS_SUBMERSIBLE_FIRMWARE = (
    "4x0365 DHS_submersible_firmware_version"
)
TAG_DHS_SURFACE_FIRMWARE = (
    "4x036E DHS_surface_firmware_version"
)
TAG_FC_FIRMWARE = "3x0470 FC_firmware_version"
TAG_CONTROLLER_SOFTWARE = "3x0430 set_Controller_software_version"
TAG_BOOTLOADER_SOFTWARE = "3x140E set_Bootloader_software_version"


# ============================================================
# 3. ГРУППЫ СИГНАЛОВ
# ============================================================

# Частота и нагрузка — основные ориентиры режима работы.
ANCHOR_TAGS = [
    TAG_FREQ,
    TAG_TURBINE_FREQUENCY,
    TAG_LOAD,
]


# Электрические параметры.
ELECTRICAL_TAGS = [
    TAG_POWER,
    TAG_REACTIVE_POWER,
    TAG_FULL_POWER,
    TAG_CURRENT,
    TAG_CURRENT_A,
    TAG_CURRENT_B,
    TAG_CURRENT_C,
    TAG_CURRENT_MOTOR_MAX,
    TAG_VOLTAGE_AC,
    TAG_VOLTAGE_AB,
    TAG_VOLTAGE_BC,
    TAG_DC_VOLTAGE,
    TAG_LOAD,
    TAG_COS_PHI,
    TAG_CURRENT_DISBALANCE,
    TAG_VOLTAGE_DISBALANCE,
    TAG_INSULATION,
    TAG_OUTPUT_VOLTAGE_TMPN,
]


# Гидравлические параметры.
HYDRAULIC_TAGS = [
    TAG_PRESSURE,
    TAG_OUTPUT_PRESSURE_ACTIVE,
    TAG_OUTPUT_PRESSURE_FULL,
    TAG_BOTTOMHOLE_PRESSURE,
    TAG_CURRENT_PUMP_HEAD,
    TAG_TURBINE_FREQUENCY,
    TAG_FLOWRATE_1,
    TAG_FLOWRATE_2,
]


# Температурные параметры.
TEMPERATURE_TAGS = [
    TAG_MOTOR_TEMPERATURE,
    TAG_OIL_TEMPERATURE,
    TAG_FC_TEMPERATURE,
    TAG_INTAKE_TEMPERATURE,
    TAG_DISCHARGE_TEMPERATURE,
]


# Вибрационные параметры.
VIBRATION_TAGS = [
    TAG_VIBRATION_X,
    TAG_VIBRATION_Y,
    TAG_VIBRATION_Z,
    TAG_VIBRATION_XY,
    TAG_VIBRATION_XYZ,
]


# Служебные числовые параметры.
SERVICE_TAGS = [
    TAG_WORK_TIME_MINUTE,
    TAG_WORK_TIME_HOUR,
    TAG_TOTAL_WORK_TIME,
    TAG_ACTIVE_ALARMS_1,
    TAG_ACTIVE_ALARMS_2,
]


# Версии прошивок не включаем в числовой анализ.
FIRMWARE_TAGS = [
    TAG_DHS_SUBMERSIBLE_FIRMWARE,
    TAG_DHS_SURFACE_FIRMWARE,
    TAG_FC_FIRMWARE,
    TAG_CONTROLLER_SOFTWARE,
    TAG_BOOTLOADER_SOFTWARE,
]


# Все числовые измерительные сигналы.
# Дубликаты удаляются с сохранением порядка.
ALL_NUMERIC_TAGS = list(dict.fromkeys(
    ELECTRICAL_TAGS
    + HYDRAULIC_TAGS
    + TEMPERATURE_TAGS
    + VIBRATION_TAGS
    + SERVICE_TAGS
))


# Сохраняем прежнее имя для совместимости с модулями.
ALL_TAGS = list(dict.fromkeys(
    ALL_NUMERIC_TAGS + FIRMWARE_TAGS
))


# Все числовые сигналы передаются на предобработку
# и оценку качества.
TARGET_TAGS = ALL_NUMERIC_TAGS.copy()


# Сигналы для отдельного анализа токовой нагрузки.
CURRENT_TAGS = [
    TAG_CURRENT,
    TAG_CURRENT_A,
    TAG_CURRENT_B,
    TAG_CURRENT_C,
    TAG_CURRENT_MOTOR_MAX,
]


# Сигналы давления.
PRESSURE_TAGS = [
    TAG_PRESSURE,
    TAG_OUTPUT_PRESSURE_ACTIVE,
    TAG_OUTPUT_PRESSURE_FULL,
    TAG_BOTTOMHOLE_PRESSURE,
    TAG_CURRENT_PUMP_HEAD,
]


# Сигналы вибрации.
VIBRATION_ANALYSIS_TAGS = VIBRATION_TAGS.copy()


# ============================================================
# 4. ПАРАМЕТРЫ ОПРЕДЕЛЕНИЯ РЕЖИМА РАБОТЫ
# ============================================================

# Предварительные значения.
# Не являются подтверждёнными физическими границами остановки.

WORKING_FREQ_MIN = 40.0

ANCHOR_FREQ_THRESHOLD = 2.0
ANCHOR_LOAD_THRESHOLD = 5.0

# Сохраняем прежнюю настройку для совместимости.
NINE_PERCENTILE_FACTOR = 0.9

# Минимальное количество доступных опорных сигналов,
# необходимое для уверенной классификации.
MIN_ANCHOR_SIGNALS = 1

# При противоречии частоты и нагрузки состояние
# должно оставаться неопределённым.
ALLOW_SINGLE_ANCHOR_CLASSIFICATION = False


# ============================================================
# 5. ПОДТВЕРЖДАЮЩИЕ СИГНАЛЫ
# ============================================================

# Пока не используем ток, давление и вибрацию как
# обязательное условие обнаружения остановки.
# Сначала оцениваем их информативность на данных.

USE_CURRENT_CONFIRMATION = False
USE_PRESSURE_CONFIRMATION = False
USE_VIBRATION = False

ANALYZE_CURRENT = True
ANALYZE_PRESSURE = True
ANALYZE_VIBRATION = True

ANALYZE_SIGNAL_STABILITY = True

# Порог относительного снижения тока пока не утверждён.
# None означает, что модуль не должен применять его
# как подтверждённый критерий.
CURRENT_DROP_THRESHOLD = None


# ============================================================
# 6. ПРОПУСКИ И ПОТЕРЯ ТЕЛЕМЕТРИИ
# ============================================================

# Пропуск телеметрии сам по себе не означает остановку УЭЦН.
# Он должен классифицироваться отдельно как потеря данных.

GAP_THRESHOLD_FACTOR = 3.0
GAP_THRESHOLD_MIN = 5.0
GAP_THRESHOLD_MAX = 60.0

# Допуск для оценки типичного интервала между измерениями.
GAP_ESTIMATION_MIN_SAMPLES = 10

# Не заполнять пропуски искусственными значениями.
INTERPOLATE_TELEMETRY = False
FILL_TELEMETRY_GAPS = False


# ============================================================
# 7. ИЗВЛЕЧЕНИЕ ИНТЕРВАЛОВ ОСТАНОВКИ
# ============================================================

# Состояния:
# working
# not_working
# candidate
# uncertain
# unknown
# telemetry_gap

# Не удаляем короткие события автоматически.
FILTER_SHORT_STOPS = False

MIN_STOP_DURATION_MIN = 1.0
MIN_STOP_DURATION_MAX = 30.0

# Время устойчивой работы определяется по данным.
STABLE_WORK_MIN = None


# ============================================================
# 8. ОБЪЕДИНЕНИЕ БЛИЗКИХ ОСТАНОВОК
# ============================================================

# Предварительные параметры.
# Все исходные события сохраняются независимо от объединения.

MERGE_SHORT_FACTOR = 0.1
MERGE_SHORT_MIN = 1.0

MERGE_LONG_FACTOR = 0.5
MERGE_LONG_MIN = 5.0

# Не удалять короткие остановки и попытки восстановления.
PRESERVE_RAW_STOPS = True
PRESERVE_RECOVERY_ATTEMPTS = True


# ============================================================
# 9. СОПОСТАВЛЕНИЕ С АРМИТС
# ============================================================

# Для каждой записи АРМИТС ищем все остановки UNITEK
# в пределах заданного временного окна.

MATCH_WINDOW_HOURS = 24

OP_COL_STOP = "Дата_остановки"
OP_COL_START = "Дата_пуска"

# Сопоставление выполняется только после проверки
# часового пояса исходных дат.
#
# UNITEK: даты могут быть timezone-aware UTC.
# АРМИТС: даты загружаются без подтверждённого часового пояса.

OPERATOR_TIMEZONE = None
UNITEK_TIMEZONE = "UTC"

ALLOW_TIMEZONE_CONVERSION = False
ALLOW_MATCH_WITH_UNVERIFIED_TIMEZONE = False

# Для каждой записи АРМИТС сохраняются все найденные
# соответствия, а не только ближайшее.
MATCH_ALL_CANDIDATES = True


# ============================================================
# 10. ВХОДНЫЕ ДАННЫЕ
# ============================================================

TELEMETRY_REQUIRED_COLUMNS = [
    "device_id",
    "alias",
    "value",
    "dt",
]

OPERATOR_REQUIRED_COLUMNS = [
    "skw_id",
    "НГДУ",
    "Цех",
    "Скважина",
    "Дата_остановки",
    "Дата_пуска",
    "Группа_простоя",
    "Подгруппа_простоя",
    "Причина_простоя",
]

OPERATOR_FILE_NAME = "Простои.csv"


# ============================================================
# 11. ОБРАБОТКА ДАННЫХ
# ============================================================

# Читаем только необходимые колонки, если формат файла
# и библиотека чтения позволяют это сделать.
TELEMETRY_COLUMNS = [
    "device_id",
    "alias",
    "value",
    "dt",
]

# Не удаляем исходные строки-дубликаты автоматически.
REMOVE_DUPLICATE_TELEMETRY = False

# Не заменяем пропущенные значения нулями.
FILL_NAN_WITH_ZERO = False


# ============================================================
# 12. ВИЗУАЛИЗАЦИЯ
# ============================================================

PLOT_ENABLED = True

PLOT_STYLE = "plotly_dark"
FIGURE_SIZE = (20, 15)

XTICK_ROTATION = 45
DATE_FORMAT = "%Y-%m-%d"
WEEKDAY_INTERVAL = 1

COLOR_TEAL = "#00FFC2"
COLOR_PURPLE = "#9D4EDD"
COLOR_RED = "#FF4C4C"
COLOR_YELLOW = "#FFD700"
COLOR_GRAY = "gray"


# ============================================================
# 13. ЛОГИРОВАНИЕ
# ============================================================

LOG_LEVEL = "INFO"
LOG_ENCODING = "utf-8"


# ============================================================
# 14. СОЗДАНИЕ ДИРЕКТОРИЙ
# ============================================================

OUTPUT_DIRS = [
    RESULTS_DIR,
    DETECTED_STOPS_DIR,
    MATCHED_EVENTS_DIR,
    SIGNAL_QUALITY_DIR,
    LOGS_DIR,
    PLOTS_DIR,
]
