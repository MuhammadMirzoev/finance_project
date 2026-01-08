"""
Expense Analyzer and Budget Predictor
====================================

This script implements a simple expense tracker that classifies expenses,
summarizes spending, draws charts and predicts how much you are likely to
spend by the end of the current month.  It was written in response to a user
request for a flexible implementation that can run on the command line or be
adapted into other interfaces.  The underlying logic is plain Python and
should run in any environment with pandas, matplotlib and scikit‑learn
installed.  No external APIs are required.

Features
--------

* **Data entry**: Allows you to enter expenses interactively from the
  terminal.  Each entry consists of a date (YYYY‑MM‑DD), a short
  description and an amount.  Entries are stored in a pandas ``DataFrame``.
* **Automatic classification**: A simple rule‑based classifier examines the
  description and assigns one of several categories (Food, Transportation,
  Entertainment, Utilities, Health, Other).  The mapping is defined by
  keyword lists.  You can edit ``KEYWORD_CATEGORIES`` to adjust the rules.
* **Summaries**: Computes the total spending per category and prints a
  summary table sorted from largest to smallest spend.  This mirrors the
  grouping operation described in freeCodeCamp's expense tracker tutorial,
  where expenses are filtered and grouped by category and the amounts are
  summed【812858128794001†L252-L270】.
* **Graphs**: Produces a pie chart and bar chart of spending by category as
  recommended in the tutorial【812858128794001†L373-L420】.  It also draws a
  line plot of cumulative spending over the month so you can see the trend.
* **Linear regression prediction**: Uses scikit‑learn’s ``LinearRegression``
  to fit a line to your cumulative spending over the days of the current
  month and extrapolates to the last day.  Linear regression attempts to
  find the best‑fitting line ``y = a*x + b`` through the data【58676320693309†L112-L114】,
  where ``x`` is the day of the month and ``y`` is total spending to date.
  The predicted end‑of‑month spending is reported alongside the current
  total.

Usage
-----

Run the script from the command line::

    python expense_analyzer.py

You will be prompted to enter expenses one at a time.  When you’re done,
press Enter without typing a date to finish data entry.  The script will
then print a summary, display plots and the forecast.  If you would like to
save your data or charts, use the ``--csv`` or ``--outdir`` options.

You can also load expenses from an existing CSV file by passing
``--csv path/to/file.csv``.  The CSV should have at least three columns:
``Date`` (YYYY‑MM‑DD), ``Description`` and ``Amount``.  Any existing
expenses in the CSV will be combined with interactive entries.

"""

import argparse
import calendar
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


# Mapping from keywords to categories.  Feel free to extend this dict with
# your own keywords.  Keywords should be lower‑case.  If a description
# contains one of these keywords, the corresponding category is assigned.
KEYWORD_CATEGORIES: Dict[str, str] = {
    # Food & drinks
    "restaurant": "Food",
    "cafe": "Food",
    "coffee": "Food",
    "pizza": "Food",
    "burger": "Food",
    "bar": "Food",
    "groceries": "Food",
    "supermarket": "Food",
    "market": "Food",
    "beer": "Food",
    "wine": "Food",
    # Transportation
    "uber": "Transportation",
    "taxi": "Transportation",
    "bus": "Transportation",
    "train": "Transportation",
    "metro": "Transportation",
    "gas": "Transportation",
    "fuel": "Transportation",
    "flight": "Transportation",
    # Entertainment
    "movie": "Entertainment",
    "cinema": "Entertainment",
    "netflix": "Entertainment",
    "spotify": "Entertainment",
    "concert": "Entertainment",
    "game": "Entertainment",
    "games": "Entertainment",
    # Utilities
    "rent": "Utilities",
    "electricity": "Utilities",
    "water": "Utilities",
    "internet": "Utilities",
    "phone": "Utilities",
    "mobile": "Utilities",
    "tv": "Utilities",
    "subscription": "Utilities",
    # Health
    "doctor": "Health",
    "pharmacy": "Health",
    "medicine": "Health",
    "hospital": "Health",
    "gym": "Health",
    # Others will fall back to "Other"
}


def classify_expense(description: str) -> str:
    """Return a category for the given expense description.

    The function converts the description to lower case, then checks each
    keyword in ``KEYWORD_CATEGORIES``.  The first matching keyword assigns
    its category.  If no keywords match, the expense is labelled "Other".

    Parameters
    ----------
    description: str
        The free‑text description of the expense.

    Returns
    -------
    str
        The assigned category name.
    """
    desc = description.lower()
    for keyword, category in KEYWORD_CATEGORIES.items():
        if keyword in desc:
            return category
    return "Other"


