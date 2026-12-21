"""DEPTH Taste DNA v1.5 — product-level recommendation engine.

Design rules (from the SF-002 handover):
- Judge individual products, never brands unconditionally.
- Classify into CORE / NEAR / DISCOVERY. DISCOVERY must combine
  surprise (different brand/country/era/category) with a strong
  partial match; a merely low score is not a discovery.
- A recommendation score is NOT a purchase probability.
- Unverified products are never publishable. Price/stock/image
  rights are gated separately from editorial discovery.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

BASE = Path(__file__).parent

AXES = [
    "functional_beauty",
    "retro_future",
    "utility_detail",
    "alternative_model",
    "outdoor_city",
    "design_twist",
    "color_character",
    "relaxed_volume",
    "archive_story",
    "low_logo",
]

AXIS_LABELS = {
    "functional_beauty": "Functional Beauty",
    "retro_future": "Retro-Future",
    "utility_detail": "Utility Detail",
    "alternative_model": "Alternative Model",
    "outdoor_city": "Outdoor × City",
    "design_twist": "Design Twist",
    "color_character": "Color Character",
    "relaxed_volume": "Relaxed Volume",
    "archive_story": "Archive / Story",
    "low_logo": "Low-Logo Character",
}

# Provisional editorial weights. Change only with data + owner review;
# never auto-rewrite from low-volume logs.
DEFAULT_WEIGHTS = {axis: 1.0 for axis in AXES}
DEFAULT_WEIGHTS.update(
    {
        "functional_beauty": 1.2,
        "alternative_model": 1.2,
        "utility_detail": 1.1,
        "low_logo": 1.1,
    }
)

PRODUCT_FIELDS = [
    "product_id", "brand", "line", "model_name", "model_code",
    "category", "country", "era", "season", "color", "material",
    "silhouette", "functionality",
    *[f"dna_{axis}" for axis in AXES],
    "why_this", "why_this_ja", "condition_type", "image_url", "image_rights",
    "retailer", "product_url", "price", "currency", "shipping",
    "duties_estimate", "stock", "sizes", "condition_note",
    "affiliate_url", "fetched_at", "verification_status", "source",
]

# Statuses that may be shown to visitors. Everything else is research-only.
PUBLISHABLE_STATUSES = {"verified_model", "verified_listing"}
# Image rights values that allow displaying image_url.
DISPLAYABLE_IMAGE_RIGHTS = {"affiliate_feed", "retailer_permission", "own_photo", "licensed"}


@dataclass
class Product:
    raw: dict

    def __getattr__(self, name):
        # Guard against recursion during unpickling (Streamlit cache),
        # when __dict__ does not yet contain "raw".
        if name == "raw" or name.startswith("__"):
            raise AttributeError(name)
        try:
            return self.__dict__["raw"][name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    @property
    def dna(self) -> dict[str, float]:
        out = {}
        for axis in AXES:
            value = (self.raw.get(f"dna_{axis}") or "").strip()
            out[axis] = float(value) if value else 0.0
        return out

    @property
    def publishable(self) -> bool:
        return (
            (self.raw.get("verification_status") or "").strip() in PUBLISHABLE_STATUSES
            and bool((self.raw.get("model_name") or "").strip())
            and bool((self.raw.get("brand") or "").strip())
            and bool((self.raw.get("product_url") or "").strip())
            and bool((self.raw.get("fetched_at") or "").strip())
            and bool((self.raw.get("source") or "").strip())
        )

    @property
    def image_displayable(self) -> bool:
        return bool((self.raw.get("image_url") or "").strip()) and (
            (self.raw.get("image_rights") or "").strip() in DISPLAYABLE_IMAGE_RIGHTS
        )

    @property
    def price_displayable(self) -> bool:
        # Prices render only for verified *listings* (stock/terms checked),
        # never for model-level editorial entries, and never without a
        # currency and fetch timestamp.
        return (
            (self.raw.get("verification_status") or "").strip() == "verified_listing"
            and bool((self.raw.get("price") or "").strip())
            and bool((self.raw.get("currency") or "").strip())
            and bool((self.raw.get("fetched_at") or "").strip())
        )


def load_products(path: Path | None = None) -> list[Product]:
    path = path or (BASE / "products.csv")
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [Product(row) for row in csv.DictReader(f)]


def validate_catalog(products: list[Product]) -> list[str]:
    """Return human-readable catalog problems (empty list = clean)."""
    problems: list[str] = []
    seen: set[str] = set()
    for p in products:
        pid = (p.raw.get("product_id") or "").strip()
        if not pid:
            problems.append("product_id missing")
            continue
        if pid in seen:
            problems.append(f"{pid}: duplicate product_id")
        seen.add(pid)
        for axis, value in p.dna.items():
            if not 0 <= value <= 100:
                problems.append(f"{pid}: dna_{axis}={value} outside 0-100")
        if (p.raw.get("image_url") or "").strip() and not p.image_displayable:
            problems.append(f"{pid}: image_url set but image_rights not displayable")
        if (p.raw.get("price") or "").strip() and not (
            (p.raw.get("currency") or "").strip()
            and (p.raw.get("fetched_at") or "").strip()
        ):
            problems.append(f"{pid}: price set without currency/fetched_at")
        status = (p.raw.get("verification_status") or "").strip()
        if status in PUBLISHABLE_STATUSES and not p.publishable:
            problems.append(f"{pid}: status {status} but missing required fields")
    return problems


def _match_score(profile: dict, dna: dict, weights: dict) -> float:
    """100 minus weighted RMS distance across axes.

    Cosine similarity saturates near 100 for all-positive taste
    vectors, so distance is used: it separates CORE from NEAR.
    """
    total = sum(weights[x] for x in AXES)
    rms = math.sqrt(
        sum(weights[x] * (profile.get(x, 0) - dna[x]) ** 2 for x in AXES) / total
    )
    return round(max(0.0, 100.0 - rms), 1)


@dataclass
class Scored:
    product: Product
    score: float                 # 0-100 editorial match, not purchase probability
    classification: str          # CORE / NEAR / DISCOVERY / OUT
    top_axes: list[str] = field(default_factory=list)
    surprise: float = 0.0        # 0-100 distance from the seed context
    why: str = ""


def classify(score: float, surprise: float, peak_axis: float,
             design_twist: float = 0) -> str:
    """CORE: strong overall match. NEAR: matches with a new element.
    DISCOVERY: unexpected context or form, but at least one axis hits
    hard and the overall match is still real. OUT: everything else
    (including merely-low scores — low is not a discovery)."""
    unexpected = surprise >= 45 or design_twist >= 88
    if score >= 85 and not (unexpected and score < 88):
        return "CORE"
    if unexpected and peak_axis >= 90 and 68 <= score < 88:
        return "DISCOVERY"
    if score >= 76:
        return "NEAR"
    if unexpected and peak_axis >= 92 and score >= 68:
        return "DISCOVERY"
    return "OUT"


def score_products(
    products: list[Product],
    taste_profile: dict[str, float],
    seed_brands: set[str] | None = None,
    seed_categories: set[str] | None = None,
    seed_countries: set[str] | None = None,
    weights: dict | None = None,
    publishable_only: bool = True,
) -> list[Scored]:
    weights = weights or DEFAULT_WEIGHTS
    seed_brands = {b.lower() for b in (seed_brands or set())}
    seed_categories = {c.lower() for c in (seed_categories or set())}
    seed_countries = {c.lower() for c in (seed_countries or set())}

    results: list[Scored] = []
    for p in products:
        if publishable_only and not p.publishable:
            continue
        dna = p.dna
        score = _match_score(taste_profile, dna, weights)

        surprise = 0.0
        if seed_brands and p.brand.strip().lower() not in seed_brands:
            surprise += 35
        if seed_categories and (p.category or "").strip().lower() not in seed_categories:
            surprise += 35
        if seed_countries and (p.country or "").strip().lower() not in seed_countries:
            surprise += 30

        # Axes where both the profile and the product are strong.
        shared = sorted(
            AXES,
            key=lambda x: min(taste_profile.get(x, 0), dna[x]) * weights[x],
            reverse=True,
        )
        top_axes = [x for x in shared if dna[x] >= 60][:3]
        peak = max(dna.values()) if dna else 0
        cls = classify(score, surprise, peak, dna["design_twist"])

        why = (p.raw.get("why_this") or "").strip()
        if not why and top_axes:
            labels = ", ".join(AXIS_LABELS[x] for x in top_axes)
            why = f"Strong on {labels}."

        results.append(
            Scored(p, score, cls, top_axes, surprise, why)
        )

    order = {"CORE": 0, "NEAR": 1, "DISCOVERY": 2, "OUT": 3}
    results.sort(key=lambda r: (order[r.classification], -r.score))
    return results


# Owner's editorial profile. v1 from the SF-002 handover; v2 adjusted
# 2026-12-21 from owner-shared favourite-item images (Mercari likes):
# archive/collaboration, design twist, relaxed XL volume and colour
# character scored higher than assumed; low-logo lower (heritage logos
# such as Nike script / Rolex cap appear as graphics, not branding).
# See docs/TASTE_PROFILE.md. Still a hypothesis to validate with
# labelled ratings and behaviour data.
EDITORIAL_PROFILE = {
    "functional_beauty": 90,
    "retro_future": 85,
    "utility_detail": 90,
    "alternative_model": 92,
    "outdoor_city": 90,
    "design_twist": 88,
    "color_character": 75,
    "relaxed_volume": 90,
    "archive_story": 88,
    "low_logo": 70,
}
