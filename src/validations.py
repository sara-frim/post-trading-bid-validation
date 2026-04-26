from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import pandas as pd

from site_config.models.sites.bess import BessSiteResponse, BessSiteSpecificOutput
from site_config.models.availability import SiteAvailabilityStepsResponse

# ── Price bounds ──────────────────────────────────────────────────────────────

WIDE_PRICE_PRODUCTS = {
    "day_ahead_spot_buy",
    "day_ahead_spot_sell",
    "day_ahead_spot_buy_boost",
    "day_ahead_spot_sell_boost",
    "intraday_buy",
    "intraday_sell",
}
PRICE_MIN_WIDE = -10_000.0
PRICE_MIN_NARROW = 0.0
PRICE_MAX = 10_000.0

# ── Product groupings ─────────────────────────────────────────────────────────

UP_PRODUCTS = {
    "day_ahead_spot_sell",
    "day_ahead_spot_sell_boost",
    "intraday_sell",
    "fcrn",
    "fcrd_up",
    "mfrr_energy_up",
    "mfrr_capacity_up",
    "ffr",
}
DOWN_PRODUCTS = {
    "day_ahead_spot_buy",
    "day_ahead_spot_buy_boost",
    "intraday_buy",
    "fcrn",
    "fcrd_down",
    "mfrr_energy_down",
    "mfrr_capacity_down",
}

# Products with pre-qualification limits: maps optimization_product_type -> (min_field, max_field)
PRE_QUAL_LIMITS: dict[str, tuple[str, str]] = {
    "fcrd_down": ("min_pre_qual_fcrd_down_power", "max_pre_qual_fcrd_down_power"),
    "fcrd_up": ("min_pre_qual_fcrd_up_power", "max_pre_qual_fcrd_up_power"),
    "fcrn": ("min_pre_qual_fcrn_power", "max_pre_qual_fcrn_power"),
    "mfrr_capacity_down": ("min_pre_qual_mfrr_down_power", "max_pre_qual_mfrr_down_power"),
    "mfrr_capacity_up": ("min_pre_qual_mfrr_up_power", "max_pre_qual_mfrr_up_power"),
    "ffr": ("min_pre_qual_ffr_power", "max_pre_qual_ffr_power"),
}

FCRD_ENDURANCE_HOURS = 1.0 / 3.0  # FCR-D must sustain for 20 minutes


# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class ValidationResult:
    name: str
    passed: bool
    message: str
    failing_rows: pd.DataFrame = field(default_factory=pd.DataFrame)


# ── Helpers ───────────────────────────────────────────────────────────────────


def _endurance(product: str) -> float:
    return FCRD_ENDURANCE_HOURS if "fcrd" in product else 1.0


def _scale(time_span_seconds: float) -> float:
    return 0.25 if time_span_seconds == 900 else 1.0


def _ok(name: str) -> ValidationResult:
    return ValidationResult(name=name, passed=True, message="OK")


# ── Individual checks ─────────────────────────────────────────────────────────


def check_bid_prices(df: pd.DataFrame) -> ValidationResult:
    name = (
        f"Bid price within bounds"
        f" (day_ahead_spot/intraday: [{PRICE_MIN_WIDE:.0f}, {PRICE_MAX:.0f}],"
        f" others: [{PRICE_MIN_NARROW:.0f}, {PRICE_MAX:.0f}])"
    )
    is_wide = df["optimization_product_type"].isin(WIDE_PRICE_PRODUCTS)
    failing = pd.concat([
        df[is_wide & ((df["bid_price"] < PRICE_MIN_WIDE) | (df["bid_price"] > PRICE_MAX))],
        df[~is_wide & ((df["bid_price"] < PRICE_MIN_NARROW) | (df["bid_price"] > PRICE_MAX))],
    ])
    if failing.empty:
        return _ok(name)
    return ValidationResult(name=name, passed=False, message=f"{len(failing)} rows outside price bounds", failing_rows=failing)


