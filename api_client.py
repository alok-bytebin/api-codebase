"""Retrieve AB e-commerce tables and turn JSON into Dataframe."""

import time

import pandas as pd
import requests

API_URL = "http://4.186.26.27:8787/ecommerce"
TABLES = ("customers", "orders", "order_items", "products")
MAX_ATTEMPTS = 4
# Temporary network problems to solve, including a download that is cut off part-way.
RETRYABLE_ERRORS = (
    requests.exceptions.ChunkedEncodingError,
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
)


def _download(table_name: str) -> requests.Response:
    """Download one table, starting again if the connection drops."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return requests.get(API_URL, params={"dataset": table_name}, timeout=90)
        except RETRYABLE_ERRORS as error:
            if attempt == MAX_ATTEMPTS:
                raise
            wait = 2 ** attempt
            print(f"{table_name}: download interrupted ({type(error).__name__}). "
                  f"Retrying in {wait}s (attempt {attempt + 1} of {MAX_ATTEMPTS})...")
            time.sleep(wait)


def fetch_table(table_name: str) -> pd.DataFrame:
    """Fetch one table using the API's 'dataset' query parameter."""
    if table_name not in TABLES:
        raise ValueError(f"Unknown dataset: {table_name}. Choose from {TABLES}.")

    response = _download(table_name)
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list):
        raise ValueError(f"Expected a JSON list for {table_name}; got {type(records).__name__}.")
    return pd.DataFrame(records)
