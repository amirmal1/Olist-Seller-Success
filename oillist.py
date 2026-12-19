import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, dcc, html, dash_table
from pathlib import Path

FOLDER = Path(r"I:\OneDrive\Documents\data\archive")

customers = pd.read_csv(FOLDER/ "olist_customers_dataset.csv")
print(customers.shape)
order_items = pd.read_csv(FOLDER/ "olist_order_items_dataset.csv", parse_dates=["shipping_limit_date"])
print(order_items.shape)
sellers = pd.read_csv(FOLDER/ "olist_sellers_dataset.csv")
print(sellers.shape)
orders = pd.read_csv(
    FOLDER / "olist_orders_dataset.csv", 
    parse_dates=["order_purchase_timestamp", "order_delivered_carrier_date"],
)

reviews = pd.read_csv(FOLDER/ "olist_order_reviews_dataset.csv")

order_reviews = reviews.groupby("order_id", as_index=False)["review_score"].mean()
print(order_reviews.shape)

orders_small = orders[["order_id", "order_status", "order_purchase_timestamp", "order_delivered_carrier_date"]]
items_small = order_items[["order_id", "seller_id", "price", "shipping_limit_date"]]
sellers_small = sellers[["seller_id", "seller_state"]]

items = items_small.merge(sellers_small, on="seller_id", how="left")
items_dates = items.merge(orders_small, on="order_id", how="left")

seller_orders = items[["order_id", "seller_id"]].drop_duplicates()
print(seller_orders.shape)

seller_reviews = seller_orders.merge(order_reviews, on="order_id", how="left")
print(seller_reviews.shape)



seller_scores = seller_reviews.groupby("seller_id", as_index=False).agg(
    avg_review=("review_score", "mean"),
    orders=("order_id", "nunique")
)

print(seller_scores.shape)
print(seller_scores.head())

items_dates["month"] = items_dates["order_purchase_timestamp"].dt.strftime("%Y-%m")

shipped = items_dates[items_dates["order_delivered_carrier_date"].notna()].copy()

print(shipped.columns)

shipped["late"] = shipped["order_delivered_carrier_date"]> shipped ["shipping_limit_date"]
print(len(shipped), shipped["late"].mean() * 100)

late_share = shipped["late"].mean() * 100

seller_late = shipped.groupby("seller_id", as_index=False).agg(
    late_rate=("late", "mean"),
    orders=("order_id", "nunique"),
)

seller_late["late_rate"] = seller_late["late_rate"] * 100
print(seller_late.shape)

late_sellers = seller_late[seller_late["orders"] >=10]
late_sellers = late_sellers.sort_values("late_rate", ascending=False)

late_sellers["late_rate"] = late_sellers["late_rate"].round(1)

print(len(late_sellers))
print(late_sellers.head(10))

month_sales = items_dates.groupby("month", as_index=False)["price"].sum()
month_sales = month_sales[(month_sales["month"] >= "2017-01") & (month_sales["month"] <= "2018-08")]

month_sales["growth"] = month_sales["price"].pct_change() * 100

sales_2017 = month_sales[month_sales["month"].between("2017-01", "2017-08")]["price"].sum()
sales_2018 = month_sales[month_sales["month"].between("2018-01", "2018-08")]["price"].sum()
year_growth = (sales_2018 - sales_2017) / sales_2017 * 100

month_sales["year"] = month_sales["month"].str[:4]
month_sales["month_number"]= month_sales["month"].str[5:]
print(year_growth)
print(month_sales)
print(items_dates.shape)

print(items.shape)
print(items["price"].sum())

sellers_sales = items.groupby(["seller_id", "seller_state"], as_index=False)["price"].sum()
top_sellers = sellers_sales.sort_values("price", ascending=False).head(10)

print(sellers_sales.shape)
print(top_sellers)

seller_health = sellers_sales.merge(seller_scores, on="seller_id", how="left")
seller_health = seller_health.merge(seller_late[["seller_id", "late_rate"]], on="seller_id", how="left")
print(seller_health.shape)
print(seller_health.head())

health = seller_health[seller_health["orders"] >= 10].copy()
health["late_points"] = 100 - health["late_rate"]
health["review_points"] = (health["avg_review"] - 1) / 4 * 100

late_weight = 0.5
review_weight = 1 - late_weight
health["score"] = health["late_points"] * late_weight + health["review_points"] * review_weight

print(health["score"].describe())

def health_group(score):
    if score < 70:
        return "At risk"
    elif score < 85:
        return "Watch"
    else:
        return "Healthy"

health["group"] = health["score"].apply(health_group)
print(health["group"].value_counts())
group_counts = health["group"].value_counts().reset_index()
print(group_counts)