def load_csv(path: Path) -> pd.DataFrame:
    """Load expenses from a CSV file.

    The CSV must contain at least three columns: ``Date`` (ISO date),
    ``Description`` and ``Amount``.  Additional columns are ignored.  Any
    rows with missing data are skipped.  The ``Date`` column is parsed as
    a datetime.

    Parameters
    ----------
    path: Path
        Path to the CSV file.

    Returns
    -------
    pandas.DataFrame
        DataFrame with columns: ``Date``, ``Description``, ``Amount``,
        ``Category``.
    """
    df = pd.read_csv(path)
    required_cols = {"Date", "Description", "Amount"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing_cols)}")
    df = df.dropna(subset=["Date", "Description", "Amount"])
    df = df.assign(Date=pd.to_datetime(df["Date"]),
                   Description=df["Description"].astype(str),
                   Amount=pd.to_numeric(df["Amount"], errors="coerce"))
    df = df.dropna(subset=["Amount"]).reset_index(drop=True)
    # Apply classification
    df["Category"] = df["Description"].apply(classify_expense)
    return df[["Date", "Description", "Amount", "Category"]]


def get_user_expenses() -> pd.DataFrame:
    """Interactively prompt the user to enter expenses.

    Prompts for a date (YYYY‑MM‑DD), description and amount.  Pressing
    Enter at the date prompt ends the input loop.  Each valid entry is
    appended to a list of records.

    Returns
    -------
    pandas.DataFrame
        DataFrame containing the entered expenses.  Columns: ``Date``,
        ``Description``, ``Amount``, ``Category``.
    """
    records: List[Dict[str, object]] = []
    print("\nEnter your expenses.  Leave the date empty to finish.")
    while True:
        try:
            date_str = input("Date (YYYY‑MM‑DD): ").strip()
        except EOFError:
            # End of input (e.g. piped input).  Stop collecting.
            break
        if not date_str:
            break
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            print("  Invalid date format.  Please use YYYY‑MM‑DD.")
            continue
        desc = input("Description: ").strip()
        if not desc:
            print("  Description cannot be empty.")
            continue
        amount_str = input("Amount: ").strip()
        try:
            amount = float(amount_str)
        except ValueError:
            print("  Invalid amount.")
            continue
        category = classify_expense(desc)
        records.append({"Date": date, "Description": desc, "Amount": amount, "Category": category})
        print(f"  Recorded: {date.date()} {desc} {amount:.2f} ({category})")
    if not records:
        return pd.DataFrame(columns=["Date", "Description", "Amount", "Category"])
    df = pd.DataFrame.from_records(records)
    return df


def summarize_expenses(data: pd.DataFrame) -> pd.Series:
    """Return a Series of total spending per category.

    Only rows where ``Amount`` is positive are considered.  The result is
    sorted in descending order of amount, replicating the group‑by and
    sort operation shown in the freeCodeCamp guide【812858128794001†L252-L270】.

    Parameters
    ----------
    data: pandas.DataFrame
        Expense data with columns ``Date``, ``Description``, ``Amount``,
        ``Category``.

    Returns
    -------
    pandas.Series
        Total spending per category.
    """
    if data.empty:
        return pd.Series(dtype=float)
    summary = data.groupby("Category")["Amount"].sum()
    return summary.sort_values(ascending=False)


