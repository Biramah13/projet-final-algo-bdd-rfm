import os
from io import StringIO
from datetime import datetime
from urllib.parse import quote_plus

import dash
import pandas as pd
import plotly.express as px
from dash import Input, Output, dash_table, dcc, html
from dotenv import load_dotenv
from sqlalchemy import create_engine


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

SEGMENT_COLORS = {
    "Champions": "#2563eb",
    "Clients fideles": "#16a34a",
    "Clients a potentiel": "#f59e0b",
    "Clients a risque": "#dc2626",
    "Clients perdus": "#64748b",
}

CURRENCIES = {
    "USD": {"column": "monetary_usd", "label": "USD", "symbol": "$"},
    "EUR": {"column": "monetary_eur", "label": "EUR", "symbol": "€"},
}

SEGMENT_ACTIONS = {
    "Champions": "Programme VIP, avant-premieres et offres premium.",
    "Clients fideles": "Cross-sell, abonnement ou offre de fidelite.",
    "Clients a potentiel": "Relance personnalisee avec incentive limite.",
    "Clients a risque": "Campagne retention avec remise ou rappel panier.",
    "Clients perdus": "Campagne win-back et message de retour.",
}


def get_database_url() -> str:
    db_host = os.getenv("DB_HOST")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_name = os.getenv("DB_NAME")
    db_port = os.getenv("DB_PORT", "3306")

    if not all([db_host, db_user, db_password, db_name]):
        raise ValueError(
            "Variables d'environnement DB_HOST, DB_USER, DB_PASSWORD, DB_NAME doivent etre definies."
        )

    encoded_password = quote_plus(db_password)
    return f"mysql+mysqlconnector://{db_user}:{encoded_password}@{db_host}:{db_port}/{db_name}"


def get_engine():
    return create_engine(get_database_url(), pool_pre_ping=True)


def load_rfm_data() -> pd.DataFrame:
    query = """
        SELECT
            customer_id,
            customer_name,
            email,
            last_order_date,
            recency,
            frequency,
            monetary_eur,
            monetary_usd,
            r_score,
            f_score,
            m_score,
            segment
        FROM rfm_results
    """
    df = pd.read_sql(query, get_engine())
    return prepare_data(df)


def prepare_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    numeric_columns = [
        "recency",
        "frequency",
        "monetary_eur",
        "monetary_usd",
        "r_score",
        "f_score",
        "m_score",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0)

    df["last_order_date"] = pd.to_datetime(df["last_order_date"], errors="coerce")
    df["segment"] = df["segment"].fillna("Non classe")
    df["rfm_score"] = df[["r_score", "f_score", "m_score"]].sum(axis=1)
    return df


def currency_column(currency: str) -> str:
    return CURRENCIES.get(currency, CURRENCIES["USD"])["column"]


def currency_label(currency: str) -> str:
    return CURRENCIES.get(currency, CURRENCIES["USD"])["label"]


def filter_data(df: pd.DataFrame, selected_segments, min_monetary: float, currency: str) -> pd.DataFrame:
    amount_column = currency_column(currency)
    filtered = df[df[amount_column] >= min_monetary]

    if selected_segments:
        filtered = filtered[filtered["segment"].isin(selected_segments)]

    return filtered


def format_money(value: float, currency: str) -> str:
    return f"{value:,.2f} {currency_label(currency)}".replace(",", " ")


def extract_clicked_segment(click_data):
    if not click_data or not click_data.get("points"):
        return None

    point = click_data["points"][0]
    custom_data = point.get("customdata") or []
    if custom_data:
        return custom_data[0]

    x_value = point.get("x")
    if isinstance(x_value, str):
        return x_value

    return None


def build_empty_figure(title: str):
    fig = px.scatter(title=title)
    fig.update_layout(template="plotly_white", annotations=[{
        "text": "Aucune donnee disponible avec ces filtres",
        "xref": "paper",
        "yref": "paper",
        "x": 0.5,
        "y": 0.5,
        "showarrow": False,
        "font": {"size": 15, "color": "#64748b"},
    }])
    return fig


