"""Generate the offline SYNTHETIC demonstration dataset.

IMPORTANT: Everything produced here is simulated. It is NOT real surveillance
data and must never be presented as such. Every row carries
``data_source = "SYNTHETIC_DEMO"`` so the provenance travels with the data
through the database, the API and the dashboard.

Real data can be loaded through the dataset-upload feature (CSV with the same
columns); the pipeline does not care where the rows come from.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "sample_data"

# Region metadata is approximate and used only to give the simulation realistic
# scale/climate differences. Populations are rounded, illustrative values.
REGIONS = [
    # name, country, latitude, longitude, population, density (per km2), mean temp C, temp amplitude, mean humidity
    ("Rajasthan - Jaipur", "India", 26.91, 75.79, 3_900_000, 598, 25.5, 9.0, 48),
    ("Maharashtra - Mumbai", "India", 19.08, 72.88, 12_400_000, 20_000, 27.5, 3.5, 72),
    ("Delhi NCT", "India", 28.61, 77.21, 16_800_000, 11_300, 25.0, 11.0, 58),
    ("Karnataka - Bengaluru", "India", 12.97, 77.59, 8_400_000, 4_380, 24.0, 3.0, 66),
    ("Tamil Nadu - Chennai", "India", 13.08, 80.27, 7_100_000, 26_900, 29.0, 4.0, 74),
    ("West Bengal - Kolkata", "India", 22.57, 88.36, 4_500_000, 24_250, 27.0, 6.5, 76),
    ("Uttar Pradesh - Lucknow", "India", 26.85, 80.95, 3_400_000, 1_815, 25.5, 9.5, 60),
    ("Gujarat - Ahmedabad", "India", 23.02, 72.57, 5_600_000, 12_000, 27.0, 7.0, 52),
    ("Kerala - Kochi", "India", 9.93, 76.27, 2_100_000, 6_800, 28.0, 2.0, 80),
    ("Assam - Guwahati", "India", 26.14, 91.74, 1_100_000, 5_100, 24.5, 6.0, 78),
    ("Punjab - Ludhiana", "India", 30.90, 75.86, 1_800_000, 978, 24.0, 11.0, 55),
    ("Telangana - Hyderabad", "India", 17.38, 78.48, 6_900_000, 18_480, 26.5, 4.5, 60),
]

# name, category, baseline incidence per 100k per week, seasonal peak week-of-year,
# seasonal strength, temperature sensitivity (per degree C above mean)
DISEASES = [
    ("Influenza-like Illness", "Respiratory", 6.0, 3, 0.55, -0.02),
    ("Dengue", "Vector-borne", 1.2, 38, 0.80, 0.05),
    ("Acute Diarrhoeal Disease", "Water-borne", 8.0, 28, 0.35, 0.03),
]

START = pd.Timestamp("2022-01-03")  # a Monday
N_WEEKS = 156

# Scripted demo scenarios: (region, disease) -> (wave centre in weeks from start, width, height).
# The centres lie just AFTER the last simulated week, so only the rising flank is visible and the
# dashboard has a few series in a MODERATE/HIGH state to demonstrate alerts. Deterministic
# (no random numbers) so it does not change the rest of the simulated data. Still SIMULATED.
DEMO_SCENARIOS = {
    ("Delhi NCT", "Influenza-like Illness"): (N_WEEKS + 1, 2.0, 4.5),
    ("Assam - Guwahati", "Dengue"): (N_WEEKS + 1, 2.2, 4.0),
}


def generate(seed: int = 42, n_weeks: int = N_WEEKS) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(START, periods=n_weeks, freq="W-MON")
    woy = dates.isocalendar().week.to_numpy().astype(float)
    rows = []

    for r_idx, (region, country, lat, lon, pop, dens, t_mean, t_amp, h_mean) in enumerate(REGIONS):
        # Weather: sinusoidal seasonality (peak around week 22-26) + noise.
        temp = t_mean + t_amp * np.sin(2 * np.pi * (woy - 14) / 52) + rng.normal(0, 1.0, n_weeks)
        monsoon = np.exp(-0.5 * ((woy - 32) / 6.0) ** 2)  # monsoon bump
        humidity = np.clip(h_mean - 8 + 22 * monsoon + rng.normal(0, 3.0, n_weeks), 20, 98)
        rainfall = np.clip(rng.gamma(1.5, 4.0, n_weeks) + 90 * monsoon * rng.random(n_weeks), 0, None)

        for d_idx, (disease, _cat, base, peak_week, strength, temp_sens) in enumerate(DISEASES):
            seasonal = 1 + strength * np.cos(2 * np.pi * (woy - peak_week) / 52)
            temp_effect = np.exp(temp_sens * (temp - t_mean))
            density_effect = (dens / 5_000) ** 0.1
            lam_per_100k = base * seasonal * temp_effect * density_effect
            expected = lam_per_100k * pop / 100_000

            # Injected outbreak waves: a few per region-disease, Gaussian-shaped
            # in log-space so growth precedes the peak (this is what the model
            # is supposed to pick up on).
            wave = np.ones(n_weeks)
            n_waves = rng.integers(1, 3)
            for _ in range(n_waves):
                if rng.random() < 0.55:
                    centre = rng.integers(20, n_weeks - 6)
                    width = rng.uniform(2.5, 5.0)
                    height = rng.uniform(1.2, 3.2)
                    wave += height * np.exp(-0.5 * ((np.arange(n_weeks) - centre) / width) ** 2)
            scenario = DEMO_SCENARIOS.get((region, disease))
            if scenario and n_weeks == N_WEEKS:
                centre, width, height = scenario
                wave += height * np.exp(-0.5 * ((np.arange(n_weeks) - centre) / width) ** 2)
            expected = expected * wave

            # Overdispersed counts (negative binomial) mimic reporting noise.
            k = 25.0
            p = k / (k + expected)
            cases = rng.negative_binomial(k, p)
            # Occasional reporting gaps -> exercise missing-value handling.
            missing_mask = rng.random(n_weeks) < 0.01

            for w in range(n_weeks):
                rows.append(
                    {
                        "date": dates[w].strftime("%Y-%m-%d"),
                        "region": region,
                        "country": country,
                        "latitude": lat,
                        "longitude": lon,
                        "disease": disease,
                        "reported_cases": np.nan if missing_mask[w] else int(cases[w]),
                        "population": pop,
                        "population_density": dens,
                        "temperature_c": round(float(temp[w]), 2),
                        "humidity_pct": round(float(humidity[w]), 2),
                        "rainfall_mm": round(float(rainfall[w]), 2),
                        "data_source": "SYNTHETIC_DEMO",
                    }
                )
    df = pd.DataFrame(rows)
    return df.sort_values(["region", "disease", "date"]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--weeks", type=int, default=N_WEEKS)
    ap.add_argument("--out", type=Path, default=SAMPLE_DIR / "synthetic_surveillance_sample.csv")
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df = generate(args.seed, args.weeks)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df):,} rows -> {args.out}")
    print("NOTE: synthetic demonstration data, not real surveillance data.")


if __name__ == "__main__":
    main()
