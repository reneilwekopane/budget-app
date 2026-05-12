import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import date
import uuid

DATA_DIR = Path("data")
TRANSACTIONS_FILE = DATA_DIR / "transactions.csv"
BUDGET_FILE = DATA_DIR / "budgets.csv"

CATEGORIES = [
    "Rent", "Groceries", "Transport", "Utilities", "Internet",
    "Phone", "Eating Out", "Shopping", "Health", "Education",
    "Entertainment", "Savings", "Other"
]

def ensure_data_files():
    DATA_DIR.mkdir(exist_ok=True)

    if not TRANSACTIONS_FILE.exists():
        pd.DataFrame(columns=[
            "id", "date", "type", "category", "description", "amount"
        ]).to_csv(TRANSACTIONS_FILE, index=False)

    if not BUDGET_FILE.exists():
        pd.DataFrame({
            "category": CATEGORIES,
            "monthly_limit": [0] * len(CATEGORIES)
        }).to_csv(BUDGET_FILE, index=False)


def load_transactions():
    ensure_data_files()
    df = pd.read_csv(TRANSACTIONS_FILE)

    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
    return df


def save_transactions(df):
    df.to_csv(TRANSACTIONS_FILE, index=False)


def load_budgets():
    ensure_data_files()
    df = pd.read_csv(BUDGET_FILE)
    df["monthly_limit"] = pd.to_numeric(df["monthly_limit"], errors="coerce").fillna(0)
    return df


def save_budgets(df):
    df.to_csv(BUDGET_FILE, index=False)


def get_month_data(df, selected_month):
    if df.empty:
        return df

    month_start = pd.to_datetime(selected_month).replace(day=1)
    month_end = month_start + pd.offsets.MonthEnd(1)

    return df[(df["date"] >= month_start) & (df["date"] <= month_end)]


def money(value):
    return f"R {value:,.2f}"


st.set_page_config(
    page_title="Budget App",
    page_icon="💰",
    layout="wide"
)

ensure_data_files()

st.title("Budget App")
st.caption("Track income, expenses, category budgets, and monthly savings.")

transactions = load_transactions()
budgets = load_budgets()

with st.sidebar:
    st.header("Navigation")
    page = st.radio(
        "Choose a page",
        ["Dashboard", "Add Transaction", "Monthly Budgets", "Transaction History", "About Project"]
    )

    st.divider()
    st.write("Portfolio project")
    st.write("Built with Python, Streamlit, Pandas, and CSV storage.")

if page == "Dashboard":
    st.subheader("Monthly Dashboard")

    selected_month = st.date_input(
        "Select month",
        value=date.today(),
        help="The app summarizes income and expenses for the selected month."
    )

    month_df = get_month_data(transactions, selected_month)

    income = month_df.loc[month_df["type"] == "Income", "amount"].sum() if not month_df.empty else 0
    expenses = month_df.loc[month_df["type"] == "Expense", "amount"].sum() if not month_df.empty else 0
    balance = income - expenses

    col1, col2, col3 = st.columns(3)
    col1.metric("Income", money(income))
    col2.metric("Expenses", money(expenses))
    col3.metric("Balance", money(balance))

    st.divider()

    if month_df.empty:
        st.info("No transactions for this month yet. Add your first transaction from the sidebar.")
    else:
        expense_df = month_df[month_df["type"] == "Expense"]

        left, right = st.columns(2)

        with left:
            st.markdown("### Spending by Category")
            if expense_df.empty:
                st.info("No expenses recorded for this month.")
            else:
                category_totals = (
                    expense_df.groupby("category", as_index=False)["amount"]
                    .sum()
                    .sort_values("amount", ascending=False)
                )
                st.bar_chart(category_totals, x="category", y="amount")

        with right:
            st.markdown("### Recent Transactions")
            recent = month_df.sort_values("date", ascending=False).head(8)
            st.dataframe(
                recent[["date", "type", "category", "description", "amount"]],
                use_container_width=True,
                hide_index=True
            )

        st.markdown("### Budget Progress")

        if expense_df.empty:
            st.info("No expense data available for budget comparison.")
        else:
            spent = expense_df.groupby("category", as_index=False)["amount"].sum()
            progress = budgets.merge(spent, on="category", how="left")
            progress["amount"] = progress["amount"].fillna(0)
            progress = progress[progress["monthly_limit"] > 0].copy()

            if progress.empty:
                st.info("Set monthly limits in the Monthly Budgets page to see budget progress.")
            else:
                progress["remaining"] = progress["monthly_limit"] - progress["amount"]
                progress["used_percent"] = (progress["amount"] / progress["monthly_limit"] * 100).round(1)

                for _, row in progress.iterrows():
                    st.write(f"**{row['category']}** — spent {money(row['amount'])} of {money(row['monthly_limit'])}")
                    st.progress(min(row["used_percent"] / 100, 1.0))

                    if row["remaining"] < 0:
                        st.error(f"Over budget by {money(abs(row['remaining']))}")
                    else:
                        st.caption(f"Remaining: {money(row['remaining'])}")