def style_figure(fig, height=360):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin={"l": 32, "r": 20, "t": 56, "b": 32},
        font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#0f172a"},
        title={"font": {"size": 17, "color": "#0f172a"}},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        hovermode="x unified",
        legend_title_text="",
    )
    fig.update_xaxes(showgrid=False, linecolor="#e2e8f0")
    fig.update_yaxes(gridcolor="#e2e8f0", zerolinecolor="#cbd5e1")
    return fig


def create_figures(df: pd.DataFrame, currency: str):
    amount_column = currency_column(currency)
    amount_label = currency_label(currency)

    if df.empty:
        return (
            build_empty_figure("Repartition des clients"),
            build_empty_figure("Chiffre d'affaires par segment"),
            build_empty_figure("Matrice RFM"),
            build_empty_figure("Top clients"),
        )

    segment_count = (
        df["segment"]
        .value_counts()
        .rename_axis("segment")
        .reset_index(name="clients")
        .sort_values("clients", ascending=False)
    )
    fig_segment = px.bar(
        segment_count,
        x="segment",
        y="clients",
        color="segment",
        color_discrete_map=SEGMENT_COLORS,
        text="clients",
        custom_data=["segment"],
        title="Repartition des clients par segment",
    )
    fig_segment.update_traces(textposition="outside", marker_line_width=0)
    fig_segment = style_figure(fig_segment)

    revenue_by_segment = (
        df.groupby("segment", as_index=False)
        .agg(amount=(amount_column, "sum"), clients=("customer_id", "nunique"))
        .sort_values("amount", ascending=False)
    )
    fig_revenue = px.bar(
        revenue_by_segment,
        x="segment",
        y="amount",
        color="segment",
        color_discrete_map=SEGMENT_COLORS,
        text=revenue_by_segment["amount"].map(lambda value: f"{value:.1f}"),
        custom_data=["segment"],
        hover_data={"clients": True, "amount": ":.2f", "segment": False},
        title="Chiffre d'affaires par segment",
        labels={"amount": amount_label, "segment": ""},
    )
    fig_revenue.update_traces(textposition="outside", marker_line_width=0)
    fig_revenue = style_figure(fig_revenue)

    fig_matrix = px.scatter(
        df,
        x="recency",
        y=amount_column,
        size="frequency",
        color="segment",
        color_discrete_map=SEGMENT_COLORS,
        custom_data=["segment"],
        hover_name="customer_name",
        hover_data={
            "frequency": True,
            "rfm_score": True,
            amount_column: ":.2f",
            "recency": True,
            "segment": True,
        },
        title="Matrice RFM : recence, frequence et montant",
        labels={
            "recency": "Jours depuis derniere commande",
            amount_column: f"Montant {amount_label}",
            "frequency": "Frequence",
        },
    )
    fig_matrix.update_traces(marker={"opacity": 0.82, "line": {"width": 1, "color": "#ffffff"}})
    fig_matrix = style_figure(fig_matrix, height=430)

    top_clients = df.nlargest(10, amount_column).sort_values(amount_column, ascending=True)
    fig_top_clients = px.bar(
        top_clients,
        x=amount_column,
        y="customer_name",
        orientation="h",
        color="segment",
        color_discrete_map=SEGMENT_COLORS,
        custom_data=["segment"],
        hover_data={"frequency": True, "recency": True, "segment": True, amount_column: ":.2f"},
        title="Top 10 clients par montant depense",
        labels={amount_column: amount_label, "customer_name": ""},
    )
    fig_top_clients = style_figure(fig_top_clients, height=430)

    return fig_segment, fig_revenue, fig_matrix, fig_top_clients


def build_kpis(df: pd.DataFrame, currency: str):
    amount_column = currency_column(currency)
    total_revenue = df[amount_column].sum()
    total_customers = df["customer_id"].nunique()
    average_basket = df[amount_column].mean() if not df.empty else 0
    at_risk = df[df["segment"] == "Clients a risque"]["customer_id"].nunique()
    best_segment = (
        df.groupby("segment")[amount_column].sum().idxmax()
        if not df.empty
        else "-"
    )

    return [
        ("Chiffre d'affaires", format_money(total_revenue, currency), "Total genere par les clients filtres"),
        ("Clients", f"{total_customers}", "Nombre de clients uniques"),
        ("Panier moyen", format_money(average_basket, currency), "Moyenne du montant client"),
        ("A risque", f"{at_risk}", "Clients a prioriser en retention"),
        ("Segment leader", best_segment, "Segment qui genere le plus de revenu"),
    ]


