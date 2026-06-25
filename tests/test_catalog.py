"""Tests for the product catalog: ProductRecord parsing and structured filters."""
import os

import pytest

from hw4_agent.rag.catalog import category_exists, filter_products, is_on_sale, load_catalog
from hw4_agent.schemas.product import ProductRecord

CSV_PATH = "product_data.csv"  # dev fixture in the CWD


def rec(name="Generic Product", description="desc", list_price="20.00",
        sale_price="10.00", brand="Acme", gtin="111",
        category="Sports & Outdoors | Fitness", available="True", uniq_id="id0"):
    return ProductRecord.from_row({
        "Uniq Id": uniq_id,
        "Product Name": name,
        "Description": description,
        "List Price": list_price,
        "Sale Price": sale_price,
        "Brand": brand,
        "Gtin": gtin,
        "Category": category,
        "Available": available,
    })


# --- ProductRecord parsing ---

def test_from_row_parses_prices_to_float():
    p = rec(list_price="29.99", sale_price="19.95")
    assert p.list_price == 29.99
    assert p.sale_price == 19.95


def test_from_row_parses_available_to_bool():
    assert rec(available="True").available is True
    assert rec(available="False").available is False


def test_from_row_blank_price_becomes_none():
    assert rec(sale_price="").sale_price is None


def test_from_row_strips_currency_and_commas():
    assert rec(sale_price="$1,299.00").sale_price == 1299.00


# --- filters ---

def test_max_price_filters_on_sale_price():
    items = [rec(name="A", sale_price="5.00"), rec(name="B", sale_price="50.00")]
    assert [p.name for p in filter_products(items, max_price=10.0)] == ["A"]


def test_max_price_excludes_records_without_price():
    items = [rec(name="A", sale_price="")]
    assert filter_products(items, max_price=100.0) == []


def test_min_price_filters_on_sale_price():
    items = [rec(name="A", sale_price="5.00"), rec(name="B", sale_price="50.00")]
    assert [p.name for p in filter_products(items, min_price=10.0)] == ["B"]


def test_brand_is_case_insensitive_exact():
    items = [rec(name="A", brand="LHCER"),
             rec(name="B", brand="Other"),
             rec(name="C", brand="lhcer ")]
    assert {p.name for p in filter_products(items, brand="lhcer")} == {"A", "C"}


def test_name_contains_matches_all_words_any_order():
    items = [
        rec(name="Digital LCD Display Infrared Temperature Thermometer"),
        rec(name="Digital Kitchen Scale"),
        rec(name="Wool Hiking Socks"),
    ]
    # A single word is matched case-insensitively, as before.
    assert {p.name for p in filter_products(items, name_contains="scale")} == {"Digital Kitchen Scale"}
    # Every word must appear, in any order and not necessarily adjacent: "thermometer
    # digital" matches a name where the two words are interleaved by other words.
    assert [p.name for p in filter_products(items, name_contains="thermometer digital")] == [
        "Digital LCD Display Infrared Temperature Thermometer"
    ]
    # A word absent from the name excludes the item.
    assert filter_products(items, name_contains="digital thermometer kit") == []


def test_category_is_case_insensitive_substring():
    items = [rec(name="A", category="Sports & Outdoors | Snowsports"),
             rec(name="B", category="Health | Oral Care")]
    assert [p.name for p in filter_products(items, category="snowsports")] == ["A"]


def test_available_filter():
    items = [rec(name="A", available="True"), rec(name="B", available="False")]
    assert [p.name for p in filter_products(items, available=True)] == ["A"]


def test_on_sale_true_keeps_only_genuine_markdowns():
    items = [rec(name="Discounted", list_price="20.00", sale_price="10.00"),
             rec(name="FullPrice", list_price="20.00", sale_price="20.00")]
    assert [p.name for p in filter_products(items, on_sale=True)] == ["Discounted"]


def test_on_sale_false_keeps_only_non_discounted():
    items = [rec(name="Discounted", list_price="20.00", sale_price="10.00"),
             rec(name="FullPrice", list_price="20.00", sale_price="20.00")]
    assert [p.name for p in filter_products(items, on_sale=False)] == ["FullPrice"]


def test_on_sale_treats_missing_price_as_not_on_sale():
    items = [rec(name="NoSale", list_price="20.00", sale_price=""),
             rec(name="NoList", list_price="", sale_price="10.00")]
    assert filter_products(items, on_sale=True) == []
    assert {p.name for p in filter_products(items, on_sale=False)} == {"NoSale", "NoList"}


# --- shared on-sale predicate (single source for filter and search) ---

def test_is_on_sale_true_only_when_sale_below_list():
    assert is_on_sale(rec(list_price="20.00", sale_price="10.00")) is True
    assert is_on_sale(rec(list_price="20.00", sale_price="20.00")) is False
    assert is_on_sale(rec(list_price="20.00", sale_price="")) is False
    assert is_on_sale(rec(list_price="", sale_price="10.00")) is False


def test_category_exists_is_case_insensitive_substring():
    items = [rec(category="Sports & Outdoors | Outdoor Sports | Camping Gear")]
    assert category_exists(items, "camping gear") is True
    assert category_exists(items, "CAMPING") is True
    assert category_exists(items, "Camping Accessories") is False  # interest label, not a catalog token


def test_on_sale_combines_with_category():
    items = [rec(name="A", category="Sports & Outdoors | Snowsports",
                 list_price="20.00", sale_price="10.00"),
             rec(name="B", category="Sports & Outdoors | Snowsports",
                 list_price="20.00", sale_price="20.00"),
             rec(name="C", category="Health | Oral Care",
                 list_price="20.00", sale_price="10.00")]
    assert [p.name for p in filter_products(items, category="snowsports", on_sale=True)] == ["A"]


def test_constraints_combine_with_and():
    items = [rec(name="A", brand="LHCER", sale_price="5.00"),
             rec(name="B", brand="LHCER", sale_price="50.00"),
             rec(name="C", brand="Other", sale_price="5.00")]
    assert [p.name for p in filter_products(items, brand="LHCER", max_price=10.0)] == ["A"]


# --- integration on the real CSV ---

@pytest.mark.skipif(not os.path.exists(CSV_PATH), reason="dev CSV not present")
def test_load_catalog_real_csv():
    products = load_catalog(CSV_PATH)
    assert len(products) == 787
    lhcer = filter_products(products, brand="LHCER")
    assert len(lhcer) > 0
    assert all(p.brand.lower() == "lhcer" for p in lhcer)


@pytest.mark.skipif(not os.path.exists(CSV_PATH), reason="dev CSV not present")
def test_wrist_weights_under_budget_is_empty_q10():
    products = load_catalog(CSV_PATH)
    under = filter_products(products, name_contains="wrist weight", max_price=11.50)
    assert under == []  # cheapest set is $11.99 (spec note)
