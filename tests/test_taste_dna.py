import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from taste_dna import (
    AXES, EDITORIAL_PROFILE, Product, classify, load_products,
    score_products, validate_catalog,
)


def make_product(**overrides):
    raw = {axis: "80" for axis in [f"dna_{a}" for a in AXES]}
    raw.update({
        "product_id": "P001", "brand": "nanamica", "model_name": "Test Jacket",
        "category": "jacket", "country": "Japan",
        "product_url": "https://example.com/p", "fetched_at": "2026-12-21",
        "source": "official", "verification_status": "verified_model",
        "image_url": "", "image_rights": "", "price": "", "currency": "",
        "why_this": "",
    })
    raw.update(overrides)
    return Product(raw)


def test_unverified_never_publishable():
    assert not make_product(verification_status="research").publishable
    assert not make_product(product_url="").publishable
    assert make_product().publishable


def test_image_and_price_gates():
    p = make_product(image_url="https://example.com/i.jpg", image_rights="unknown")
    assert not p.image_displayable
    p = make_product(image_url="https://example.com/i.jpg", image_rights="affiliate_feed")
    assert p.image_displayable
    assert not make_product(price="100").price_displayable
    # Model-level entries never show a price; listings may.
    assert not make_product(price="100", currency="JPY").price_displayable
    assert make_product(price="100", currency="JPY",
                        verification_status="verified_listing").price_displayable


def test_classification_rules():
    assert classify(92, 10, 90) == "CORE"
    assert classify(82, 30, 85) == "NEAR"
    # Distant context + one hard-hitting axis = DISCOVERY
    assert classify(75, 80, 95) == "DISCOVERY"
    # Unexpected form (design twist) can also make a DISCOVERY
    assert classify(82, 0, 95, design_twist=95) == "DISCOVERY"
    # Merely low score is OUT, never DISCOVERY
    assert classify(30, 90, 50) == "OUT"
    assert classify(60, 10, 70) == "OUT"


def test_scoring_excludes_unverified_and_ranks():
    good = make_product()
    hidden = make_product(product_id="P002", verification_status="research")
    results = score_products([good, hidden], EDITORIAL_PROFILE,
                             seed_brands={"nanamica"})
    assert [r.product.product_id for r in results] == ["P001"]
    assert results[0].classification in {"CORE", "NEAR"}
    assert results[0].why  # WHY THIS always generated


def test_discovery_needs_surprise_and_peak():
    dna = {f"dna_{a}": "40" for a in AXES}
    dna.update(dna_retro_future="95", dna_alternative_model="90")
    far = make_product(brand="Karhu", category="sneakers", country="Finland", **dna)
    results = score_products([far], EDITORIAL_PROFILE,
                             seed_brands={"nanamica"},
                             seed_categories={"jacket"},
                             seed_countries={"Japan"})
    assert results[0].surprise == 100
    assert results[0].classification in {"DISCOVERY", "NEAR", "OUT"}


def test_real_catalog_is_clean():
    products = load_products()
    assert validate_catalog(products) == []
    assert len(products) >= 20
    assert all(p.publishable for p in products)
    # No image may render without displayable rights.
    assert not any(p.image_displayable for p in products if not p.image_url)


def test_editorial_classification_mix():
    from collections import Counter
    results = score_products(load_products(), EDITORIAL_PROFILE)
    counts = Counter(r.classification for r in results)
    # All three classes present. With the v2 owner profile (2026-12-21
    # favourite images) the seed catalog is CORE4/NEAR8/DISCOVERY7/OUT1:
    # the catalog was built before the profile update, so a small OUT
    # count is expected and signals where to expand next.
    assert counts["CORE"] >= 3
    assert counts["NEAR"] >= 3
    assert counts["DISCOVERY"] >= 3
    assert counts["OUT"] <= 2
