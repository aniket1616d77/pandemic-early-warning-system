"""Data validation, cleaning, feature engineering and label definition.

Design notes
------------
* Everything is computed **per (region, disease) series** and only from
  information available up to the row's own date, so features contain no
  look-ahead (no data leakage).
* The *label* is the only thing that looks forward (it describes what happens
  in the next ``HORIZON`` weeks). It is never used as a feature.
* Outliers: genuine outbreak spikes are the signal we want to detect, so we do
  NOT winsorize case counts. We only clip physically impossible environmental
  values and *flag* statistical outliers instead of removing them.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["date", "region", "disease", "reported_cases"]
OPTIONAL_DEFAULTS = {
    "country": "Unknown",
    "latitude": np.nan,
    "longitude": np.nan,
    "population": np.nan,
    "population_density": np.nan,
    "temperature_c": np.nan,
    "humidity_pct": np.nan,
    "rainfall_mm": np.nan,
    "data_source": "UPLOADED",
}
ENV_LIMITS = {"temperature_c": (-60.0, 60.0), "humidity_pct": (0.0, 100.0), "rainfall_mm": (0.0, 2000.0)}

# ---- Risk-label definition (documented in docs/ml_methodology.md) ---------
HORIZON = 2            # weeks ahead the label describes
BASELINE_WEEKS = 8     # trailing window used as "normal" level
MODERATE_RATIO = 1.30  # future mean >= 1.3x baseline  -> MODERATE
HIGH_RATIO = 1.80      # future mean >= 1.8x baseline  -> HIGH
MIN_CASES_FOR_RISK = 20  # tiny counts are too noisy to call MODERATE/HIGH

RISK_LABELS = {0: "LOW", 1: "MODERATE", 2: "HIGH"}

FEATURE_COLUMNS = [
    "cases", "incidence_per_100k", "lag_1", "lag_2", "lag_4",
    "roll_mean_4", "roll_mean_8", "roll_std_8",
    "growth_1w", "growth_4w", "zscore_8w", "trend_slope_4w",
    "temperature_c", "humidity_pct", "rainfall_mm",
    "temp_change_4w", "humidity_change_4w",
    "log_population", "population_density",
    "woy_sin", "woy_cos",
    "disease_Influenza-like Illness", "disease_Dengue", "disease_Acute Diarrhoeal Disease",
]


@dataclass
class ValidationReport:
    n_rows_in: int
    n_rows_out: int
    duplicates_removed: int
    invalid_dates_dropped: int
    negative_cases_dropped: int
    missing_cases_imputed: int
    env_values_clipped: int
    missing_by_column: dict
    warnings: list

    def to_dict(self) -> dict:
        return self.__dict__.copy()


# ------------------------------------------------------------------ validation
def validate_columns(df: pd.DataFrame) -> list[str]:
    """Return the list of missing required columns (empty if OK)."""
    cols = {c.strip().lower() for c in df.columns}
    return [c for c in REQUIRED_COLUMNS if c not in cols]


def _regularize_weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Re-insert missing weeks (as NaN rows) for series that are reported weekly.

    Lag/rolling features are computed by row position, so a silently absent week
    would shift every lag. Series whose median spacing is not exactly 7 days are
    left untouched.
    """
    parts = []
    for _, s in df.groupby(["region", "disease"], sort=False):
        s = s.sort_values("date")
        if len(s) >= 3 and s["date"].diff().dt.days.median() == 7:
            full = pd.date_range(s["date"].min(), s["date"].max(), freq="7D")
            if len(full) != len(s):
                static = {c: s[c].iloc[0] for c in ("region", "disease", "country", "data_source")}
                s = s.set_index("date").reindex(full)
                s.index.name = "date"
                for c, v in static.items():
                    s[c] = v
                s = s.reset_index()
        parts.append(s)
    return pd.concat(parts, ignore_index=True) if parts else df


