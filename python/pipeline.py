import os
from datetime import datetime
from dotenv import load_dotenv
import pandas as pd
import requests
from sqlalchemy import create_engine
from urllib.parse import quote_plus


def get_database_url() -> str:
    """Construire l'URL de connexion MySQL à partir des variables d'environnement."""
    db_host = os.getenv('DB_HOST')
    db_user = os.getenv('DB_USER')
    db_password = os.getenv('DB_PASSWORD')
    db_name = os.getenv('DB_NAME')
    db_port = os.getenv('DB_PORT', '3306')
    # Encoder le mot de passe pour gérer les caractères spéciaux
    encoded_password = quote_plus(db_password)
    return f'mysql+mysqlconnector://{db_user}:{encoded_password}@{db_host}:{db_port}/{db_name}'


def fetch_conversion_rate(from_currency: str = 'EUR', to_currency: str = 'USD') -> float:
    """Récupère le taux de change EUR -> USD depuis l'API Frankfurter."""
    url = f'https://api.frankfurter.app/latest?from={from_currency}&to={to_currency}'
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()
    return float(data['rates'].get(to_currency, 1.0))


def calculate_rfm(order_totals: pd.DataFrame, customers: pd.DataFrame, rate_usd: float) -> pd.DataFrame:
    """Calcule les scores RFM et segmente les clients."""
    reference_date = pd.to_datetime('2025-01-01')
    order_totals['order_date'] = pd.to_datetime(order_totals['order_date'])

    summary = (
        order_totals[order_totals['status'] == 'Completed']
        .groupby('customer_id', as_index=False)
        .agg(
            last_order_date=('order_date', 'max'),
            frequency=('order_id', 'nunique'),
            monetary_eur=('total_value', 'sum')
        )
    )
    summary['recency'] = (reference_date - summary['last_order_date']).dt.days
    summary['monetary_usd'] = summary['monetary_eur'] * rate_usd

    # Calcul des scores R, F, M à partir de quantiles
    summary['r_score'] = pd.qcut(
        summary['recency'].rank(method='first', ascending=False),
    5,
    labels=[1, 2, 3, 4, 5]
    ).astype(int)

    summary['f_score'] = pd.qcut(
        summary['frequency'].rank(method='first'),
    5,
    labels=[1, 2, 3, 4, 5]
    ).astype(int)

    summary['m_score'] = pd.qcut(
        summary['monetary_usd'].rank(method='first'),
    5,
    labels=[1, 2, 3, 4, 5]
    ).astype(int)
    def assign_segment(row):
        if row['r_score'] >= 4 and row['f_score'] >= 4 and row['m_score'] >= 4:
            return 'Champions'
        if row['f_score'] >= 4 and row['m_score'] >= 3:
            return 'Clients fideles'
        if row['r_score'] >= 3 and row['f_score'] >= 2:
            return 'Clients a potentiel'
        if row['r_score'] <= 2:
            return 'Clients a risque'
        return 'Clients perdus'

    summary['segment'] = summary.apply(assign_segment, axis=1)
    summary = summary.merge(customers[['id', 'first_name', 'last_name', 'email']], left_on='customer_id', right_on='id', how='left')
    summary['customer_name'] = summary['first_name'] + ' ' + summary['last_name']

    return summary[
        [
            'customer_id',
            'customer_name',
            'email',
            'last_order_date',
            'recency',
            'frequency',
            'monetary_eur',
            'monetary_usd',
            'r_score',
            'f_score',
            'm_score',
            'segment'
        ]
    ]


def main():
    print("Début du pipeline Python...")
    load_dotenv()

    # Vérifier que les variables d'environnement sont chargées
    required_vars = ['DB_HOST', 'DB_USER', 'DB_PASSWORD', 'DB_NAME']
    for var in required_vars:
        if not os.getenv(var):
            raise ValueError(f"Variable d'environnement {var} non trouvée dans .env")

    print("Connexion à MySQL...")
    engine = create_engine(get_database_url())
    print("Connexion réussie.")

    print("Chargement des données depuis MySQL...")
    # Charger les données MySQL via pandas
    customers = pd.read_sql('SELECT * FROM customers', engine)
    orders = pd.read_sql('SELECT * FROM orders', engine)
    order_items = pd.read_sql('SELECT * FROM order_items', engine)
    print(f"Données chargées : {len(customers)} clients, {len(orders)} commandes, {len(order_items)} items.")

    # Calculer la valeur de chaque commande en EUR
    order_totals = (
        order_items
        .merge(orders[['id', 'customer_id', 'order_date', 'status']], left_on='order_id', right_on='id', how='left')
        .assign(total_value=lambda df: df['quantity'] * df['unit_price'])
        .rename(columns={'id_x': 'order_item_id', 'id_y': 'order_id'})
        .loc[:, ['order_id', 'customer_id', 'order_date', 'status', 'total_value']]
    )

    print('Récupération du taux de change EUR -> USD...')
    rate_usd = fetch_conversion_rate()
    print(f'Taux de change récupéré : 1 EUR = {rate_usd:.4f} USD')

    print("Calcul RFM en cours...")
    rfm_results = calculate_rfm(order_totals, customers, rate_usd)
    print("Calcul RFM terminé.")

    print("Écriture des résultats RFM dans MySQL...")
    # Écrire le résultat RFM dans MySQL
    rfm_results.to_sql("rfm_results", con=engine, if_exists="replace", index=False)
    print('Table rfm_results créée / mise à jour avec succès.')


if __name__ == "__main__":
    main()