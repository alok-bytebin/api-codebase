"""Simple e-commerce analysis with Pandas."""

from pathlib import Path
import pandas as pd # it helps with analysis   


def generate_reports(customers: pd.DataFrame, orders: pd.DataFrame,
                     order_items: pd.DataFrame, products: pd.DataFrame,
                     output_dir: str = "outputs") -> dict:
    """Create summary CSVs and a Markdown report; return headline metrics."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    # Check necessary fields so missing columns produce a useful errors.
    required = {
        "customers": (customers, ["customer_id", "customer_unique_id", "customer_state"]),
        "orders": (orders, ["order_id", "customer_id", "order_status"]),
        "order_items": (order_items, ["order_id", "product_id", "price"]),
        "products": (products, ["product_id", "product_category_name"]),
    }
    for name, (df, columns) in required.items():
        missing = [column for column in columns if column not in df.columns]
        if missing:
            raise ValueError(f"{name} is missing expected columns: {missing}")

    # One row per order and customer; one row per order item.
    customer_columns = ["customer_id", "customer_unique_id"]
    if "customer_state" not in orders.columns:
        customer_columns.append("customer_state")
    orders_customers = orders.merge(
        customers[customer_columns],
        on="customer_id", how="left", validate="many_to_one",
    )
    items_products = order_items.merge(
        products[["product_id", "product_category_name"]],
        on="product_id", how="left", validate="many_to_one",
    )
    item_details = items_products.merge(
        orders[["order_id", "order_status"]],
        on="order_id", how="left", validate="many_to_one",
    )
    if len(item_details) != len(order_items):
        raise ValueError("Merge changed the number of order-item rows.")

    # Keep counts at the correct level (orders rather than item rows).
    total_orders = orders["order_id"].nunique()
    purchasing_customers = orders_customers["customer_unique_id"].nunique()
    status_counts = orders["order_status"].value_counts(dropna=False).rename_axis(
        "order_status"
    ).reset_index(name="order_count")

    state_order_counts = orders_customers.groupby(
        "customer_state", dropna=False
    )["order_id"].nunique().reset_index(name="order_count").sort_values(
        "order_count", ascending=False
    )

    # Delivered order-item prices only. Excludes freight, taxes and refunds.
    delivered = item_details.loc[item_details["order_status"] == "delivered"].copy()
    delivered["price"] = pd.to_numeric(delivered["price"], errors="coerce")
    delivered_value = float(delivered["price"].sum())
    category_sales = delivered.groupby(
        "product_category_name", dropna=False
    )["price"].sum().reset_index(name="item_sales_value").sort_values(
        "item_sales_value", ascending=False
    )
    category_sales["product_category_name"] = category_sales[
        "product_category_name"
    ].fillna("Unknown")

    status_counts.to_csv(output / "order_status_summary.csv", index=False)
    state_order_counts.to_csv(output / "orders_by_customer_state.csv", index=False)
    category_sales.to_csv(output / "product_category_sales.csv", index=False)

    top_categories = category_sales.head(5)
    category_lines = "\n".join(
        f"- {row.product_category_name}: {row.item_sales_value:,.2f}"
        for row in top_categories.itertuples(index=False)
    ) or "- No delivered order items were found."
    report = f"""# AlmaBetter E-Commerce API — Analysis Report

This report was generated from the API responses when the program ran.

## Headline metrics

- Unique orders: **{total_orders:,}**
- Unique purchasing customers (`customer_unique_id`): **{purchasing_customers:,}**
- Delivered-order item sales value (sum of `price`): **{delivered_value:,.2f}**

## Top 5 product categories by delivered-order item sales value

{category_lines}

## Notes

- Values are taken from the current API responses; they are not prefilled or estimated.
- Item sales value is **not** payment revenue or profit. It excludes `freight_value`, taxes, refunds, and any accounting adjustments.
- Products/categories are grouped at order-item level. Unique orders are counted at order level to prevent double counting.
- Monetary units follow the source dataset; no currency conversion is applied.

## Generated CSV files

- `order_status_summary.csv`
- `orders_by_customer_state.csv`
- `product_category_sales.csv`
"""
    (output / "analysis_report.md").write_text(report, encoding="utf-8")
    return {"total_orders": total_orders,
            "purchasing_customers": purchasing_customers,
            "delivered_item_value": delivered_value}