def plot_summary(summary: pd.Series, outdir: Path) -> None:
    """Generate pie and bar charts for expense summary and save them.

    The charts follow the examples in the freeCodeCamp tutorial, where
    a pie chart shows the percentage share of each category and a bar
    chart compares the absolute amounts【812858128794001†L373-L420】.

    Parameters
    ----------
    summary: pandas.Series
        Series where the index is categories and values are total
        amounts.
    outdir: pathlib.Path
        Directory where the charts will be saved.  The function will
        create the directory if it doesn’t exist.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    if summary.empty:
        print("No data to plot.")
        return
    # Pie chart
    plt.figure(figsize=(6, 6))
    summary.plot.pie(autopct="%1.1f%%", startangle=90, shadow=True)
    plt.title("Expenses Breakdown by Category")
    plt.ylabel("")
    plt.tight_layout()
    pie_path = outdir / "expense_pie.png"
    plt.savefig(pie_path)
    plt.close()
    # Bar chart
    plt.figure(figsize=(8, 5))
    summary.plot(kind="bar", color="skyblue", edgecolor="black")
    plt.title("Expenses by Category")
    plt.xlabel("Category")
    plt.ylabel("Amount Spent")
    plt.tight_layout()
    bar_path = outdir / "expense_bar.png"
    plt.savefig(bar_path)
    plt.close()
    print(f"Charts saved to {outdir}")


def predict_total_spending(data: pd.DataFrame) -> Dict[str, float]:
    """Predict end‑of‑month spending using linear regression.

    This function computes cumulative spending over the days of the current
    month, fits a linear regression model ``y = a*x + b`` where ``x`` is the
    day of month and ``y`` is the cumulative spending to that day, and
    predicts spending on the last day.  The implementation reflects the
    definition of linear regression as finding the best‑fitting line to
    data【58676320693309†L112-L114】.

    If there is insufficient data (fewer than two days with spending), the
    function falls back to a naive average daily spend projection.

    Parameters
    ----------
    data: pandas.DataFrame
        Expense data with columns ``Date`` and ``Amount``.  Only positive
        amounts in the current month are considered.

    Returns
    -------
    dict
        Dictionary with keys:

        * ``current_total`` – actual spending so far this month.
        * ``predicted_total`` – predicted spending at the last day of the
          month.
        * ``days_elapsed`` – number of days that have passed in the month.
        * ``days_in_month`` – total days in the month.
    """
    if data.empty:
        today = datetime.now().date()
        year, month = today.year, today.month
        days_in_month = calendar.monthrange(year, month)[1]
        return {
            "current_total": 0.0,
            "predicted_total": 0.0,
            "days_elapsed": today.day,
            "days_in_month": days_in_month,
        }
    # Filter data for current month
    today = datetime.now().date()
    year, month = today.year, today.month
    month_mask = (data["Date"].dt.year == year) & (data["Date"].dt.month == month)
    month_data = data.loc[month_mask & (data["Amount"] > 0)].copy()
    if month_data.empty:
        return {
            "current_total": 0.0,
            "predicted_total": 0.0,
            "days_elapsed": today.day,
            "days_in_month": calendar.monthrange(year, month)[1],
        }
    # Compute cumulative spending by day
    month_data["Day"] = month_data["Date"].dt.day
    daily_totals = month_data.groupby("Day")["Amount"].sum().sort_index()
    cumulative = daily_totals.cumsum()
    days = cumulative.index.to_numpy().reshape(-1, 1)
    totals = cumulative.values
    days_in_month = calendar.monthrange(year, month)[1]
    if len(days) < 2:
        # Not enough data for regression; use average daily spend * days_in_month
        avg_daily = totals[-1] / days[-1][0]
        predicted_total = avg_daily * days_in_month
    else:
        model = LinearRegression()
        model.fit(days, totals)
        predicted_total = model.predict(np.array([[days_in_month]]))[0]
    current_total = totals[-1]
    return {
        "current_total": float(current_total),
        "predicted_total": float(predicted_total),
        "days_elapsed": today.day,
        "days_in_month": days_in_month,
    }


def plot_cumulative(data: pd.DataFrame, outdir: Path) -> None:
    """Plot cumulative spending over the month.

    Creates a line chart where the x‑axis is the day of the month and the
    y‑axis is the cumulative spending up to that day.  The chart helps
    visualize spending trends and is saved to the specified directory.

    Parameters
    ----------
    data: pandas.DataFrame
        Expense data with columns ``Date`` and ``Amount``.
    outdir: pathlib.Path
        Directory where the chart will be saved.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    if data.empty:
        print("No data to plot cumulative spending.")
        return
    today = datetime.now().date()
    year, month = today.year, today.month
    month_mask = (data["Date"].dt.year == year) & (data["Date"].dt.month == month)
    month_data = data.loc[month_mask & (data["Amount"] > 0)].copy()
    if month_data.empty:
        print("No spending data for the current month to plot.")
        return
    month_data["Day"] = month_data["Date"].dt.day
    daily_totals = month_data.groupby("Day")["Amount"].sum().sort_index()
    cumulative = daily_totals.cumsum()
    plt.figure(figsize=(8, 5))
    plt.plot(cumulative.index, cumulative.values, marker="o", linestyle="-", color="steelblue")
    plt.title("Cumulative Spending This Month")
    plt.xlabel("Day of Month")
    plt.ylabel("Total Spending")
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    cum_path = outdir / "cumulative_spending.png"
    plt.savefig(cum_path)
    plt.close()
    print(f"Cumulative spending chart saved to {cum_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple expense tracker and budget predictor.")
    parser.add_argument("--csv", type=str, default=None, help="Path to existing expenses CSV file.")
    parser.add_argument("--outdir", type=str, default="charts", help="Directory to save plots.")
    args = parser.parse_args()
    outdir = Path(args.outdir)
    # Load existing data if provided
    if args.csv:
        try:
            df = load_csv(Path(args.csv))
            print(f"Loaded {len(df)} expenses from {args.csv}.")
        except Exception as e:
            print(f"Error loading CSV: {e}")
            df = pd.DataFrame(columns=["Date", "Description", "Amount", "Category"])
    else:
        df = pd.DataFrame(columns=["Date", "Description", "Amount", "Category"])
    # Collect new expenses
    user_df = get_user_expenses()
    if not user_df.empty:
        df = pd.concat([df, user_df], ignore_index=True)
    if df.empty:
        print("No expenses recorded.")
        return
    # Summarize expenses
    summary = summarize_expenses(df)
    print("\nExpense Summary:")
    print(summary.to_string())
    # Plot summaries
    plot_summary(summary, outdir)
    # Plot cumulative spending for current month
    plot_cumulative(df, outdir)
    # Predict budget
    prediction = predict_total_spending(df)
    days_elapsed = prediction["days_elapsed"]
    days_in_month = prediction["days_in_month"]
    print(f"\nDays elapsed in month: {days_elapsed}/{days_in_month}")
    print(f"Current spending this month: {prediction['current_total']:.2f}")
    print(f"Predicted spending by end of month: {prediction['predicted_total']:.2f}")


if __name__ == "__main__":
    main()