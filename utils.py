import pandas as pd
import re


def detect_format_and_parse(series):
    """Определяет формат дат по столбцу и парсит его."""
    sample = series.dropna().iloc[0] if not series.dropna().empty else None
    if sample is None:
        return series

    sample = str(sample).strip()

    if re.match(r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}', sample):
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                return pd.to_datetime(series, format=fmt, errors='coerce').dt.tz_localize(None)
            except Exception:
                continue
        return pd.to_datetime(series, dayfirst=False, errors='coerce').dt.tz_localize(None)

    date_parts = re.split(r'[./-]', sample.split()[0])
    if len(date_parts) >= 2:
        try:
            first_part = int(date_parts[0])
            second_part = int(date_parts[1])
        except ValueError:
            return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)

        if first_part > 12:
            try:
                return pd.to_datetime(series, format='%d.%m.%Y %H:%M:%S',
                                      errors='coerce').dt.tz_localize(None)
            except Exception:
                return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)

        if second_part > 12:
            try:
                return pd.to_datetime(series, format='%m/%d/%Y %H:%M:%S',
                                      errors='coerce').dt.tz_localize(None)
            except Exception:
                return pd.to_datetime(series, dayfirst=False, errors='coerce').dt.tz_localize(None)

    return pd.to_datetime(series, dayfirst=True, errors='coerce').dt.tz_localize(None)


def has_time_overlaps(df, col_stop, col_start):
    """Возвращает список пар индексов с наложениями."""
    overlaps = []
    for i in range(1, len(df)):
        prev_end = df.loc[i - 1, col_start]
        curr_start = df.loc[i, col_stop]
        if pd.notna(prev_end) and pd.notna(curr_start) and prev_end > curr_start:
            overlaps.append((i - 1, i))
    return overlaps
