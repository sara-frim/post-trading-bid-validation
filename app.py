import datetime

import pandas as pd
import streamlit as st

from src import data, site_config, validations

st.set_page_config(page_title="Bid Validation", layout="wide")
st.title("Post-Trading Bid Validation")

with st.sidebar:
    st.header("Filters")
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    selected_date = st.date_input("Date", value=yesterday)
    date_from = selected_date
    date_to = selected_date
    load_btn = st.button("Load bids", type="primary")

if load_btn:
    with st.spinner("Fetching accepted bids from BigQuery..."):
        try:
            df = data.load_accepted_bids(str(date_from), str(date_to))
        except Exception as e:
            st.error(f"Failed to load bids: {e}")
            st.stop()

    with st.spinner("Fetching site config..."):
        try:
            sites = site_config.get_bess_sites()
        except Exception as e:
            st.error(f"Failed to load site config: {e}")
            st.stop()

    site_ids = df["site_id"].dropna().unique().tolist()
    with st.spinner(f"Fetching availability for {len(site_ids)} sites..."):
        try:
            availability = site_config.get_availability_by_site(site_ids, date_from, date_to)
        except Exception as e:
            st.error(f"Failed to load availability: {e}")
            st.stop()

    st.session_state["df"] = df
    st.session_state["sites"] = sites
    st.session_state["availability"] = availability

if "df" not in st.session_state:
    st.info("Select a date range and click **Load bids** to start.")
    st.stop()

df: pd.DataFrame = st.session_state["df"]
sites: dict = st.session_state["sites"]
availability: dict = st.session_state["availability"]

st.subheader(f"{len(df):,} accepted bids loaded")

all_site_ids = sorted(df["site_id"].dropna().unique())
selected_sites = st.multiselect("Filter by site_id", options=all_site_ids, default=all_site_ids)
filtered = df[df["site_id"].isin(selected_sites)]

st.divider()
st.subheader("Validation results")

results = validations.run_all(filtered, sites, availability)
n_failed = sum(1 for r in results if not r.passed)
if n_failed == 0:
    st.success("All validations passed.")
else:
    st.error(f"{n_failed} of {len(results)} validations failed.")

for result in results:
    icon = "✅" if result.passed else "❌"
    with st.expander(f"{icon} {result.name} — {result.message}"):
        if not result.passed:
            st.dataframe(result.failing_rows, use_container_width=True)

st.divider()
st.subheader("Raw data")
st.dataframe(filtered, use_container_width=True)
