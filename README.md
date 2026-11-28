# ☕ Cafe Sales Data Cleaning & Recovery Web Application

An end-to-end data cleaning, anomaly recovery, and auditing web application built with **Streamlit** and **Polars**. Specifically tailored to profile, validate, clean, and recover cafe transaction datasets (such as `dirty_cafe_sales.csv`) with speed and mathematical integrity.

---

## 🌟 Key Features

1. **Modular Architecture**:
   - `cleaner.py`: High-performance cleaning engine and recovery logic implemented using **Polars**.
   - `app.py`: Modern, interactive multi-step **Streamlit** user interface.
2. **Schema & File Validation (Step 1)**:
   - Validates CSV file integrity and ensures all 8 required columns are present:
     - `Transaction ID`, `Item`, `Quantity`, `Price Per Unit`, `Total Spent`, `Payment Method`, `Location`, `Transaction Date`
   - Halts execution with descriptive error badges if required columns are missing.
   - Built-in **"Load Default Sample Data"** button to instantly test with `dirty_cafe_sales.csv`.
3. **Sequential Recovery Pipeline (Step 2)**:
   - **Numeric Type Conversion**: Safely normalizes `ERROR`, `UNKNOWN`, and blank strings into clean numeric representations.
   - **Unit Price Recovery**: Reconstructs missing `Price Per Unit` using $\text{Total Spent} / \text{Quantity}$. Fills unrecoverable entries with `0.0`.
   - **Quantity Recovery**: Reconstructs missing `Quantity` using $\text{Total Spent} / \text{Price Per Unit}$. Converts to `Int64`. Fills unrecoverable entries with `0`.
   - **Item Name Recovery**: Maps verified unique unit prices to menu items:
     - `$1.0` $\rightarrow$ `Cookie`
     - `$1.5` $\rightarrow$ `Tea`
     - `$2.0` $\rightarrow$ `Coffee`
     - `$5.0` $\rightarrow$ `Salad`
     - Ambiguous prices (`$3.0` for Cake/Juice, `$4.0` for Sandwich/Smoothie) default to `UNKNOWN`.
   - **Total Spent Recalculation**: Computes $\text{Price Per Unit} \times \text{Quantity}$ (rounded to 2 decimal places) for 100% financial consistency.
   - **Payment & Location Normalization**: Replaces `ERROR`, empty, and null entries with standard `UNKNOWN`.
   - **Date Standardization**: Replaces corrupt strings with null and converts valid dates into native `Date` (`YYYY-MM-DD`).
4. **Before vs After Audit & Analytics (Step 3)**:
   - **Improvement Metrics**: Displays exact counts of recovered items, quantities, prices, and revenue.
   - **Data Quality Matrix**: Side-by-side comparison table showing Nulls, ERRORs, UNKNOWNs, and Data Types before vs after.
   - **Row Inspection**: Direct inspection of First 10 and Last 10 rows (Raw vs Cleaned) plus a view of recovered records.
   - **Visual Analytics**: Interactive distribution charts for top-selling items and payment methods.
   - **One-Click Export**: Download cleaned dataset (`cleaned_cafe_sales.csv`) and audit report (`data_cleaning_audit_report.csv`).

---

## 📁 Project Directory Structure

```text
data_cleaning_app/
│
├── dirty_cafe_sales.csv       # Raw sample cafe sales dataset (10,000 rows)
├── cleaner.py                 # Core Polars data cleaning & recovery module
├── app.py                     # Streamlit multi-step web application
├── plan.md                    # Detailed architectural and implementation plan
└── README.md                  # Comprehensive documentation
```

---

## 🚀 Recommended Environment & Running the App

### Recommended Stable Environment (Python 3.11):
To prevent C-extension binary crashes (such as Segmentation faults in pre-release Python 3.14), use the stable Python 3.11 conda environment `mini_dash`:

```bash
conda activate mini_dash
streamlit run app.py
```

### Alternative Installation (Clean Virtual Environment)
If creating a fresh virtual environment:
```bash
conda create -n cafe_cleaner python=3.11 -y
conda activate cafe_cleaner
pip install streamlit polars pandas
streamlit run app.py
```

Once running, navigate to:
```text
http://localhost:8501
```

---

## 📊 Summary of Data Cleaning Rules

| Column | Raw State Issues | Cleaning / Recovery Action | Final Data Type |
| :--- | :--- | :--- | :--- |
| **Transaction ID** | Clean unique identifiers | Kept intact as string identifier | `String` (`pl.Utf8`) |
| **Item** | 333 nulls, 292 ERRORs, 344 UNKNOWNs | Recovered using unique unit price mapping (`$1.0`=Cookie, `$1.5`=Tea, `$2.0`=Coffee, `$5.0`=Salad). Rest set to `UNKNOWN`. | `String` (`pl.Utf8`) |
| **Quantity** | 138 nulls, 170 ERRORs, 171 UNKNOWNs | Recovered via $\text{Total Spent} / \text{Price Per Unit}$. Unrecoverables set to `0`. | `Int64` |
| **Price Per Unit** | 179 nulls, 190 ERRORs, 164 UNKNOWNs | Recovered via $\text{Total Spent} / \text{Quantity}$. Unrecoverables set to `0.0`. | `Float64` |
| **Total Spent** | 173 nulls, 164 ERRORs, 165 UNKNOWNs | Recomputed via $\text{Price Per Unit} \times \text{Quantity}$ (rounded to 2 decimals). | `Float64` |
| **Payment Method** | 2,579 nulls, 306 ERRORs, 293 UNKNOWNs | `ERROR` and nulls replaced with `UNKNOWN`. | `String` (`pl.Utf8`) |
| **Location** | 3,265 nulls, 358 ERRORs, 338 UNKNOWNs | `ERROR` and nulls replaced with `UNKNOWN`. | `String` (`pl.Utf8`) |
| **Transaction Date** | 159 nulls, 142 ERRORs, 159 UNKNOWNs | `ERROR` and `UNKNOWN` converted to `null`. Parsed to `YYYY-MM-DD`. | `Date` (`pl.Date`) |

---

## 📈 Cleaning Performance Metrics on Default Dataset

When applied to `dirty_cafe_sales.csv` (10,000 rows):
- **Prices Recovered**: `495`
- **Quantities Recovered**: `441`
- **Items Recovered**: `489`
- **Total Spent Recomputed**: `462`
- **ERROR strings remaining**: `0` across all 8 columns!