def check_pre_qual_volume(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
) -> ValidationResult:
    name = "Pre-qualification volume (FCR-N, FCR-D, mFRR CM, FFR per site/product/hour within pre-qual limits)"
    rows = df[df["optimization_product_type"].isin(PRE_QUAL_LIMITS)].copy()
    if rows.empty:
        return _ok(name)

    failing_parts: list[pd.DataFrame] = []
    for (site_id, product, start_time), group in rows.groupby(["site_id", "optimization_product_type", "start_time"]):
        site = sites.get(site_id)
        if site is None:
            continue
        bess = site.bess_specific
        min_f, max_f = PRE_QUAL_LIMITS[product]
        min_lim: float = getattr(bess, min_f)
        max_lim: float = getattr(bess, max_f)
        total = group["volume"].sum()
        if total < min_lim or total > max_lim:
            annotated = group.copy()
            annotated["_total_volume_mw"] = total
            annotated["_min_limit_mw"] = min_lim
            annotated["_max_limit_mw"] = max_lim
            failing_parts.append(annotated)

    if not failing_parts:
        return _ok(name)
    failing = pd.concat(failing_parts)
    return ValidationResult(name=name, passed=False, message=f"{len(failing)} rows outside pre-qual limits", failing_rows=failing)


def check_hour_availability(
    df: pd.DataFrame,
    availability_by_site: dict[str, SiteAvailabilityStepsResponse],
) -> ValidationResult:
    name = "Hour availability (no accepted bids in hours excluded from optimization)"
    failing_parts: list[pd.DataFrame] = []

    for site_id, site_df in df.groupby("site_id"):
        avail = availability_by_site.get(site_id)
        if avail is None:
            continue
        excluded = {step.start_time for step in avail.steps if step.max_charge == 0 and step.max_discharge == 0}
        if not excluded:
            continue
        mask = site_df["start_time"].isin(excluded)
        if mask.any():
            failing_parts.append(site_df[mask])

    if not failing_parts:
        return _ok(name)
    failing = pd.concat(failing_parts)
    return ValidationResult(name=name, passed=False, message=f"{len(failing)} bids in excluded hours", failing_rows=failing)


def check_discharge_power_limits(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
) -> ValidationResult:
    name = "Discharge power limits (total up-activation volume per hour ≤ min(max_installed_discharge, IED production))"
    return _check_power_limit(
        df=df[df["optimization_product_type"].isin(UP_PRODUCTS)],
        sites=sites,
        get_limit=lambda b: min(b.max_installed_discharge_power, b.ied_limitation_production),
        name=name,
        limit_col="_discharge_limit_mw",
    )


def check_charge_power_limits(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
) -> ValidationResult:
    name = "Charge power limits (total down-activation volume per hour ≤ min(max_installed_charge, IED consumption))"
    return _check_power_limit(
        df=df[df["optimization_product_type"].isin(DOWN_PRODUCTS)],
        sites=sites,
        get_limit=lambda b: min(b.max_installed_charge_power, b.ied_limitation_consumption),
        name=name,
        limit_col="_charge_limit_mw",
    )


def _check_power_limit(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
    get_limit: Callable[[BessSiteSpecificOutput], float],
    name: str,
    limit_col: str,
) -> ValidationResult:
    if df.empty:
        return _ok(name)
    failing_parts: list[pd.DataFrame] = []
    for (site_id, start_time), group in df.groupby(["site_id", "start_time"]):
        site = sites.get(site_id)
        if site is None:
            continue
        limit = get_limit(site.bess_specific)
        total = group["volume"].sum()
        if total > limit:
            annotated = group.copy()
            annotated["_total_volume_mw"] = total
            annotated[limit_col] = limit
            failing_parts.append(annotated)

    if not failing_parts:
        return _ok(name)
    failing = pd.concat(failing_parts)
    return ValidationResult(name=name, passed=False, message=f"{len(failing)} rows exceeding limit", failing_rows=failing)


