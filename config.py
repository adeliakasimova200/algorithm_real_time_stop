
"""
Общая конфигурация проекта:
пути, теги телеметрии, параметры анализа и визуализации.
"""

from pathlib import Path


# ============================================================
# ПУТИ ПРОЕКТА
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


# ============================================================
# ТЕГИ UNITEK
# Названия alias сохраняются в исходном виде.
# ============================================================

# Электрические параметры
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

# Частота
TAG_FREQ = "4x010D F_out"
TAG_TURBINE_FREQUENCY = "4x0114 F_turbine"

# Расход
TAG_FLOWRATE_1 = "4x0075 LC1_current_flowrate"
TAG_FLOWRATE_2 = "4x0085 LC2_current_flowrate"

# Давление и гидравлика
TAG_PRESSURE = "4x0129 Pump_intake_pressure_kgs"
TAG_OUTPUT_PRESSURE_ACTIVE = "4x0116 P_out_active"
TAG_OUTPUT_PRESSURE_FULL = "4x0117 P_out_full"
TAG_BOTTOMHOLE_PRESSURE = "4x0610 Bottomhole pressure"
TAG_CURRENT_PUMP_HEAD = "4x0602 Current pump head"

# Температуры
TAG_MOTOR_TEMPERATURE = "4x0126 Motor_winding_temperature"
TAG_OIL_TEMPERATURE = "4x011B Motor_oil_temperature"
TAG_FC_TEMPERATURE = "4x0110 T_rad_fc"
TAG_INTAKE_TEMPERATURE = "4x011A Pump_intake_temperature"
TAG_DISCHARGE_TEMPERATURE = "4x0120 Pump_discharge_temperature"

# Вибрация
TAG_VIBRATION_X = "4x011C Vibration_X"
TAG_VIBRATION_Y = "4x011D Vibration_Y"
TAG_VIBRATION_Z = "4x0128 Vibration_Z"
TAG_VIBRATION_XY = "4x0127 Vibration_XY"
TAG_VIBRATION_XYZ = "4x0122 Vibration_XYZ"

# Служебные параметры
TAG_WORK_TIME_MINUTE = "4x0909 stat_Work_time_lasr_start_minute"
TAG_WORK_TIME_HOUR = "4x0908 stat_Work_time_last_start_hour"
TAG_TOTAL_WORK_TIME = "4x0903 stat_Work_time_total"

TAG_ACTIVE_ALARMS_1 = "4x008B Active_alarms_1"
TAG_ACTIVE_ALARMS_2 = "4x008D Active_alarms_2"

# Версии прошивок
TAG_DHS_SUBMERSIBLE_FIRMWARE = "4x0365 DHS_submersible_firmware_version"
TAG_DHS_SURFACE_FIRMWARE = "4x036E DHS_surface_firmware_version"
TAG_FC_FIRMWARE = "3x0470 FC_firmware_version"
TAG_CONTROLLER_SOFTWARE = "3x0430 set_Controller_software_version"
TAG_BOOTLOADER_SOFTWARE = "3x140E set_Bootloader_software_version"


# ============================================================
# ГРУППЫ ТЕГОВ
# ============================================================

CORE_TAGS = [
    TAG_FREQ,
    TAG_LOAD,
    TAG_POWER,
    TAG_CURRENT,
    TAG_PRESSURE,
]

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

TEMPERATURE_TAGS = [
    TAG_MOTOR_TEMPERATURE,
    TAG_OIL_TEMPERATURE,
    TAG_FC_TEMPERATURE,
    TAG_INTAKE_TEMPERATURE,
    TAG_DISCHARGE_TEMPERATURE,
]

VIBRATION_TAGS = [
    TAG_VIBRATION_X,
    TAG_VIBRATION_Y,
    TAG_VIBRATION_Z,
    TAG_VIBRATION_XY,
    TAG_VIBRATION_XYZ,
]

