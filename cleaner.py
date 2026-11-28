"""
Data Cleaning and Recovery Module using Polars.

This module provides data validation, anomaly profiling, and a sequential
recovery pipeline tailored for the cafe sales dataset schema.
"""

from typing import Dict, List, Tuple, Any
import polars as pl

# Expected columns in the cafe sales dataset
EXPECTED_COLUMNS: List[str] = [
    "Transaction ID",
    "Item",
    "Quantity",
    "Price Per Unit",
    "Total Spent",
    "Payment Method",
    "Location",
    "Transaction Date",
]

# Unique 1-to-1 mapping from Price Per Unit to Item learned from domain data:
# 1.0 -> Cookie, 1.5 -> Tea, 2.0 -> Coffee, 5.0 -> Salad
# Note: 3.0 (Cake/Juice) and 4.0 (Smoothie/Sandwich) cannot be uniquely resolved.
PRICE_TO_ITEM_MAP: Dict[float, str] = {
    1.0: "Cookie",
    1.5: "Tea",
    2.0: "Coffee",
    5.0: "Salad",
}


def validate_schema(columns: List[str]) -> Tuple[bool, List[str], List[str], List[str]]:
    """
    Validates whether the provided list of columns matches the expected schema.

    Args:
        columns: List of column names in the uploaded dataset.

    Returns:
        A tuple of (is_valid, matched_columns, missing_columns, extra_columns).
    """
    column_set = set(columns)
    expected_set = set(EXPECTED_COLUMNS)

    matched = [col for col in EXPECTED_COLUMNS if col in column_set]
    missing = [col for col in EXPECTED_COLUMNS if col not in column_set]
    extra = [col for col in columns if col not in expected_set]

    is_valid = len(missing) == 0
    return is_valid, matched, missing, extra


def compute_column_statistics(df: pl.DataFrame) -> pl.DataFrame:
    """
    Computes null/empty, 'ERROR', and 'UNKNOWN' counts and data types for each column.

    Args:
        df: Polars DataFrame to analyze.

    Returns:
        Polars DataFrame summarizing data quality metrics per column.
    """
    stats = []
    total_rows = df.height

    for col in df.columns:
        series = df[col]
        dtype_str = str(series.dtype)

        # Count null or empty string values
        null_count = df.filter(
            pl.col(col).is_null() | (pl.col(col).cast(pl.Utf8, strict=False) == "")
        ).height

        # Count 'ERROR' string occurrences
        error_count = df.filter(
            pl.col(col).cast(pl.Utf8, strict=False) == "ERROR"
        ).height

        # Count 'UNKNOWN' string occurrences
        unknown_count = df.filter(
            pl.col(col).cast(pl.Utf8, strict=False) == "UNKNOWN"
        ).height

        # Valid values count
        clean_count = total_rows - (null_count + error_count + unknown_count)

        stats.append({
            "Column": col,
            "Data Type": dtype_str,
            "Total Rows": total_rows,
            "Null / Empty": null_count,
            "ERROR Count": error_count,
            "UNKNOWN Count": unknown_count,
            "Valid Values": max(0, clean_count),
        })

    return pl.DataFrame(stats)


