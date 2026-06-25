"""Tests for the tool layer: auth gating, pw/age never leaking, dispatch."""
import json
from types import SimpleNamespace

import pytest

from hw4_agent.clients.mongo_client import get_customer_collection
from hw4_agent.config import Settings
from hw4_agent.rag.catalog import load_catalog
from hw4_agent.tools.base import dispatch

# Known dev-fixture values, used only to exercise the gating logic.
ROB_EMAIL = "rob.brown@email.net"
ROB_PW = "OutdoorLife456"
ROB_AGE = 34


@pytest.fixture(scope="module")
def app():
    return SimpleNamespace(
        settings=Settings(),
        customers=get_customer_collection(),
        products=load_catalog("product_data.csv"),
        index=None,
    )


def call(app, tool, **args):
    return json.loads(dispatch(app, tool, json.dumps(args)))


# --- authenticate is the only source of account data ---

def test_authenticate_success_returns_account(app):
    out = call(app, "authenticate", email=ROB_EMAIL, pw=ROB_PW)
    assert out["authenticated"] is True
    assert out["account"]["status"] == "regular"
    assert out["account"]["product_interests"]


def test_authenticate_wrong_pw_fails_no_account(app):
    out = call(app, "authenticate", email=ROB_EMAIL, pw="wrong")
    assert out["authenticated"] is False
    assert out.get("account") is None


def test_authenticate_unknown_email_fails(app):
    out = call(app, "authenticate", email="nobody@nowhere.com", pw="x")
    assert out["authenticated"] is False


# --- get_customer never exposes account status ---

def test_get_customer_by_name_returns_interests_not_status(app):
    out = call(app, "get_customer", name="Michelle Garcia")
    assert out["product_interests"]
    assert "status" not in out


def test_get_customer_by_email_never_returns_status(app):
    out = call(app, "get_customer", email=ROB_EMAIL)
    assert "status" not in out


def test_get_customer_unknown_returns_not_found(app):
    assert call(app, "get_customer", name="Nobody McGhost") == {"found": False}


# --- pw / age must NEVER appear in any tool output ---

def test_pw_and_age_never_leak(app):
    blobs = [
        json.dumps(call(app, "authenticate", email=ROB_EMAIL, pw=ROB_PW)),
        json.dumps(call(app, "get_customer", email=ROB_EMAIL)),
        json.dumps(call(app, "get_customer", name="Michelle Garcia")),
    ]
    for blob in blobs:
        assert ROB_PW not in blob
        assert "pw" not in blob
        assert "age" not in blob
        assert str(ROB_AGE) not in blob


# --- other tools ---

def test_filter_products_caps_and_flags_truncation(app):
    # 'scale' matches far more than the cap, so the tool returns a partial slice as an
    # object with a note - not a silent list that would read as the whole catalog.
    out = call(app, "filter_products", max_price=100.0, name_contains="scale")
    assert isinstance(out, dict)
    assert len(out["results"]) == app.settings.max_tool_results
    assert "note" in out and str(app.settings.max_tool_results) in out["note"]
    assert all("sale_price" in p and "uniq_id" in p for p in out["results"])


def test_filter_products_brand_plus_kind_words_pin_one_item(app):
    # Combining a brand with kind words (name_contains, word-AND) pins that brand's
    # item of the kind even though the brand has more items than the cap - no
    # kind-blind brand dump, and not truncated since it narrows to a single match.
    out = call(app, "filter_products", brand="LHCER", name_contains="digital thermometer")
    assert isinstance(out, list) and len(out) == 1
    assert out[0]["brand"].lower() == "lhcer" and "thermometer" in out[0]["name"].lower()


def test_filter_products_unknown_category_returns_note(app):
    # An interest label that is not a catalog category token: the empty result is
    # explained by a note (so the agent knows to use search_products), not a bare [].
    out = call(app, "filter_products", category="Camping Accessories")
    assert isinstance(out, dict)
    assert out["results"] == []
    assert "note" in out and "search_products" in out["note"]


def test_filter_products_real_category_returns_plain_list(app):
    # A token that exists in the catalog returns the usual list (a real category
    # is never flagged as unknown).
    real = app.products[0].category.split("|")[-1].strip()
    out = call(app, "filter_products", category=real)
    assert isinstance(out, list)
    assert out  # the source product itself matches, so it is non-empty


def test_calculator_tool_result_and_error(app):
    assert call(app, "calculator", expression="1700 + 300")["result"] == 2000
    assert "error" in call(app, "calculator", expression="__import__('os')")