at_risk_count = (health["group"] == "At risk").sum()

at_risk = health[health["group"] == "At risk"].sort_values("price", ascending= False)
at_risk = at_risk[["seller_id", "seller_state", "price", "orders", "avg_review", "late_rate", "score"]].round(1)

total_sales = items["price"].sum()
number_of_sellers = len(sellers_sales)

state_sales = items.groupby("seller_state", as_index=False)["price"].sum()
state_sales = state_sales.sort_values("price", ascending=False)

#fig_states = px.bar(state_sales, x="seller_state", y="price", title = "Sales per seller state", labels= {"seller_state": "Seller state", "price": "Sales (R$)"},)
fig_states = px.bar(
    state_sales,
    x="price",
    y="seller_state",
    orientation='h',
    height=600,
    title="Sales per seller state",
    labels={"seller_state": "Seller state", "price": "Sales (R$)"},
)
fig_states.update_yaxes(autorange="reversed")

app = Dash(__name__)

fig_month = px.line(
    month_sales,
    x="month",
    y="price",
    title="sales per month",
    labels={"month": "Month", "price": "Sales (R$)"},
)

fig_years = px.line(
    month_sales,
    x="month_number",
    y="price",
    color = "year",
    markers=True,
    title="Sales per month:2017 and 2018",
    labels={"month_number": "Month", "price": "Sales (R$)", "year": "Year"},
)

fig_groups = px.bar(
    group_counts,
    x="group",
    y="count",
    color="group",
    color_discrete_map={"Healthy": "green", "Watch": "orange", "At risk": "red"},
    title="Sellers by health group (10 or more orders)",
    labels={"group": "Health group", "count": "Number of sellers"},

)

CARD_STYLE = {
    "backgroundColor": "white",
    "border": "1px solid #ddd",
    "borderRadius": "8px",
    "padding": "16px",
    "flex": "1",
    "minWidth": "168px",

}

def kpi_card(title, value):
    return html.Div([
        html.P(title, style={"margin": "0", "color": "#666"}),
        html.H2(value, style={"margin": "0"})
    ], style=CARD_STYLE)

app.layout = html.Div([
    html.H1("Olist Seller Success"),
    #html.P(f"Total sales: R$ {total_sales:,.0f}"),
    #html.P(f"Items shipped late: {late_share:.1f}%"),
    #html.P(f"Number of sellers: {number_of_sellers:,.0f}"),
    #html.P(f"Growth, Jan-Aug 2018 compared with Jan-Aug 2017: {year_growth:.0f}%"),
    #html.P(f"Sellers at risk: {at_risk_count}"),
    html.Div([
    kpi_card("Total sales", f"R$ {total_sales:,.0f}"),
    kpi_card("Growth, Jan-Aug 2018 vs 2017", f"{year_growth:.0f}%"),
    kpi_card("Sellers at risk", f"{at_risk_count}"),
    kpi_card("Items shipped late", f"{late_share:.1f}%"),
    kpi_card("Number of sellers", f"{number_of_sellers:,.0f}")
    ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),

    dcc.Graph(figure=fig_years),

    dcc.Graph(figure=fig_groups),

    html.H2("Biggest sellers at risk"),
    dash_table.DataTable(at_risk.head(10).to_dict("records")),

    html.H2("Top 10 sellers"),

    

   

    dcc.Dropdown(options=sorted(items["seller_state"].unique()), id="state-choice"),
    dash_table.DataTable(top_sellers.to_dict("records"), id="top-table"),

 html.H2('Sellers who ship late most often'),
dash_table.DataTable(late_sellers.head(10).to_dict("records")),
   
    
    
    dcc.Graph(figure=fig_states),

    dcc.Dropdown(
        options=list(month_sales["month"]),
        value="2018-08",
        clearable=False,
        id="month-choice",
    ),
    html.P(id="month-text"),

    dcc.Graph(figure=fig_month),
    
    ], style={"fontFamily": "Arial", "maxWidth": "1200px", "margin": "0 auto", "padding": "20px"})

@app.callback(
    Output("top-table", "data"),
    Input("state-choice", "value"),
)
def update_table(state):
    if state is None:
        chosen = sellers_sales
    else:
        chosen = sellers_sales[sellers_sales["seller_state"] == state]
    top = chosen.sort_values("price", ascending=False).head(10)
    return top.to_dict("records")

@app.callback(
    Output("month-text", "children"),
    Input("month-choice", "value"),
)
def update_month(month):
    row = month_sales[month_sales["month"] == month].iloc[0]
    return f"sales: R$ {row['price']:,.0f}, change from the month before: {row['growth']:.1f}%"


if __name__ == "__main__":
    app.run(debug=True)