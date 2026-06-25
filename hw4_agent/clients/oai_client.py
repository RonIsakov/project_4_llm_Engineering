"""Azure OpenAI client factory."""
from __future__ import annotations


def build_oai_client(settings):
    """Returns an OpenAI client for the Azure v1-compat endpoint."""
    from openai import OpenAI  # local import keeps openai off the import path

    if not settings.azure_api_key or not settings.azure_base_url:
        raise RuntimeError(
            "Missing Azure OpenAI configuration. Copy .env.example to .env and set "
            "AZURE_API_KEY and AZURE_BASE_URL."
        )

    return OpenAI(
        api_key=settings.azure_api_key,
        base_url=settings.azure_base_url,
        timeout=settings.request_timeout,
        max_retries=settings.max_retries,
    )