SERVICE_TAGS = [
    TAG_WORK_TIME_MINUTE,
    TAG_WORK_TIME_HOUR,
    TAG_TOTAL_WORK_TIME,
    TAG_ACTIVE_ALARMS_1,
    TAG_ACTIVE_ALARMS_2,
]

FIRMWARE_TAGS = [
    TAG_DHS_SUBMERSIBLE_FIRMWARE,
    TAG_DHS_SURFACE_FIRMWARE,
    TAG_FC_FIRMWARE,
    TAG_CONTROLLER_SOFTWARE,
    TAG_BOOTLOADER_SOFTWARE,
]

# Полный перечень тегов для загрузки и оценки качества.
ALL_TAGS = list(dict.fromkeys(
    ELECTRICAL_TAGS
    + HYDRAULIC_TAGS
    + TEMPERATURE_TAGS
    + VIBRATION_TAGS
    + SERVICE_TAGS
    + FIRMWARE_TAGS
))

# Теги, которые в первую очередь нужны для обнаружения остановок.
TARGET_TAGS = list(dict.fromkeys(
    CORE_TAGS
    + HYDRAULIC_TAGS
    + TEMPERATURE_TAGS
    + VIBRATION_TAGS
    + SERVICE_TAGS
))


# ============================================================
# ПАРАМЕТРЫ ОБНАРУЖЕНИЯ
# ============================================================

# Предварительные экспериментальные значения.
# Не являются подтверждёнными физическими границами остановки.

WORKING_FREQ_MIN = 40.0
NINE_PERCENTILE_FACTOR = 0.9

ANCHOR_FREQ_THRESHOLD = 2.0
ANCHOR_LOAD_THRESHOLD = 5.0

# Подтверждение остановки другими сигналами.
USE_CURRENT_CONFIRMATION = True
USE_PRESSURE_CONFIRMATION = True

# Вибрацию анализируем отдельно, но не используем
# как обязательное подтверждение остановки.
ANALYZE_VIBRATION = True
USE_VIBRATION = False

ANALYZE_SIGNAL_STABILITY = True


# ============================================================
# ОБЪЕДИНЕНИЕ БЛИЗКИХ ОСТАНОВОК
# ============================================================

# Предварительные параметры — будут проверяться на выборке.
MERGE_SHORT_FACTOR = 0.1
MERGE_SHORT_MIN = 1.0

MERGE_LONG_FACTOR = 0.5
MERGE_LONG_MIN = 5.0

# Обработка пропусков телеметрии.
GAP_THRESHOLD_FACTOR = 0.25
GAP_THRESHOLD_MIN = 5.0
GAP_THRESHOLD_MAX = 60.0

# Короткие остановки автоматически не удаляем.
FILTER_SHORT_STOPS = False

MIN_STOP_DURATION_MIN = 1.0
MIN_STOP_DURATION_MAX = 30.0

# Определяется динамически на основании данных.
STABLE_WORK_MIN = None


# ============================================================
# СОПОСТАВЛЕНИЕ С АРМИТС
# ============================================================

# Для каждой записи АРМИТС ищем все подходящие остановки
# UNITEK в пределах этого временного окна.
MATCH_WINDOW_HOURS = 24

OP_COL_STOP = "Дата_остановки"
OP_COL_START = "Дата_пуска"

# Названия столбцов ID и типа события пока не задаём:
# сначала необходимо проверить фактическую структуру АРМИТС.


# ============================================================
# ВИЗУАЛИЗАЦИЯ
# ============================================================

PLOT_ENABLED = False

PLOT_STYLE = "dark_background"
FIGURE_SIZE = (20, 15)
XTICK_ROTATION = 45
DATE_FORMAT = "%Y-%m-%d"
WEEKDAY_INTERVAL = 1

COLOR_TEAL = "#00FFC2"
COLOR_PURPLE = "#9D4EDD"
COLOR_RED = "#FF4C4C"
COLOR_YELLOW = "#FFD700"
COLOR_GRAY = "gray"