def make_kpi_card(title, value, caption):
    return html.Div(
        [
            html.P(title, className="kpi-title"),
            html.H2(value, className="kpi-value"),
            html.P(caption, className="kpi-caption"),
        ],
        className="kpi-card",
    )


def build_revenue_cards(df: pd.DataFrame, currency: str):
    if df.empty:
        return [
            html.Div(
                [
                    html.P("Aucun segment", className="revenue-segment"),
                    html.H3(format_money(0, currency)),
                    html.P("0 client", className="revenue-meta"),
                ],
                className="revenue-card",
            )
        ]

    amount_column = currency_column(currency)
    total_revenue = df[amount_column].sum()
    summary = (
        df.groupby("segment", as_index=False)
        .agg(revenue=(amount_column, "sum"), clients=("customer_id", "nunique"))
        .sort_values("revenue", ascending=False)
    )

    cards = []
    for row in summary.itertuples(index=False):
        share = (row.revenue / total_revenue * 100) if total_revenue else 0
        cards.append(
            html.Div(
                [
                    html.P(row.segment, className="revenue-segment"),
                    html.H3(format_money(row.revenue, currency)),
                    html.P(f"{row.clients} client(s) | {share:.0f}% du CA", className="revenue-meta"),
                ],
                className="revenue-card",
                style={"borderTopColor": SEGMENT_COLORS.get(row.segment, "#64748b")},
            )
        )
    return cards


def make_graph_card(graph_id):
    return html.Div(dcc.Graph(id=graph_id, config={"displayModeBar": False, "responsive": True}), className="chart-card")


def dataframe_to_records(df: pd.DataFrame, currency: str):
    amount_column = currency_column(currency)
    table_df = df.sort_values(amount_column, ascending=False).head(12).copy()
    table_df["amount"] = table_df[amount_column].map(lambda value: round(value, 2))
    table_df["last_order_date"] = table_df["last_order_date"].dt.strftime("%Y-%m-%d").fillna("-")
    return table_df[
        ["customer_name", "segment", "frequency", "recency", "amount", "rfm_score", "last_order_date"]
    ].to_dict("records")


def table_columns(currency: str):
    return [
        {"name": "Client", "id": "customer_name"},
        {"name": "Segment", "id": "segment"},
        {"name": "Frequence", "id": "frequency", "type": "numeric"},
        {"name": "Recence", "id": "recency", "type": "numeric"},
        {"name": f"Montant {currency_label(currency)}", "id": "amount", "type": "numeric"},
        {"name": "Score RFM", "id": "rfm_score", "type": "numeric"},
        {"name": "Derniere commande", "id": "last_order_date"},
    ]


def build_action_cards(df: pd.DataFrame, currency: str):
    if df.empty:
        return [
            html.Div(
                [
                    html.H3("Aucune action disponible"),
                    html.P("Elargis les filtres pour retrouver des clients a activer."),
                ],
                className="action-card",
            )
        ]

    amount_column = currency_column(currency)
    summary = (
        df.groupby("segment", as_index=False)
        .agg(clients=("customer_id", "nunique"), revenue=(amount_column, "sum"))
        .sort_values(["clients", "revenue"], ascending=False)
        .head(4)
    )

    cards = []
    for row in summary.itertuples(index=False):
        action = SEGMENT_ACTIONS.get(row.segment, "Analyser le comportement et definir une action ciblee.")
        cards.append(
            html.Div(
                [
                    html.P(row.segment, className="action-segment"),
                    html.H3(action),
                    html.P(
                        f"{row.clients} client(s) | {format_money(row.revenue, currency)}",
                        className="action-meta",
                    ),
                ],
                className="action-card",
            )
        )
    return cards


load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

app = dash.Dash(__name__, assets_folder=ASSETS_DIR)
app.title = "Dashboard RFM e-commerce"

