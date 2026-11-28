"""
Streamlit Web Application for Cafe Sales Data Cleaning & Recovery.

Built using Streamlit and Polars.
Author: Google DeepMind Antigravity Agent
"""

import io
import os
from typing import Optional
import streamlit as st
import polars as pl
import pandas as pd

from cleaner import (
    EXPECTED_COLUMNS,
    validate_schema,
    compute_column_statistics,
    clean_cafe_sales_data,
)

# -----------------------------------------------------------------------------
# Configuration and Styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Cafe Sales Data Cleaner",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for polished UI presentation
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #64748B;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 16px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Session State Management & Navigation Callbacks
# -----------------------------------------------------------------------------
if "current_step" not in st.session_state:
    st.session_state.current_step = 1

if "raw_df" not in st.session_state:
    st.session_state.raw_df = None

if "cleaned_df" not in st.session_state:
    st.session_state.cleaned_df = None

if "cleaning_metrics" not in st.session_state:
    st.session_state.cleaning_metrics = None

if "stats_before" not in st.session_state:
    st.session_state.stats_before = None

if "stats_after" not in st.session_state:
    st.session_state.stats_after = None

if "file_name" not in st.session_state:
    st.session_state.file_name = None


def set_step(step: int) -> None:
    """Callback to switch current navigation step cleanly."""
    st.session_state.current_step = step


def reset_app() -> None:
    """Callback to reset all session state."""
    st.session_state.current_step = 1
    st.session_state.raw_df = None
    st.session_state.cleaned_df = None
    st.session_state.cleaning_metrics = None
    st.session_state.stats_before = None
    st.session_state.stats_after = None
    st.session_state.file_name = None


def load_default_sample() -> None:
    """Callback to load default sample cafe sales CSV."""
    default_csv_path = os.path.join(os.path.dirname(__file__), "dirty_cafe_sales.csv")
    if os.path.exists(default_csv_path):
        df = pl.read_csv(default_csv_path, infer_schema_length=0)
        st.session_state.raw_df = df
        st.session_state.file_name = "dirty_cafe_sales.csv (Sample)"


def run_cleaning_pipeline() -> None:
    """Callback to execute the Polars data cleaning pipeline."""
    if st.session_state.raw_df is not None:
        raw = st.session_state.raw_df
        st.session_state.stats_before = compute_column_statistics(raw)
        cleaned, metrics = clean_cafe_sales_data(raw)
        st.session_state.cleaned_df = cleaned
        st.session_state.cleaning_metrics = metrics
        st.session_state.stats_after = compute_column_statistics(cleaned)


# -----------------------------------------------------------------------------
# Sidebar Navigation & System Information
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ☕ Cafe Sales Cleaner")
    st.caption("High-performance cleaning & recovery engine powered by **Polars**")

    st.markdown("---")
    st.subheader("Navigation Steps")
    nav_labels = [
        "1. 📁 Upload & Validate",
        "2. ⚙️ Clean & Recover",
        "3. 📊 Before & After Report",
    ]

    # Clean step selector synced with st.session_state.current_step
    nav_choice = st.radio(
        "Current Phase:",
        options=[1, 2, 3],
        format_func=lambda x: nav_labels[x - 1],
        index=st.session_state.current_step - 1,
    )
    # If user clicks the sidebar radio directly, update state
    if nav_choice != st.session_state.current_step:
        st.session_state.current_step = nav_choice

    st.markdown("---")
    st.subheader("Expected Schema")
    st.markdown("""
    The dataset must contain these 8 columns:
    - `Transaction ID`
    - `Item`
    - `Quantity`
    - `Price Per Unit`
    - `Total Spent`
    - `Payment Method`
    - `Location`
    - `Transaction Date`
    """)

    st.markdown("---")
    st.button("🔄 Reset / Start Over", width="stretch", on_click=reset_app)


