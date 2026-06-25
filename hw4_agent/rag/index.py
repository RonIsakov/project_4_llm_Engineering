"""Lazy semantic index over the product catalog, backed by ChromaDB.

Embeds each product with all-MiniLM-L6-v2 (local/CPU) via an explicit
SentenceTransformer embedding function, so retrieval does not depend on
Chroma's default. The collection is keyed by CSV content hash and persisted to
disk, so a re-run with the same catalog skips re-embedding; falls back to an
in-memory client if disk is unavailable.
"""
from __future__ import annotations

import hashlib
import logging
import os
from typing import Dict, List, Sequence

from ..schemas.product import ProductRecord

EMBED_MODEL = "all-MiniLM-L6-v2"
_ADD_BATCH = 1000


def _csv_hash(csv_path: str) -> str:
    h = hashlib.sha256()
    with open(csv_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _document(p: ProductRecord) -> str:
    return f"Name: {p.name}. Description: {p.description} Brand: {p.brand}. Category: {p.category}."


class ProductIndex:
    """A queryable Chroma collection mapping hits back to ProductRecords."""

    def __init__(self, collection, by_id: Dict[str, ProductRecord]):
        self._collection = collection
        self._by_id = by_id

    def search(self, query: str, k: int) -> List[ProductRecord]:
        res = self._collection.query(query_texts=[query], n_results=k)
        ids = (res.get("ids") or [[]])[0]
        return [self._by_id[i] for i in ids if i in self._by_id]


def _make_client(chromadb, data_dir: str):
    settings = chromadb.Settings(anonymized_telemetry=False)  # no outbound telemetry
    try:
        os.makedirs(data_dir, exist_ok=True)
        return chromadb.PersistentClient(path=data_dir, settings=settings)
    except Exception:
        return chromadb.EphemeralClient(settings=settings)


def _populate(collection, products: Sequence[ProductRecord]) -> None:
    # Add in slices to stay under Chroma's per-add cap on larger catalogs.
    for i in range(0, len(products), _ADD_BATCH):
        chunk = products[i:i + _ADD_BATCH]
        collection.add(
            ids=[p.uniq_id for p in chunk],
            documents=[_document(p) for p in chunk],
        )


def build_index(products: Sequence[ProductRecord], data_dir: str, csv_path: str) -> ProductIndex:
    """Builds or loads the persisted index for this catalog's content."""
    import chromadb  # local import keeps chromadb off the import path
    from chromadb.utils import embedding_functions

    # Silence chromadb 0.5.5's buggy telemetry logger (capture() arg mismatch).
    logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)

    by_id = {p.uniq_id: p for p in products}
    unique = list(by_id.values())
    name = f"products_{_csv_hash(csv_path)}"
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    client = _make_client(chromadb, data_dir)

    existing = {c.name for c in client.list_collections()}
    if name in existing:
        collection = client.get_collection(name, embedding_function=ef)
        if collection.count() == len(unique):
            return ProductIndex(collection, by_id)  # complete and content-matched
        client.delete_collection(name)  # stale or partially built — discard

    # Atomic rebuild: drop the collection if population fails, so a partial
    # build is never left behind for a later run to mistake as complete.
    collection = client.create_collection(name, embedding_function=ef)
    try:
        _populate(collection, unique)
    except Exception:
        client.delete_collection(name)
        raise
    return ProductIndex(collection, by_id)
