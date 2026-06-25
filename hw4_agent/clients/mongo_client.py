"""Customer store access via the grader-provided loader."""
from __future__ import annotations


def get_customer_collection():
    """Returns the in-memory cust_data collection (pymongo-compatible)."""
    from customer_store import get_cust_data_collection  # grader-provided

    return get_cust_data_collection()