app.layout = html.Div(
    [
        dcc.Store(id="rfm-store"),
        dcc.Interval(id="auto-refresh", interval=60_000, n_intervals=0),
        html.Div(
            [
                html.Div(
                    [
                        html.P("Segmentation client", className="eyebrow"),
                        html.H1("Dashboard RFM e-commerce"),
                        html.P(
                            "Analyse dynamique de la recence, frequence et valeur client pour piloter les actions marketing.",
                            className="hero-copy",
                        ),
                    ],
                    className="hero-text",
                ),
                html.Div(
                    [
                        html.Button("Actualiser", id="refresh-button", n_clicks=0, className="refresh-button"),
                        html.P(id="last-refresh", className="refresh-state"),
                    ],
                    className="hero-actions",
                ),
            ],
            className="hero",
        ),
        html.Div(id="kpi-grid", className="kpi-grid"),
        html.Div(
            [
                html.Div(
                    [
                        html.H2("Chiffre d'affaires par segment"),
                        html.P("Vue detaillee du CA pour chaque segment actif.", className="section-caption"),
                    ],
                    className="section-header",
                ),
                html.Div(id="segment-revenue-cards", className="revenue-grid"),
            ],
            className="segment-revenue-panel",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Label("Devise", className="filter-label"),
                        dcc.RadioItems(
                            id="currency-radio",
                            options=[
                                {"label": "USD", "value": "USD"},
                                {"label": "EUR", "value": "EUR"},
                            ],
                            value="USD",
                            inline=True,
                            className="currency-radio",
                        ),
                    ],
                    className="filter-block currency-block",
                ),
                html.Div(
                    [
                        html.Label("Segments", className="filter-label"),
                        dcc.Dropdown(
                            id="segment-dropdown",
                            multi=True,
                            placeholder="Tous les segments",
                            className="segment-dropdown",
                        ),
                    ],
                    className="filter-block filter-wide",
                ),
                html.Div(
                    [
                        html.Label("Montant minimum", className="filter-label"),
                        dcc.Slider(
                            id="monetary-slider",
                            min=0,
                            max=1,
                            value=0,
                            step=1,
                            tooltip={"placement": "bottom", "always_visible": False},
                            marks={0: "0"},
                        ),
                    ],
                    className="filter-block",
                ),
            ],
            className="filters",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.H2("Actions recommandees"),
                        html.P("Suggestions marketing calculees selon les filtres actifs.", className="section-caption"),
                    ],
                    className="section-header",
                ),
                html.Div(id="action-cards", className="action-grid"),
            ],
            className="actions-panel",
        ),
        html.Div(
            [
                make_graph_card("segment-chart"),
                make_graph_card("revenue-chart"),
                make_graph_card("matrix-chart"),
                make_graph_card("top-clients-chart"),
            ],
            className="charts-grid",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.H2("Clients prioritaires"),
                        html.P("Les 12 clients les plus importants selon les filtres actifs.", className="section-caption"),
                    ],
                    className="section-header",
                ),
                dash_table.DataTable(
                    id="clients-table",
                    page_size=12,
                    sort_action="native",
                    columns=table_columns("USD"),
                    style_as_list_view=True,
                    style_cell={
                        "fontFamily": "Inter, Segoe UI, Arial, sans-serif",
                        "fontSize": "14px",
                        "padding": "14px 12px",
                        "border": "0",
                        "backgroundColor": "#ffffff",
                        "color": "#0f172a",
                    },
                    style_header={
                        "backgroundColor": "#f8fafc",
                        "fontWeight": "700",
                        "color": "#475569",
                        "border": "0",
                    },
                    style_data_conditional=[
                        {
                            "if": {"filter_query": "{segment} = 'Clients a risque'", "column_id": "segment"},
                            "color": "#dc2626",
                            "fontWeight": "700",
                        },
                        {
                            "if": {"filter_query": "{segment} = 'Champions'", "column_id": "segment"},
                            "color": "#2563eb",
                            "fontWeight": "700",
                        },
                    ],
                ),
            ],
            className="table-card",
        ),
    ],
    className="page",
)


