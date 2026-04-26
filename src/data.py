import pandas as pd
from google.cloud import bigquery

TABLE = "prod-opti-platform-2e3r.mart_optimization.fct_actual_bid_results"

_client: bigquery.Client | None = None


def get_client() -> bigquery.Client:
    global _client  # noqa: PLW0603
    if _client is None:
        _client = bigquery.Client()
    return _client


def load_accepted_bids(date_from: str, date_to: str) -> pd.DataFrame:
    query = f"""
        SELECT *
        FROM `{TABLE}`
        WHERE bid_status = 'accepted'
          AND DATE(start_time) BETWEEN '{date_from}' AND '{date_to}'
        ORDER BY site_id, start_time
    """
    return get_client().query(query).to_dataframe()