# =============================================================================
# PAGE 1: Upload & Validate
# =============================================================================
if st.session_state.current_step == 1:
    st.markdown('<div class="main-header">📁 Step 1: Upload & Validate Dataset</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Upload your Cafe Sales CSV file or load the built-in sample dataset to begin.</div>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([2, 1], gap="medium")

    with col1:
        st.markdown("#### Option A: Upload CSV File")
        uploaded_file = st.file_uploader(
            "Choose a CSV file",
            type=["csv"],
            help="Upload a CSV dataset containing cafe transaction records.",
        )
        if uploaded_file is not None:
            try:
                file_bytes = uploaded_file.read()
                df = pl.read_csv(io.BytesIO(file_bytes), infer_schema_length=0)
                st.session_state.raw_df = df
                st.session_state.file_name = uploaded_file.name
            except Exception as e:
                st.error(f"Failed to read CSV file: {e}")
                st.stop()

    with col2:
        st.markdown("#### Option B: Quick Demo")
        st.info("Test right away using the built-in cafe sales dataset:")
        default_csv_path = os.path.join(os.path.dirname(__file__), "dirty_cafe_sales.csv")
        sample_available = os.path.exists(default_csv_path)

        st.button(
            "🚀 Load Default Sample Data",
            disabled=not sample_available,
            width="stretch",
            on_click=load_default_sample,
        )

    # If raw data is loaded, run schema validation
    if st.session_state.raw_df is not None:
        raw_df: pl.DataFrame = st.session_state.raw_df
        st.markdown("---")
        st.subheader("🔍 Schema & Column Validation")

        is_valid, matched, missing, extra = validate_schema(raw_df.columns)

        col_val1, col_val2, col_val3 = st.columns([1, 1, 1])
        with col_val1:
            st.metric("Total Rows", f"{raw_df.height:,}")
        with col_val2:
            st.metric("Total Columns", f"{raw_df.width}")
        with col_val3:
            st.metric("Schema Status", "Valid ✅" if is_valid else "Invalid ❌")

        st.markdown("##### Column Verification Breakdown:")
        col_m1, col_m2 = st.columns(2)

        with col_m1:
            st.markdown(f"**Found Expected Columns ({len(matched)} / {len(EXPECTED_COLUMNS)}):**")
            for col_name in matched:
                st.markdown(f"✅ `{col_name}`")

        with col_m2:
            st.markdown(f"**Missing Required Columns ({len(missing)}):**")
            if missing:
                for col_name in missing:
                    st.markdown(f"❌ `<span style='color:red;'>{col_name}</span>`", unsafe_allow_html=True)
            else:
                st.markdown("🎉 *No missing columns! All required columns are present.*")

        if extra:
            st.warning(f"⚠️ Dataset contains {len(extra)} extra column(s): {', '.join(extra)}")

        if not is_valid:
            st.error(
                "⛔ **Validation Stopped**: The uploaded file cannot be processed because one or more "
                "required columns are missing. Please verify your CSV headers match the required schema."
            )
            st.stop()
        else:
            st.success("✅ **Validation Passed!** All required columns are present and ready for cleaning.")

            # Preview raw data
            with st.expander("👀 Preview Raw Uploaded Data (First 5 Rows)", expanded=True):
                st.dataframe(raw_df.head(5).to_pandas(), width="stretch")

            # Navigation CTA to Step 2
            st.markdown("---")
            st.button(
                "Proceed to Data Cleaning & Recovery ➡️",
                type="primary",
                width="stretch",
                on_click=set_step,
                args=(2,),
            )


# =============================================================================
# PAGE 2: Clean & Recover
# =============================================================================
elif st.session_state.current_step == 2:
    st.markdown('<div class="main-header">⚙️ Step 2: Data Cleaning & Recovery Pipeline</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Execute the mathematical and domain-specific recovery pipeline powered by Polars.</div>',
        unsafe_allow_html=True,
    )

    if st.session_state.raw_df is None:
        st.warning("⚠️ No dataset loaded. Please go back to Step 1 and upload or load a dataset first.")
        st.button("⬅️ Go to Upload Step", on_click=set_step, args=(1,))
        st.stop()

    raw_df: pl.DataFrame = st.session_state.raw_df

    st.markdown("#### 🛠️ Recovery Rules & Processing Sequence")
    with st.expander("ℹ️ Learn more about how the Polars engine cleans this data", expanded=False):
        st.markdown("""
        1. **Price Per Unit Recovery:** Reconstructed using $\\text{Total Spent} / \\text{Quantity}$ where missing and valid. Unrecoverable defaults to `0.0`.
        2. **Quantity Recovery:** Reconstructed using $\\text{Total Spent} / \\text{Price Per Unit}$ where missing and valid. Converted to integer (`Int64`). Unrecoverable defaults to `0`.
        3. **Item Name Recovery:** Recovered using verified unique unit price mappings:
           - `$1.0` $\\rightarrow$ **Cookie**
           - `$1.5` $\\rightarrow$ **Tea**
           - `$2.0` $\\rightarrow$ **Coffee**
           - `$5.0` $\\rightarrow$ **Salad**
           - Ambiguous prices (`$3.0` for Cake/Juice, `$4.0` for Sandwich/Smoothie) or unrecoverables default to `UNKNOWN`.
        4. **Total Spent Recalculation:** Recomputed via $\\text{Price Per Unit} \\times \\text{Quantity}$ (rounded to 2 decimals) to ensure 100% mathematical consistency.
        5. **Payment Method & Location:** Replaces `ERROR`, empty, and null entries with standard `UNKNOWN`.
        6. **Transaction Date:** Nullifies `ERROR` and `UNKNOWN` entries, parses valid dates into native Date (`YYYY-MM-DD`).
        """)

    col_btn, _ = st.columns([1, 2])
    with col_btn:
        st.button(
            "⚡ Run Cleaning Pipeline Now",
            type="primary",
            width="stretch",
            on_click=run_cleaning_pipeline,
        )

    if st.session_state.cleaned_df is not None and st.session_state.cleaning_metrics is not None:
        st.success("🎉 Data cleaning and recovery completed successfully!")
        metrics = st.session_state.cleaning_metrics

        st.markdown("#### 📈 Recovery Milestones")
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric("Prices Recovered", f"{metrics['price_recovered_count']:,}", delta="via Total/Qty")
        with m2:
            st.metric("Quantities Recovered", f"{metrics['quantity_recovered_count']:,}", delta="via Total/Price")
        with m3:
            st.metric("Items Recovered", f"{metrics['item_recovered_count']:,}", delta="via Unit Price")
        with m4:
            st.metric("Total Spent Fixed", f"{metrics['total_spent_recovered_count']:,}", delta="recalculated")

        st.markdown("---")
        with st.expander("👀 Instant Preview of Cleaned Data (First 5 Rows)", expanded=True):
            st.dataframe(st.session_state.cleaned_df.head(5).to_pandas(), width="stretch")

        st.markdown("---")
        c1, c2 = st.columns([1, 1])
        with c1:
            st.button("⬅️ Back to Upload Step", width="stretch", on_click=set_step, args=(1,))
        with c2:
            st.button(
                "View Detailed Audit Report & Download ➡️",
                type="primary",
                width="stretch",
                on_click=set_step,
                args=(3,),
            )


# =============================================================================
# PAGE 3: Before & After Report
# =============================================================================
elif st.session_state.current_step == 3:
    st.markdown('<div class="main-header">📊 Step 3: Before vs After Audit Report & Export</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Comprehensive comparison of data quality improvements and export center.</div>',
        unsafe_allow_html=True,
    )

    if st.session_state.cleaned_df is None or st.session_state.stats_before is None:
        st.warning("⚠️ No cleaned data found. Please run the cleaning step first.")
        st.button("⬅️ Go to Clean Step", on_click=set_step, args=(2,))
        st.stop()

    raw_df: pl.DataFrame = st.session_state.raw_df
    cleaned_df: pl.DataFrame = st.session_state.cleaned_df
    stats_before: pl.DataFrame = st.session_state.stats_before
    stats_after: pl.DataFrame = st.session_state.stats_after
    metrics = st.session_state.cleaning_metrics

    # 1. Summary KPI Badges
    st.subheader("📌 Key Improvement Metrics")
    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
    with kpi1:
        st.metric("Total Rows", f"{cleaned_df.height:,}")
    with kpi2:
        st.metric("Item Names Recovered", f"{metrics['item_recovered_count']:,}")
    with kpi3:
        st.metric("Quantities Recovered", f"{metrics['quantity_recovered_count']:,}")
    with kpi4:
        st.metric("Unit Prices Recovered", f"{metrics['price_recovered_count']:,}")
    with kpi5:
        total_rev = cleaned_df["Total Spent"].sum()
        st.metric("Total Cleaned Sales", f"${total_rev:,.2f}")

    st.markdown("---")

    # 2. Detailed Data Quality Comparison Matrix
    st.subheader("📋 Data Quality Comparison Matrix (Before vs After)")
    st.caption("Inspect the eradication of ERROR strings, missing values, and type conversions.")

    # Join stats_before and stats_after for a unified comparison table
    df_sb = stats_before.to_pandas()
    df_sa = stats_after.to_pandas()

    comparison_rows = []
    for col in EXPECTED_COLUMNS:
        row_b = df_sb[df_sb["Column"] == col].iloc[0]
        row_a = df_sa[df_sa["Column"] == col].iloc[0]

        comparison_rows.append({
            "Column Name": col,
            "Type (Before)": row_b["Data Type"],
            "Type (After)": row_a["Data Type"],
            "Nulls (Before)": row_b["Null / Empty"],
            "Nulls (After)": row_a["Null / Empty"],
            "ERRORs (Before)": row_b["ERROR Count"],
            "ERRORs (After)": row_a["ERROR Count"],
            "UNKNOWNs (Before)": row_b["UNKNOWN Count"],
            "UNKNOWNs (After)": row_a["UNKNOWN Count"],
            "Valid Values (Before)": row_b["Valid Values"],
            "Valid Values (After)": row_a["Valid Values"],
        })

    comp_df = pd.DataFrame(comparison_rows)
    st.dataframe(comp_df, width="stretch", hide_index=True)

    st.markdown("---")

    # 3. First 10 and Last 10 Rows Inspection
    st.subheader("🔍 Dataset Inspection (First & Last 10 Rows)")
    tab_first, tab_last, tab_recovered = st.tabs(["First 10 Rows (Before vs After)", "Last 10 Rows (Before vs After)", "Recovered Samples"])

    with tab_first:
        c_raw, c_clean = st.columns(2)
        with c_raw:
            st.markdown("##### 🔴 Original Raw (First 10 Rows)")
            st.dataframe(raw_df.head(10).to_pandas(), width="stretch")
        with c_clean:
            st.markdown("##### 🟢 Cleaned & Recovered (First 10 Rows)")
            st.dataframe(cleaned_df.head(10).to_pandas(), width="stretch")

    with tab_last:
        c_raw_l, c_clean_l = st.columns(2)
        with c_raw_l:
            st.markdown("##### 🔴 Original Raw (Last 10 Rows)")
            st.dataframe(raw_df.tail(10).to_pandas(), width="stretch")
        with c_clean_l:
            st.markdown("##### 🟢 Cleaned & Recovered (Last 10 Rows)")
            st.dataframe(cleaned_df.tail(10).to_pandas(), width="stretch")

    with tab_recovered:
        st.markdown("##### 🎯 Rows where Item, Quantity, or Price was successfully recovered")
        dirty_filter = (
            raw_df["Item"].is_in(["ERROR", "UNKNOWN", ""]) | raw_df["Item"].is_null() |
            raw_df["Quantity"].is_in(["ERROR", "UNKNOWN", ""]) | raw_df["Quantity"].is_null() |
            raw_df["Price Per Unit"].is_in(["ERROR", "UNKNOWN", ""]) | raw_df["Price Per Unit"].is_null()
        )
        sample_ids = raw_df.filter(dirty_filter).select("Transaction ID").head(15)["Transaction ID"].to_list()
        recovered_sample = cleaned_df.filter(pl.col("Transaction ID").is_in(sample_ids))
        st.dataframe(recovered_sample.to_pandas(), width="stretch")

    st.markdown("---")

    # 4. Interactive Visualizations
    st.subheader("📊 Visual Analytics of Cleaned Data")
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("##### Total Quantity Sold by Item")
        item_sales = (
            cleaned_df.group_by("Item")
            .agg(pl.col("Quantity").sum().alias("Total_Quantity"))
            .sort("Total_Quantity", descending=True)
            .to_pandas()
        )
        st.bar_chart(item_sales.set_index("Item"))

    with chart_col2:
        st.markdown("##### Transactions by Payment Method")
        payment_dist = (
            cleaned_df.group_by("Payment Method")
            .agg(pl.len().alias("Count"))
            .sort("Count", descending=True)
            .to_pandas()
        )
        st.bar_chart(payment_dist.set_index("Payment Method"))

    st.markdown("---")

    # 5. Export Center & Downloads
    st.subheader("📥 Export & Download Center")
    exp1, exp2 = st.columns(2)

    with exp1:
        # Convert cleaned Polars DataFrame to CSV bytes for download
        csv_buffer = io.BytesIO()
        cleaned_df.write_csv(csv_buffer)
        csv_bytes = csv_buffer.getvalue()

        st.download_button(
            label="⬇️ Download Cleaned Dataset (CSV)",
            data=csv_bytes,
            file_name="cleaned_cafe_sales.csv",
            mime="text/csv",
            type="primary",
            width="stretch",
        )

    with exp2:
        # Convert audit report to CSV bytes
        report_buffer = io.BytesIO()
        comp_df.to_csv(report_buffer, index=False)
        report_bytes = report_buffer.getvalue()

        st.download_button(
            label="⬇️ Download Data Quality Report (CSV)",
            data=report_bytes,
            file_name="data_cleaning_audit_report.csv",
            mime="text/csv",
            width="stretch",
        )