@app.callback(
    Output("rfm-store", "data"),
    Output("segment-dropdown", "options"),
    Output("last-refresh", "children"),
    Input("auto-refresh", "n_intervals"),
    Input("refresh-button", "n_clicks"),
)
def refresh_data(_n_intervals, _n_clicks):
    df = load_rfm_data()
    options = [{"label": segment, "value": segment} for segment in sorted(df["segment"].unique())]
    refreshed_at = datetime.now().strftime("%H:%M:%S")
    triggered_id = "auto-refresh"
    try:
        if dash.callback_context.triggered:
            triggered_id = dash.callback_context.triggered[0]["prop_id"].split(".")[0]
    except Exception:
        triggered_id = "refresh-button" if _n_clicks else "auto-refresh"
    refresh_type = "Actualisation manuelle" if triggered_id == "refresh-button" else "Derniere mise a jour"
    return df.to_json(date_format="iso", orient="split"), options, f"{refresh_type} : {refreshed_at}"


@app.callback(
    Output("segment-dropdown", "value"),
    Input("segment-chart", "clickData"),
    Input("revenue-chart", "clickData"),
    Input("matrix-chart", "clickData"),
    Input("top-clients-chart", "clickData"),
    prevent_initial_call=True,
)
def select_segment_from_chart(segment_click, revenue_click, matrix_click, top_client_click):
    triggered = dash.callback_context.triggered
    if not triggered:
        return dash.no_update

    trigger_id = triggered[0]["prop_id"].split(".")[0]
    click_by_graph = {
        "segment-chart": segment_click,
        "revenue-chart": revenue_click,
        "matrix-chart": matrix_click,
        "top-clients-chart": top_client_click,
    }
    segment = extract_clicked_segment(click_by_graph.get(trigger_id))
    if not segment:
        return dash.no_update

    return [segment]


@app.callback(
    Output("monetary-slider", "max"),
    Output("monetary-slider", "marks"),
    Output("monetary-slider", "value"),
    Input("rfm-store", "data"),
    Input("currency-radio", "value"),
)
def update_slider(stored_data, currency):
    if not stored_data:
        return 1, {0: "0", 1: f"1 {currency_label(currency)}"}, 0

    df = pd.read_json(StringIO(stored_data), orient="split")
    df = prepare_data(df)
    amount_column = currency_column(currency)
    max_monetary = max(1, int(df[amount_column].max() + 1)) if not df.empty else 1
    marks = {
        0: "0",
        max_monetary: f"{max_monetary} {currency_label(currency)}",
    }
    return max_monetary, marks, 0


@app.callback(
    Output("kpi-grid", "children"),
    Output("segment-revenue-cards", "children"),
    Output("action-cards", "children"),
    Output("segment-chart", "figure"),
    Output("revenue-chart", "figure"),
    Output("matrix-chart", "figure"),
    Output("top-clients-chart", "figure"),
    Output("clients-table", "data"),
    Output("clients-table", "columns"),
    Input("rfm-store", "data"),
    Input("segment-dropdown", "value"),
    Input("monetary-slider", "value"),
    Input("currency-radio", "value"),
)
def update_dashboard(stored_data, selected_segments, min_monetary, currency):
    if not stored_data:
        return (
            [],
            [],
            [],
            build_empty_figure("Chargement"),
            build_empty_figure("Chargement"),
            build_empty_figure("Chargement"),
            build_empty_figure("Chargement"),
            [],
            table_columns(currency),
        )

    df = pd.read_json(StringIO(stored_data), orient="split")
    df = prepare_data(df)
    selected_segments = selected_segments or []
    valid_segments = set(df["segment"].unique())
    selected_segments = [segment for segment in selected_segments if segment in valid_segments]
    filtered = filter_data(df, selected_segments, min_monetary or 0, currency)

    kpis = [make_kpi_card(title, value, caption) for title, value, caption in build_kpis(filtered, currency)]
    segment_revenues = build_revenue_cards(filtered, currency)
    actions = build_action_cards(filtered, currency)
    fig_segment, fig_revenue, fig_matrix, fig_top_clients = create_figures(filtered, currency)

    return (
        kpis,
        segment_revenues,
        actions,
        fig_segment,
        fig_revenue,
        fig_matrix,
        fig_top_clients,
        dataframe_to_records(filtered, currency),
        table_columns(currency),
    )


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=int(os.getenv("DASH_PORT", "8051")))
