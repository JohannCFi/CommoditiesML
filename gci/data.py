"""Collecte des données : prix (yfinance), météo (Open-Meteo / ERA5), macro (yfinance).
Si le réseau est indisponible (ou source='synthetic'), un générateur synthétique est utilisé.
Le générateur *plante* volontairement quelques effets météo (voir `synthetic`) : il sert
uniquement à valider la plomberie du pipeline, JAMAIS à tirer des conclusions économiques.
"""
from __future__ import annotations
import datetime as dt
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.signal import lfilter
from . import config as C

CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------------- réel
def _yf_download(tickers, start, end):
    import yfinance as yf
    raw = yf.download(list(tickers), start=start, end=end, auto_adjust=False,
                      progress=False, group_by="column", threads=True)
    close = raw["Close"]
    if isinstance(close, pd.Series):
        close = close.to_frame(list(tickers)[0])
    return close.dropna(how="all")


def _get_open_meteo(params: dict, retries: int = 3) -> dict:
    """GET Open-Meteo ; sur 429 (quota par minute), attend la fenêtre suivante puis réessaie."""
    import requests
    for attempt in range(retries + 1):
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", params=params, timeout=60)
        if r.status_code != 429 or attempt == retries:
            break
        print("[data] Quota Open-Meteo atteint, nouvelle tentative dans 61 s")
        time.sleep(61)
    r.raise_for_status()
    return r.json()["daily"]


def fetch_weather(region: str, start: str, end: str) -> pd.DataFrame:
    """Météo quotidienne, avec cache CSV : seuls les jours manquants sont téléchargés."""
    f = CACHE / f"wx_{region.replace(' ', '_')}.csv"
    t0, t1 = pd.Timestamp(start), pd.Timestamp(end)
    old, dl_start = None, t0
    if f.exists():
        cached = pd.read_csv(f, index_col=0, parse_dates=True)
        if len(cached) and list(cached.columns) == C.WEATHER_VARS and cached.index[0] <= t0:
            if cached.index[-1] >= t1:
                return cached.loc[t0:t1]
            # recouvrement de 10 jours : les dernières valeurs ERA5 peuvent être révisées
            old, dl_start = cached, max(t0, cached.index[-1] - pd.Timedelta(days=10))
    lat, lon = C.REGIONS[region]
    d = _get_open_meteo(dict(latitude=lat, longitude=lon, start_date=str(dl_start.date()), end_date=end,
                             daily=",".join(C.WEATHER_VARS), timezone="UTC"))
    df = pd.DataFrame({k: d[k] for k in C.WEATHER_VARS}, index=pd.to_datetime(d["time"]))
    if old is not None:
        df = pd.concat([old.loc[old.index < dl_start], df])
    df.to_csv(f)
    return df.loc[t0:t1]


def fetch_real(commodities: dict) -> dict:
    tick2name = {v["ticker"]: k for k, v in commodities.items()}
    end = dt.date.today()
    px = _yf_download(list(tick2name) + list(C.MACRO.values()), C.START, str(end + dt.timedelta(days=1)))
    if px.empty or len(px) < 1000:
        raise RuntimeError("Téléchargement Yahoo Finance insuffisant")
    prices = px[[t for t in tick2name if t in px]].rename(columns=tick2name)
    macro = px[[t for t in C.MACRO.values() if t in px]].rename(columns={v: k for k, v in C.MACRO.items()})
    regions = sorted({r for v in commodities.values() for r in v["regions"]})
    wend = str(end - dt.timedelta(days=6))          # l'archive ERA5 a ~5 jours de retard
    weather = {r: fetch_weather(r, C.START, wend) for r in regions}
    return dict(prices=prices, macro=macro, weather=weather,
                meta=dict(source="real", note="Yahoo Finance (futures continus) + Open-Meteo ERA5"))


# ------------------------------------------------------------------------ synthétique
def _ar1(n, phi, rng):
    return lfilter([np.sqrt(1 - phi ** 2)], [1, -phi], rng.standard_normal(n))


