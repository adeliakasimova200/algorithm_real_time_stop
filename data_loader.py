import pandas as pd

from config import (
    BASE_DATA_DIR, TELEMETRY_MANUFACTURER, OPERATOR_MANUFACTURER,
    FREQ_COL, LOAD_COL, CURRENT_COL, CURRENT_FALLBACK_COL, PRESSURE_COL,
    OP_STOP_COL, OP_START_COL, OP_TYPE_COL, OP_TYPE_FALLBACK_COL,
)
from utils import detect_format_and_parse


def _pick_col(df, primary, fallback=None):
    if primary in df.columns:
        return primary
    if fallback and fallback in df.columns:
        return fallback
    return None


def load_telemetry(well_id, manufacturer=TELEMETRY_MANUFACTURER):
    """Загружает телеметрию в широкий DataFrame.

    Возвращает (df_wide, available_columns).
    """
    base_dir = BASE_DATA_DIR / manufacturer / str(well_id)
    united_file = base_dir / f'united_{well_id}.csv'

    df = pd.read_csv(united_file)
    df['dt'] = pd.to_datetime(df['dt']).dt.tz_localize(None)

    df_wide = (
        df.pivot_table(index='dt', columns='alias', values='value', aggfunc='first')
          .sort_index()
    )

    for col in (FREQ_COL, LOAD_COL, CURRENT_COL, CURRENT_FALLBACK_COL, PRESSURE_COL):
        if col in df_wide.columns:
            df_wide[col] = df_wide[col].clip(lower=0)

    return df_wide


def load_operator(well_id, manufacturer=OPERATOR_MANUFACTURER):
    """Загружает записи оператора.

    Возвращает (df_ops, col_stop, col_start, col_type).
    """
    base_dir = BASE_DATA_DIR / manufacturer / str(well_id)
    operator_file = base_dir / 'Простои.csv'

    try:
        df_ops = pd.read_csv(operator_file, sep=';', engine='python', on_bad_lines='warn')
    except Exception:
        try:
            df_ops = pd.read_csv(operator_file, sep=',', engine='python', on_bad_lines='warn')
        except Exception:
            df_ops = pd.read_csv(operator_file, sep=None, engine='python', on_bad_lines='warn')

    df_ops[OP_STOP_COL] = detect_format_and_parse(df_ops[OP_STOP_COL])
    df_ops[OP_START_COL] = detect_format_and_parse(df_ops[OP_START_COL])

    df_ops = (
        df_ops.dropna(subset=[OP_STOP_COL])
              .sort_values(OP_STOP_COL)
              .reset_index(drop=True)
    )

    col_type = _pick_col(df_ops, OP_TYPE_COL, OP_TYPE_FALLBACK_COL)
    if col_type is None:
        df_ops['__type__'] = 'unknown'
        col_type = '__type__'

    df_ops['__id__'] = df_ops.index

    return df_ops, OP_STOP_COL, OP_START_COL, col_type