def _check_grid_limit(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
    products: set[str],
    get_limit: Callable[[BessSiteSpecificOutput], Optional[float]],
    apply_endurance: bool,
    apply_scaling: bool,
    name: str,
) -> ValidationResult:
    rows = df[df["optimization_product_type"].isin(products)].copy()
    if rows.empty:
        return _ok(name)

    rows["_contribution"] = rows.apply(
        lambda r: r["volume"]
        * (_endurance(r["optimization_product_type"]) if apply_endurance else 1.0)
        * (_scale(r.get("time_span", 3600)) if apply_scaling else 1.0),
        axis=1,
    )

    failing_parts: list[pd.DataFrame] = []
    for (site_id, start_time), group in rows.groupby(["site_id", "start_time"]):
        site = sites.get(site_id)
        if site is None:
            continue
        limit = get_limit(site.bess_specific)
        if limit is None:
            continue
        total = group["_contribution"].sum()
        if total > limit:
            annotated = group.copy()
            annotated["_total"] = total
            annotated["_limit"] = limit
            failing_parts.append(annotated)

    if not failing_parts:
        return _ok(name)
    failing = pd.concat(failing_parts)
    return ValidationResult(name=name, passed=False, message=f"{len(failing)} rows exceeding grid limit", failing_rows=failing)


def check_grid_consumption_hourly(df: pd.DataFrame, sites: dict[str, BessSiteResponse]) -> ValidationResult:
    def get_limit(b: BessSiteSpecificOutput) -> Optional[float]:
        return (b.grid_subscription.consumption.hourly.prime + b.grid_subscription.consumption.hourly.conditional) if b.grid_subscription else None

    return _check_grid_limit(df, sites, DOWN_PRODUCTS, get_limit, apply_endurance=True, apply_scaling=True, name="Grid consumption hourly limit")


def check_grid_consumption_instantaneous(df: pd.DataFrame, sites: dict[str, BessSiteResponse]) -> ValidationResult:
    def get_limit(b: BessSiteSpecificOutput) -> Optional[float]:
        return (b.grid_subscription.consumption.instantaneous.prime + b.grid_subscription.consumption.instantaneous.conditional) if b.grid_subscription else None

    return _check_grid_limit(df, sites, DOWN_PRODUCTS, get_limit, apply_endurance=False, apply_scaling=False, name="Grid consumption instantaneous limit")


def check_grid_production_hourly(df: pd.DataFrame, sites: dict[str, BessSiteResponse]) -> ValidationResult:
    def get_limit(b: BessSiteSpecificOutput) -> Optional[float]:
        return (b.grid_subscription.production.hourly.prime + b.grid_subscription.production.hourly.conditional) if b.grid_subscription else None

    return _check_grid_limit(df, sites, UP_PRODUCTS, get_limit, apply_endurance=True, apply_scaling=True, name="Grid production hourly limit")


def check_grid_production_instantaneous(df: pd.DataFrame, sites: dict[str, BessSiteResponse]) -> ValidationResult:
    def get_limit(b: BessSiteSpecificOutput) -> Optional[float]:
        return (b.grid_subscription.production.instantaneous.prime + b.grid_subscription.production.instantaneous.conditional) if b.grid_subscription else None

    return _check_grid_limit(df, sites, UP_PRODUCTS, get_limit, apply_endurance=False, apply_scaling=False, name="Grid production instantaneous limit")


# ── Entry point ───────────────────────────────────────────────────────────────


def run_all(
    df: pd.DataFrame,
    sites: dict[str, BessSiteResponse],
    availability_by_site: dict[str, SiteAvailabilityStepsResponse],
) -> list[ValidationResult]:
    return [
        check_bid_prices(df),
        check_pre_qual_volume(df, sites),
        check_hour_availability(df, availability_by_site),
        check_discharge_power_limits(df, sites),
        check_charge_power_limits(df, sites),
        check_grid_consumption_hourly(df, sites),
        check_grid_consumption_instantaneous(df, sites),
        check_grid_production_hourly(df, sites),
        check_grid_production_instantaneous(df, sites),
    ]