def synthetic(commodities: dict, seed: int = 7) -> dict:
    """Données synthétiques avec effets météo plantés :
      - Corn/Wheat/Soybeans : sécheresse (latent persistant) -> hausse, surtout mai-août
      - Natural Gas : froid dans le Nord-Est -> hausse, surtout nov-mars
      - WTI : tempêtes dans le Golfe (août-octobre) -> hausse
      - Brent, Copper : AUCUN effet météo (groupes de contrôle : résultat nul attendu)
    """
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(dt.date.today())
    cal = pd.date_range(C.START, end, freq="D")
    bd = pd.bdate_range(C.START, end)
    n = len(cal)
    doy, month = cal.dayofyear.values, cal.month.values

    weather, dry_lat, tz_lat, storm_lat = {}, {}, {}, {}
    for reg, (lat, _) in C.REGIONS.items():
        sgn = 1 if lat >= 0 else -1
        season = np.cos(2 * np.pi * (doy - 200) / 365.25) * sgn
        tz = _ar1(n, 0.8, rng)
        temp = 14 + 12 * season * (1.0 if abs(lat) > 20 else 0.3) + 3 * tz
        dry = _ar1(n, 0.985, rng)
        wet_p = np.clip(0.30 - 0.15 * dry, 0.03, 0.85)
        precip = (rng.random(n) < wet_p) * rng.exponential(6.0, n)
        events = ((rng.random(n) < 0.012) & np.isin(month, [8, 9, 10])) * rng.exponential(1.0, n)
        storm = lfilter([1.0], [1, -0.7], events)
        wind = 8 - 2 * season + 1.5 * rng.standard_normal(n) + 8 * storm
        weather[reg] = pd.DataFrame(
            dict(temperature_2m_mean=temp, precipitation_sum=precip, wind_speed_10m_max=np.clip(wind, 0, None)),
            index=cal)
        dry_lat[reg], tz_lat[reg], storm_lat[reg] = pd.Series(dry, cal), pd.Series(tz, cal), pd.Series(storm, cal)

    nb = len(bd)
    # macro
    dxy_r = 0.005 * _ar1(nb, 0.05, rng)
    spx_r = 0.0004 + 0.010 * rng.standard_normal(nb)
    macro = pd.DataFrame(dict(
        DXY=90 * np.exp(np.cumsum(dxy_r)),
        US10Y=np.clip(2.5 + 1.2 * _ar1(nb, 0.998, rng), 0.3, 6),
        SPX=1200 * np.exp(np.cumsum(spx_r)),
        VIX=18 * np.exp(0.3 * _ar1(nb, 0.97, rng))), index=bd)

    start_px = {"WTI Crude": 80, "Brent Crude": 85, "Natural Gas (HH)": 4.5, "Wheat": 650,
                "Corn": 480, "Soybeans": 1200, "Copper": 3.5}
    dxy_beta = {"WTI Crude": -0.25, "Brent Crude": -0.25, "Copper": -0.35,
                "Wheat": -0.10, "Corn": -0.10, "Soybeans": -0.10, "Natural Gas (HH)": 0.0}
    gm = np.isin(bd.month, [5, 6, 7, 8]).astype(float) * 0.8 + 0.2
    wm = np.isin(bd.month, [11, 12, 1, 2, 3]).astype(float) * 0.8 + 0.2
    lag3 = lambda s: s.reindex(bd).ffill().shift(3).fillna(0).values
    k = 0.0020

    prices = {}
    for name, v in commodities.items():
        vol = 0.014 * np.exp(0.4 * _ar1(nb, 0.98, rng))
        eps = rng.standard_normal(nb) * vol
        r = eps + dxy_beta.get(name, 0) * dxy_r
        if name in ("Corn", "Wheat", "Soybeans"):
            r += k * gm * lag3(dry_lat[v["regions"][0]])
        elif name == "Natural Gas (HH)":
            r += k * 1.3 * wm * lag3(tz_lat["US Northeast"]) * -1
        elif name == "WTI Crude":
            r += 0.004 * lag3(storm_lat["Gulf of Mexico"])
        r = lfilter([1.0], [1, -0.03], r)               # léger momentum
        prices[name] = start_px[name] * np.exp(np.cumsum(r))
    return dict(prices=pd.DataFrame(prices, index=bd), macro=macro, weather=weather,
                meta=dict(source="synthetic", note="Données SYNTHÉTIQUES avec effets météo plantés (démo de plomberie)"))


def load_data(source: str = "auto", commodities: dict | None = None) -> dict:
    commodities = commodities or C.COMMODITIES
    if source == "synthetic":
        return synthetic(commodities)
    try:
        return fetch_real(commodities)
    except Exception as e:                                   # noqa: BLE001
        if source == "real":
            raise
        print(f"[data] Données réelles indisponibles ({type(e).__name__}: {e}) -> fallback synthétique")
        d = synthetic(commodities)
        d["meta"]["fallback_reason"] = f"{type(e).__name__}: {e}"
        return d