elif page == "Add Transaction":
    st.subheader("Add Transaction")

    with st.form("transaction_form", clear_on_submit=True):
        transaction_date = st.date_input("Date", value=date.today())
        transaction_type = st.selectbox("Type", ["Expense", "Income"])
        category = st.selectbox("Category", CATEGORIES)
        description = st.text_input("Description", placeholder="Example: groceries, salary, taxi fare")
        amount = st.number_input("Amount", min_value=0.0, step=10.0)

        submitted = st.form_submit_button("Save Transaction")

        if submitted:
            if amount <= 0:
                st.error("Amount must be greater than 0.")
            elif not description.strip():
                st.error("Please add a short description.")
            else:
                new_row = {
                    "id": str(uuid.uuid4()),
                    "date": transaction_date,
                    "type": transaction_type,
                    "category": category,
                    "description": description.strip(),
                    "amount": amount
                }

                updated = pd.concat([transactions, pd.DataFrame([new_row])], ignore_index=True)
                save_transactions(updated)
                st.success("Transaction saved successfully.")

elif page == "Monthly Budgets":
    st.subheader("Monthly Budget Limits")
    st.write("Set a monthly spending limit for each category. Use 0 if you do not want to track that category.")

    edited = st.data_editor(
        budgets,
        use_container_width=True,
        num_rows="fixed",
        column_config={
            "category": st.column_config.TextColumn("Category", disabled=True),
            "monthly_limit": st.column_config.NumberColumn("Monthly Limit", min_value=0, step=50)
        }
    )

    if st.button("Save Budget Limits"):
        save_budgets(edited)
        st.success("Budget limits saved.")

elif page == "Transaction History":
    st.subheader("Transaction History")

    if transactions.empty:
        st.info("No transactions have been added yet.")
    else:
        col1, col2, col3 = st.columns(3)

        with col1:
            filter_type = st.selectbox("Filter by type", ["All", "Income", "Expense"])

        with col2:
            filter_category = st.selectbox("Filter by category", ["All"] + CATEGORIES)

        with col3:
            search_text = st.text_input("Search description")

        filtered = transactions.copy()

        if filter_type != "All":
            filtered = filtered[filtered["type"] == filter_type]

        if filter_category != "All":
            filtered = filtered[filtered["category"] == filter_category]

        if search_text.strip():
            filtered = filtered[
                filtered["description"].str.contains(search_text.strip(), case=False, na=False)
            ]

        filtered = filtered.sort_values("date", ascending=False)

        st.dataframe(
            filtered[["date", "type", "category", "description", "amount"]],
            use_container_width=True,
            hide_index=True
        )

        csv_data = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Filtered Transactions as CSV",
            csv_data,
            "budget_transactions.csv",
            "text/csv"
        )

elif page == "About Project":
    st.subheader("About This Budget App")

    st.write("""
    This Budget App is a Python portfolio project designed to show practical skills in
    data handling, user interface development, and financial tracking.

    The app allows users to record income and expenses, set monthly category budgets,
    view spending summaries, monitor remaining budget amounts, and export transaction data.
    """)

    st.markdown("### Skills demonstrated")
    st.write("""
    - Python programming
    - Streamlit web app development
    - Pandas data processing
    - CSV-based data storage
    - Dashboard design
    - Form validation
    - Budget tracking logic
    - Portfolio project documentation
    """)

    st.markdown("### Future improvements")
    st.write("""
    - User login
    - Database storage using SQLite or PostgreSQL
    - Recurring expenses
    - Power BI dashboard export
    - Monthly PDF report generation
    - Savings goal tracking
    """)
