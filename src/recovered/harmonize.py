"""Recovered from master_final_r4.py. No project I/O at import."""
import pandas as pd
import numpy as np

def period(year):

    if pd.isna(year):
        return "UNKNOWN"

    year = int(year)

    if year <= 2009:
        return "2004_2009"

    if year <= 2012:
        return "2010_2012"

    if year <= 2016:
        return "2013_2016"

    if year <= 2020:
        return "2017_2020"

    if year <= 2025:
        return "2021_2025"

    return "OUTSIDE_SCOPE"


def normalize_sex(value):

    if pd.isna(value):
        return "UNKNOWN"

    value = str(value).strip().upper()

    if value in {"F", "FEMALE"}:
        return "F"

    if value in {"M", "MALE"}:
        return "M"

    return "UNKNOWN"


def normalize_country(value):

    if pd.isna(value):
        return "UNKNOWN"

    value = str(value).strip().upper()

    if value in {
        "", "NA", "NAN", "NONE", "NULL",
        "UNK", "UNKNOWN", "XX"
    }:
        return "UNKNOWN"

    if value in {
        "US", "USA", "UNITED STATES",
        "UNITED STATES OF AMERICA"
    }:
        return "US"

    return "NON_US"


def age_years(age, unit):

    if pd.isna(age) or pd.isna(unit):
        return np.nan

    try:
        age = float(age)
    except (TypeError, ValueError):
        return np.nan

    unit = str(unit).strip().upper()

    factors = {
        "YR": 1.0,
        "MON": 1 / 12,
        "WK": 7 / 365.25,
        "DY": 1 / 365.25,
        "HR": 1 / (24 * 365.25),
        "DEC": 10.0
    }

    if unit not in factors:
        return np.nan

    value = age * factors[unit]

    if not np.isfinite(value):
        return np.nan

    if value < 0 or value > 120:
        return np.nan

    return value


def age_group(value):

    if pd.isna(value):
        return "UNKNOWN"

    if value < 18:
        return "LT18"

    if value < 45:
        return "18_44"

    if value < 65:
        return "45_64"

    if value < 80:
        return "65_79"

    return "80_PLUS"
