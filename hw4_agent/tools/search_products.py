"""RAG semantic product search."""
from __future__ import annotations

from ..rag.catalog import is_on_sale
from ..schemas.tool_io import ProductView, SearchProductsArgs

NAME = "search_products"
ARGS = SearchProductsArgs
DESCRIPTION = (
    "Semantic (RAG) search over the product catalog. Use it when the customer "
    "describes a NEED in natural language rather than exact attributes - e.g. "
    "'a gift for someone who loves cooking', 'something to keep a home office "
    "organized', or 'something comparable to <product>'. It also matches a "
    "customer's interest area even when that interest is not a literal catalog "
    "category. Returns the top-k most semantically similar products (id, name, "
    "prices, brand, category, availability, description). Ranking is by "
    "similarity, so the shortlist mixes true fits with items that merely share "
    "words - choose the ones that actually fulfill the need. Pass on_sale=true to "
    "keep only genuinely discounted hits (sale price below list price) - the right "
    "way to find on-sale items for a described need or interest, since a markdown "
    "is uncommon and the plain shortlist would usually miss it. Do NOT use it for "
    "an exact price ceiling or a specific brand - combine it with filter_products "
    "for those. Results are candidates to choose from; suggest at most 3."
)


def run(app, args: SearchProductsArgs):
    s = app.settings
    k = max(1, min(args.k or s.rag_top_k, s.max_tool_results))
    if args.on_sale is None:
        hits = app.index.search(args.query, k)
    else:
        # A markdown is rare, so rank a wider pool then keep the matching ones;
        # the discount test runs here in code, never left to the model to eyeball.
        pool = app.index.search(args.query, min(len(app.products), s.onsale_search_pool))
        hits = [p for p in pool if is_on_sale(p) == args.on_sale][:k]
    return [ProductView.from_record(p, s.product_desc_chars) for p in hits]