def clean(df: pd.DataFrame, impute: bool = True) -> tuple[pd.DataFrame, ValidationReport]:
    """Validate and clean a raw surveillance table.

    Steps: normalise headers, check required columns, parse dates, drop invalid
    rows, remove duplicates, clip impossible environmental values and (when
    ``impute`` is True) fill short gaps. With ``impute=False`` only observed
    values are kept - used before storing data in the database so that nothing
    is invented. Raises ValueError if required columns are absent.
    """
    warnings: list[str] = []
    n_in = len(df)
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = validate_columns(df)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")

    for col, default in OPTIONAL_DEFAULTS.items():
        if col not in df.columns:
            df[col] = default
            warnings.append(f"Optional column '{col}' absent; filled with default.")

    missing_by_column = {c: int(v) for c, v in df.isna().sum().items() if v > 0}

    # Dates
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    bad_dates = int(df["date"].isna().sum())
    df = df.dropna(subset=["date", "region", "disease"])

    # Text normalisation
    df["region"] = df["region"].astype(str).str.strip()
    df["disease"] = df["disease"].astype(str).str.strip()

    # Numeric coercion
    for col in ["reported_cases", "population", "population_density", "latitude", "longitude",
                *ENV_LIMITS.keys()]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    neg = int((df["reported_cases"] < 0).sum())
    df = df[~(df["reported_cases"] < 0)]

    # Duplicates: keep the last record for each (date, region, disease)
    before = len(df)
    df = df.drop_duplicates(subset=["date", "region", "disease"], keep="last")
    dups = before - len(df)

    df = df.sort_values(["region", "disease", "date"]).reset_index(drop=True)

    # Impossible environmental values -> clip
    clipped = 0
    for col, (lo, hi) in ENV_LIMITS.items():
        mask = df[col].notna() & ((df[col] < lo) | (df[col] > hi))
        clipped += int(mask.sum())
        df[col] = df[col].clip(lo, hi)

    if not impute:
        n_missing = int(df["reported_cases"].isna().sum())
        df = df.dropna(subset=["reported_cases"]).reset_index(drop=True)
        df["reported_cases"] = df["reported_cases"].round().astype(int)
        df["data_source"] = df["data_source"].fillna("UPLOADED").astype(str)
        if n_missing:
            warnings.append(f"{n_missing} rows without a case count were not stored.")
        return df, ValidationReport(
            n_rows_in=n_in, n_rows_out=len(df), duplicates_removed=dups,
            invalid_dates_dropped=bad_dates, negative_cases_dropped=neg,
            missing_cases_imputed=0, env_values_clipped=clipped,
            missing_by_column=missing_by_column, warnings=warnings,
        )

    # Missing handling (per series): absent weeks are re-inserted, short gaps in
    # cases are linearly interpolated (max 2 consecutive weeks); environmental/
    # static columns are forward/back filled, then filled with the median.
    df = _regularize_weekly(df)
    grp = df.groupby(["region", "disease"], sort=False)
    n_missing_cases = int(df["reported_cases"].isna().sum())
    df["reported_cases"] = grp["reported_cases"].transform(
        lambda s: s.interpolate(limit=2, limit_direction="both")
    )
    still_missing = int(df["reported_cases"].isna().sum())
    if still_missing:
        warnings.append(f"{still_missing} case values remain missing (long gaps) and were dropped.")
    df = df.dropna(subset=["reported_cases"])
    imputed = n_missing_cases - still_missing

    for col in ["temperature_c", "humidity_pct", "rainfall_mm", "population", "population_density"]:
        df[col] = df.groupby(["region", "disease"], sort=False)[col].transform(lambda s: s.ffill().bfill())
        df[col] = df[col].fillna(df[col].median())

    df["reported_cases"] = df["reported_cases"].round().astype(int)
    df["data_source"] = df["data_source"].fillna("UPLOADED").astype(str)
    df = df.reset_index(drop=True)

    report = ValidationReport(
        n_rows_in=n_in,
        n_rows_out=len(df),
        duplicates_removed=dups,
        invalid_dates_dropped=bad_dates,
        negative_cases_dropped=neg,
        missing_cases_imputed=max(imputed, 0),
        env_values_clipped=clipped,
        missing_by_column=missing_by_column,
        warnings=warnings,
    )
    return df, report