def clean_cafe_sales_data(df_raw: pl.DataFrame) -> Tuple[pl.DataFrame, Dict[str, Any]]:
    """
    Cleans and recovers missing/corrupt values in the cafe sales dataset using Polars.

    Sequential Pipeline:
    1. Parse numeric fields (Quantity, Price Per Unit, Total Spent) treating
       'ERROR', 'UNKNOWN', and empty strings as null.
    2. Recover 'Price Per Unit' using Total Spent / Quantity where missing.
       Fill unrecoverable with 0.0.
    3. Recover 'Quantity' using Total Spent / Price Per Unit where missing.
       Cast to Int64. Fill unrecoverable with 0.
    4. Recover 'Item' using unique Price Per Unit mapping.
       Fill unrecoverable with 'UNKNOWN'.
    5. Recover/Recalculate 'Total Spent' using Price Per Unit * Quantity.
    6. Replace 'ERROR' and null in 'Payment Method' and 'Location' with 'UNKNOWN'.
    7. Clean 'Transaction Date': replace 'ERROR' and 'UNKNOWN' with null,
       parse to Date format (YYYY-MM-DD).

    Args:
        df_raw: Raw Polars DataFrame loaded as strings.

    Returns:
        Tuple of (cleaned_df, recovery_metrics_dict).
    """
    # Ensure all initial columns are treated as string for clean parsing
    df = df_raw.select([pl.col(c).cast(pl.Utf8) for c in df_raw.columns])

    # Helper expression to convert anomalies ('ERROR', 'UNKNOWN', '') to null
    def nullify_anomalies(col_name: str) -> pl.Expr:
        return (
            pl.when(pl.col(col_name).is_in(["ERROR", "UNKNOWN", ""]) | pl.col(col_name).is_null())
            .then(None)
            .otherwise(pl.col(col_name))
        )

    # Temporary numeric conversion
    q_num = nullify_anomalies("Quantity").cast(pl.Float64, strict=False)
    p_num = nullify_anomalies("Price Per Unit").cast(pl.Float64, strict=False)
    t_num = nullify_anomalies("Total Spent").cast(pl.Float64, strict=False)

    df_work = df.with_columns([
        q_num.alias("_q_num"),
        p_num.alias("_p_num"),
        t_num.alias("_t_num"),
    ])

    # ----------------------------------------------------
    # Step 1: Recover 'Price Per Unit'
    # Formula: Total Spent / Quantity (if both valid and Quantity > 0)
    # Unrecoverable filled with 0.0
    # ----------------------------------------------------
    p_clean_expr = (
        pl.when(pl.col("_p_num").is_not_null())
        .then(pl.col("_p_num"))
        .when(
            pl.col("_t_num").is_not_null()
            & pl.col("_q_num").is_not_null()
            & (pl.col("_q_num") > 0)
        )
        .then((pl.col("_t_num") / pl.col("_q_num")).round(2))
        .otherwise(0.0)
    )
    df_work = df_work.with_columns(p_clean_expr.alias("Price Per Unit_clean"))

    # ----------------------------------------------------
    # Step 2: Recover 'Quantity'
    # Formula: Total Spent / Price Per Unit (if both valid and Price > 0)
    # Cast to Int64, unrecoverable filled with 0
    # ----------------------------------------------------
    q_clean_expr = (
        pl.when(pl.col("_q_num").is_not_null())
        .then(pl.col("_q_num"))
        .when(
            pl.col("_t_num").is_not_null()
            & (pl.col("Price Per Unit_clean") > 0)
        )
        .then((pl.col("_t_num") / pl.col("Price Per Unit_clean")).round(0))
        .otherwise(0.0)
    ).cast(pl.Int64)
    df_work = df_work.with_columns(q_clean_expr.alias("Quantity_clean"))

    # ----------------------------------------------------
    # Step 3: Recover 'Item'
    # Map unique prices to item names:
    # 1.0 -> Cookie, 1.5 -> Tea, 2.0 -> Coffee, 5.0 -> Salad
    # Ambiguous or missing prices filled with 'UNKNOWN'
    # ----------------------------------------------------
    item_clean_expr = (
        pl.when(
            ~pl.col("Item").is_in(["ERROR", "UNKNOWN", ""])
            & pl.col("Item").is_not_null()
        )
        .then(pl.col("Item"))
        .when(pl.col("Price Per Unit_clean") == 1.0).then(pl.lit("Cookie"))
        .when(pl.col("Price Per Unit_clean") == 1.5).then(pl.lit("Tea"))
        .when(pl.col("Price Per Unit_clean") == 2.0).then(pl.lit("Coffee"))
        .when(pl.col("Price Per Unit_clean") == 5.0).then(pl.lit("Salad"))
        .otherwise(pl.lit("UNKNOWN"))
    )
    df_work = df_work.with_columns(item_clean_expr.alias("Item_clean"))

    # ----------------------------------------------------
    # Step 4: Recover & Recalculate 'Total Spent'
    # Formula: Price Per Unit * Quantity (rounded to 2 decimals)
    # ----------------------------------------------------
    t_clean_expr = (
        pl.col("Price Per Unit_clean") * pl.col("Quantity_clean").cast(pl.Float64)
    ).round(2)
    df_work = df_work.with_columns(t_clean_expr.alias("Total Spent_clean"))

    # ----------------------------------------------------
    # Step 5: Clean 'Payment Method' and 'Location'
    # Replace 'ERROR', empty string, and null with 'UNKNOWN'
    # ----------------------------------------------------
    pay_clean_expr = (
        pl.when(
            pl.col("Payment Method").is_in(["ERROR", ""])
            | pl.col("Payment Method").is_null()
        )
        .then(pl.lit("UNKNOWN"))
        .otherwise(pl.col("Payment Method"))
    )

    loc_clean_expr = (
        pl.when(
            pl.col("Location").is_in(["ERROR", ""])
            | pl.col("Location").is_null()
        )
        .then(pl.lit("UNKNOWN"))
        .otherwise(pl.col("Location"))
    )

    df_work = df_work.with_columns([
        pay_clean_expr.alias("Payment Method_clean"),
        loc_clean_expr.alias("Location_clean"),
    ])

    # ----------------------------------------------------
    # Step 6: Clean 'Transaction Date'
    # Replace 'ERROR' and 'UNKNOWN' with null, parse YYYY-MM-DD to pl.Date
    # ----------------------------------------------------
    date_clean_expr = (
        pl.when(
            pl.col("Transaction Date").is_in(["ERROR", "UNKNOWN", ""])
            | pl.col("Transaction Date").is_null()
        )
        .then(None)
        .otherwise(pl.col("Transaction Date"))
        .str.to_date("%Y-%m-%d", strict=False)
    )
    df_work = df_work.with_columns(date_clean_expr.alias("Transaction Date_clean"))

    # ----------------------------------------------------
    # Calculate Recovery Metrics
    # ----------------------------------------------------
    # Price recovered: was missing/ERROR/UNKNOWN in raw, but now > 0 in clean
    raw_price_dirty = pl.col("Price Per Unit").is_in(["ERROR", "UNKNOWN", ""]) | pl.col("Price Per Unit").is_null()
    price_recovered_count = df_work.filter(
        raw_price_dirty & (pl.col("Price Per Unit_clean") > 0.0)
    ).height

    # Quantity recovered: was missing/ERROR/UNKNOWN in raw, but now > 0 in clean
    raw_qty_dirty = pl.col("Quantity").is_in(["ERROR", "UNKNOWN", ""]) | pl.col("Quantity").is_null()
    quantity_recovered_count = df_work.filter(
        raw_qty_dirty & (pl.col("Quantity_clean") > 0)
    ).height

    # Item recovered: was missing/ERROR/UNKNOWN in raw, but successfully recovered as known item
    raw_item_dirty = pl.col("Item").is_in(["ERROR", "UNKNOWN", ""]) | pl.col("Item").is_null()
    item_recovered_count = df_work.filter(
        raw_item_dirty & pl.col("Item_clean").is_in(list(PRICE_TO_ITEM_MAP.values()))
    ).height

    # Total Spent recovered: was missing/ERROR/UNKNOWN in raw, but now computed
    raw_total_dirty = pl.col("Total Spent").is_in(["ERROR", "UNKNOWN", ""]) | pl.col("Total Spent").is_null()
    total_spent_recovered_count = df_work.filter(
        raw_total_dirty & (pl.col("Total Spent_clean") > 0.0)
    ).height

    metrics: Dict[str, Any] = {
        "price_recovered_count": price_recovered_count,
        "quantity_recovered_count": quantity_recovered_count,
        "item_recovered_count": item_recovered_count,
        "total_spent_recovered_count": total_spent_recovered_count,
        "total_rows": df_work.height,
    }

    # Final selection with original column names
    cleaned_df = df_work.select([
        pl.col("Transaction ID"),
        pl.col("Item_clean").alias("Item"),
        pl.col("Quantity_clean").alias("Quantity"),
        pl.col("Price Per Unit_clean").alias("Price Per Unit"),
        pl.col("Total Spent_clean").alias("Total Spent"),
        pl.col("Payment Method_clean").alias("Payment Method"),
        pl.col("Location_clean").alias("Location"),
        pl.col("Transaction Date_clean").alias("Transaction Date"),
    ])

    return cleaned_df, metrics
