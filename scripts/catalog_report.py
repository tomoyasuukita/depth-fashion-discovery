"""Catalog readiness report. Exit 1 if the catalog has problems."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from taste_dna import EDITORIAL_PROFILE, load_products, score_products, validate_catalog

products = load_products()
problems = validate_catalog(products)
results = score_products(products, EDITORIAL_PROFILE)
counts = Counter(r.classification for r in results)
print(f"products={len(products)} publishable={sum(p.publishable for p in products)}")
print(f"classification={dict(counts)}")
print(f"images_displayable={sum(p.image_displayable for p in products)}")
print(f"affiliate_links={sum(1 for p in products if (p.affiliate_url or '').strip())}")
if problems:
    print("PROBLEMS:")
    for problem in problems:
        print(" -", problem)
    raise SystemExit(1)
print("catalog OK")
