import os
from dotenv import load_dotenv
import pandas as pd
from sqlalchemy import create_engine
import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import plotly.express as px
from urllib.parse import quote_plus


def get_database_url() -> str:
    db_host = os.getenv('DB_HOST')
    db_user = os.getenv('DB_USER')
    db_password = os.getenv('DB_PASSWORD')
    db_name = os.getenv('DB_NAME')
    db_port = os.getenv('DB_PORT', '3306')
    if not all([db_host, db_user, db_password, db_name]):
        raise ValueError('Variables d\'environnement DB_HOST, DB_USER, DB_PASSWORD, DB_NAME doivent être définies.')
    encoded_password = quote_plus(db_password)
    return f'mysql+mysqlconnector://{db_user}:{encoded_password}@{db_host}:{db_port}/{db_name}'


def load_rfm_data(engine):
    """Charger la table rfm_results depuis la base de données."""
    query = 'SELECT * FROM rfm_results'
    return pd.read_sql(query, engine)


def build_kpis(df):
    """Calculer les KPI principaux pour le dashboard."""
    total_revenue = df['monetary_usd'].sum()
    total_customers = df['customer_id'].nunique()
    average_basket = df['monetary_usd'].mean()
    at_risk = df[df['segment'] == 'Clients a risque']['customer_id'].nunique()
    return total_revenue, total_customers, average_basket, at_risk


def create_figures(df, selected_segment):
    """Créer les graphiques Plotly à afficher selon le filtre."""
    filtered = df if selected_segment == 'Tous' else df[df['segment'] == selected_segment]

    segment_count = filtered['segment'].value_counts().reset_index()
    segment_count.columns = ['segment', 'count']
    fig_segment = px.bar(segment_count, x='segment', y='count', title='Répartition des clients par segment')

    revenue_by_segment = (
        filtered.groupby('segment')['monetary_usd']
        .sum()
        .reset_index()
        .sort_values('monetary_usd', ascending=False)
    )
    fig_revenue = px.bar(revenue_by_segment, x='segment', y='monetary_usd',
                         title='Chiffre d’affaires par segment client', labels={'monetary_usd': 'USD'})

    top_clients = (
        filtered.sort_values('monetary_usd', ascending=False)
        .head(10)
    )
    fig_top_clients = px.bar(top_clients, x='customer_name', y='monetary_usd',
                             title='Top 10 clients par montant dépensé', labels={'monetary_usd': 'USD'})

    return fig_segment, fig_revenue, fig_top_clients


load_dotenv()
engine = create_engine(get_database_url())
df_rfm = load_rfm_data(engine)

app = dash.Dash(__name__)
app.title = 'Dashboard RFM e-commerce'

segment_options = ['Tous'] + sorted(df_rfm['segment'].unique())

app.layout = html.Div([
    html.H1('Dashboard RFM - eCommerce'),
    html.Div([
        html.Div([html.H3('Chiffre d’affaires total'), html.H4(id='kpi-revenue')], className='kpi-card'),
        html.Div([html.H3('Nombre total de clients'), html.H4(id='kpi-customers')], className='kpi-card'),
        html.Div([html.H3('Panier moyen (USD)'), html.H4(id='kpi-average')], className='kpi-card'),
        html.Div([html.H3('Clients à risque'), html.H4(id='kpi-risk')], className='kpi-card')],
        className='kpi-row'),

    html.Div([
        html.Label('Filtrer par segment client'),
        dcc.Dropdown(
            id='segment-dropdown',
            options=[{'label': segment, 'value': segment} for segment in segment_options],
            value='Tous'
        )], style={'width': '40%', 'margin-bottom': '20px'}),

    dcc.Graph(id='segment-chart'),
    dcc.Graph(id='revenue-chart'),
    dcc.Graph(id='top-clients-chart'),
], style={'font-family': 'Arial, sans-serif', 'margin': '20px'})


@app.callback(
    Output('kpi-revenue', 'children'),
    Output('kpi-customers', 'children'),
    Output('kpi-average', 'children'),
    Output('kpi-risk', 'children'),
    Output('segment-chart', 'figure'),
    Output('revenue-chart', 'figure'),
    Output('top-clients-chart', 'figure'),
    Input('segment-dropdown', 'value')
)
def update_dashboard(selected_segment):
    """Mettre à jour les KPI et graphiques lorsque le filtre change."""
    filtered = df_rfm if selected_segment == 'Tous' else df_rfm[df_rfm['segment'] == selected_segment]
    total_revenue, total_customers, average_basket, at_risk = build_kpis(filtered)
    fig_segment, fig_revenue, fig_top_clients = create_figures(filtered, selected_segment)

    return (
        f'{total_revenue:,.2f} USD',
        f'{total_customers}',
        f'{average_basket:,.2f} USD',
        f'{at_risk}' if selected_segment == 'Tous' else f'{(filtered[filtered["segment"] == "Clients a risque"]["customer_id"].nunique())}',
        fig_segment,
        fig_revenue,
        fig_top_clients
    )


if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=8050)
