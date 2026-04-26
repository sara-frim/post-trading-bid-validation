import logging
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

logger = logging.getLogger(__name__)


def example_function() -> pd.DataFrame:
    st.title("Data Visualization Demo")

    user_input = st.text_input("Enter some text", "Hello, Streamlit!")
    logger.info(f"{user_input=}")

    default_df = pd.read_csv(Path("src/sample_data.csv"))

    data_source = st.radio(
        "Choose data source",
        ["Use default sample data", "Upload your own CSV"],
        horizontal=True,
    )

    if data_source == "Upload your own CSV":
        uploaded_file = st.file_uploader("Upload a CSV file", type="csv")
        df = pd.read_csv(uploaded_file) if uploaded_file is not None else default_df
    else:
        df = default_df

    st.write("Preview of data:")
    st.dataframe(df.head())

    if len(df.columns) >= 2:  # noqa: PLR2004
        x_col: str = st.selectbox("Select X-axis column", df.columns)
        y_col: str = st.selectbox("Select Y-axis column", df.columns)

        fig = px.line(df, x=x_col, y=y_col, title=f"{y_col} vs {x_col}")
        st.plotly_chart(fig)
    else:
        st.warning("Please upload a CSV file with at least 2 columns for visualization")

    return df