# ------------------------------------------------------------ feature building
def _slope(window: np.ndarray) -> float:
    x = np.arange(len(window))
    return float(np.polyfit(x, window, 1)[0]) if len(window) > 1 else 0.0


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create model features. Input must already be cleaned.

    Every feature at row *t* uses data from weeks <= t only.
    """
    df = df.sort_values(["region", "disease", "date"]).reset_index(drop=True).copy()
    g = df.groupby(["region", "disease"], sort=False)

    df["cases"] = df["reported_cases"].astype(float)
    pop = df["population"].replace(0, np.nan)
    df["incidence_per_100k"] = df["cases"] / pop * 100_000

    for lag in (1, 2, 4):
        df[f"lag_{lag}"] = g["cases"].shift(lag)

    df["roll_mean_4"] = g["cases"].transform(lambda s: s.rolling(4, min_periods=2).mean())
    df["roll_mean_8"] = g["cases"].transform(lambda s: s.rolling(8, min_periods=4).mean())
    df["roll_std_8"] = g["cases"].transform(lambda s: s.rolling(8, min_periods=4).std())

    df["growth_1w"] = (df["cases"] + 1) / (df["lag_1"] + 1) - 1
    df["growth_4w"] = (df["cases"] + 1) / (df["lag_4"] + 1) - 1
    df["zscore_8w"] = (df["cases"] - df["roll_mean_8"]) / df["roll_std_8"].replace(0, np.nan)
    df["trend_slope_4w"] = g["cases"].transform(
        lambda s: s.rolling(4, min_periods=4).apply(_slope, raw=True)
    ) / (df["roll_mean_8"] + 1)

    df["temp_change_4w"] = df["temperature_c"] - g["temperature_c"].shift(4)
    df["humidity_change_4w"] = df["humidity_pct"] - g["humidity_pct"].shift(4)
    df["log_population"] = np.log1p(df["population"])

    woy = df["date"].dt.isocalendar().week.astype(float)
    df["woy_sin"] = np.sin(2 * np.pi * woy / 52.0)
    df["woy_cos"] = np.cos(2 * np.pi * woy / 52.0)

    for name in ("Influenza-like Illness", "Dengue", "Acute Diarrhoeal Disease"):
        df[f"disease_{name}"] = (df["disease"] == name).astype(float)

    df["zscore_8w"] = df["zscore_8w"].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    df["roll_std_8"] = df["roll_std_8"].fillna(0.0)
    return df


def add_risk_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Add the forward-looking risk label (0 LOW, 1 MODERATE, 2 HIGH).

    label(t) compares the mean cases over weeks t+1..t+HORIZON against the
    trailing BASELINE_WEEKS mean ending at t. Rows without a complete future
    window get NaN (they can be scored but not used for training/testing).
    """
    df = df.copy()
    g = df.groupby(["region", "disease"], sort=False)["cases"]
    future = sum(g.shift(-k) for k in range(1, HORIZON + 1)) / HORIZON
    baseline = g.transform(lambda s: s.rolling(BASELINE_WEEKS, min_periods=4).mean())
    ratio = (future + 1.0) / (baseline + 1.0)
    df["future_mean_cases"] = future
    df["future_ratio"] = ratio

    label = np.full(len(df), np.nan)
    valid = ratio.notna()
    big_enough = future >= MIN_CASES_FOR_RISK
    label[valid] = 0
    label[(valid & big_enough & (ratio >= MODERATE_RATIO)).to_numpy()] = 1
    label[(valid & big_enough & (ratio >= HIGH_RATIO)).to_numpy()] = 2
    df["risk_label"] = label
    return df


def drop_redundant_features(df: pd.DataFrame, features: list[str], corr_threshold: float = 0.98) -> list[str]:
    """Simple feature selection: remove near-constant and near-duplicate columns."""
    keep = [f for f in features if f in df.columns and df[f].nunique(dropna=True) > 1]
    corr = df[keep].corr().abs()
    upper = corr.where(np.triu(np.ones(corr.shape), k=1).astype(bool))
    drop = {c for c in upper.columns if (upper[c] > corr_threshold).any()}
    return [f for f in keep if f not in drop]


def prepare_modelling_frame(raw: pd.DataFrame) -> tuple[pd.DataFrame, ValidationReport]:
    """clean -> features -> labels. Returns the full frame and the cleaning report."""
    cleaned, report = clean(raw)
    feats = build_features(cleaned)
    labelled = add_risk_labels(feats)
    return labelled, report


def usable_rows(df: pd.DataFrame, features: list[str] = FEATURE_COLUMNS) -> pd.DataFrame:
    """Rows with a complete feature vector (history long enough)."""
    return df.dropna(subset=features)
