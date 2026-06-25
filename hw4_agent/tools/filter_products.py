"""Structured catalog filter for hard constraints."""
from __future__ import annotations

from ..rag.catalog import category_exists
from ..rag.catalog import filter_products as _filter
from ..schemas.tool_io import FilterProductsArgs, ProductView

NAME = "filter_products"
ARGS = FilterProductsArgs
DESCRIPTION = (
    "Structured filter over the catalog for HARD constraints. Use it for exact "
    "attributes: price bounds (compared on Sale Price), a specific brand, a "
    "category (a literal term from the catalog's taxonomy path, e.g. 'Snowsports' "
    "or 'Ankle & Wrist Weights' - NOT a free-text product kind), availability, or "
    "to fetch a specifically named product via name_contains. Price bounds: "
    "max_price/min_price are INCLUSIVE ('at most'/'up to', 'at least'); "
    "max_price_exclusive/min_price_exclusive are STRICT ('less than'/'under', "
    "'more than'/'over') - e.g. 'under $50' -> max_price_exclusive=50, which "
    "excludes an item priced exactly $50. Set on_sale=true to keep ONLY items "
    "genuinely marked down (current sale price below list price), or on_sale=false "
    "for only non-discounted items; this is the reliable way to find discounted "
    "items, since such markdowns are uncommon and a semantic search rarely surfaces "
    "them. All constraints are ANDed. name_contains matches when EVERY word you pass "
    "appears in the product name (in any order), so you can combine a brand with a "
    "kind word to pin one item - brand plus name_contains of the kind returns that "
    "brand's item(s) of that kind directly, without a kind-blind brand dump. Use it "
    "ALONGSIDE search_products when a query mixes a need with a constraint (filter "
    "the price/brand, then judge the described feature on each candidate). "
    "category only matches the catalog's taxonomy text, so for a product kind "
    "described in plain words use search_products or name_contains. An empty list "
    "means nothing matched. If more items match than fit the cap, the result is an "
    "object with 'results' plus a 'note' giving the total - that slice is partial, "
    "so narrow it rather than treating it as the full catalog."
)


def run(app, args: FilterProductsArgs):
    s = app.settings
    results = _filter(app.products, **args.model_dump())
    cap = s.max_tool_results
    views = [ProductView.from_record(p, s.product_desc_chars) for p in results[:cap]]
    # If a category was given but no catalog item carries that token at all, the
    # empty result means the token is unknown - likely a guessed/interest label,
    # not a real category. Say so instead of returning a silent [] that reads as
    # "nothing exists" (a real category emptied by other filters is left as []).
    if not views and args.category is not None and not category_exists(app.products, args.category):
        return {
            "results": [],
            "note": (
                f"No catalog category matches '{args.category}'. It may be an interest label or a "
                "plain-English kind, not a catalog category - use search_products to find items of "
                "that kind."
            ),
        }
    # More items matched than are shown. A silent cut reads as "this is everything",
    # so a broad filter (e.g. a brand with many products) looks complete when it is
    # not. Report the count so the agent narrows with another constraint instead of
    # concluding from a partial slice that the rest does not exist.
    if len(results) > cap:
        return {
            "results": views,
            "note": (
                f"Showing the first {cap} of {len(results)} matches - this is a partial slice, not "
                "the whole result. Add another constraint (a price bound, brand, category, or a "
                "name_contains keyword) to narrow it, or use search_products to target a kind."
            ),
        }
    return views
