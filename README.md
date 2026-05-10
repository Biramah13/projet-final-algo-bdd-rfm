# Projet Final - Algo & Bases de Données  
## Segmentation RFM des clients e-commerce

## 1. Contexte du projet

Ce projet a été réalisé dans le cadre du module **Algo et Bases de Données** du MSc2 Manager Data Marketing.

L’objectif est de construire un projet complet de data marketing comprenant :

- une base de données MySQL ;
- des requêtes SQL avancées ;
- un pipeline Python ;
- un enrichissement via API externe ;
- un algorithme marketing RFM ;
- un dashboard interactif avec Dash et Plotly.

## 2. Problématique métier

**Comment identifier les meilleurs clients, les clients fidèles et les clients à risque d’un site e-commerce afin de proposer des actions marketing adaptées ?**

Cette problématique permet d’utiliser la segmentation RFM pour analyser le comportement des clients selon trois dimensions :

- **Récence** : date de la dernière commande ;
- **Fréquence** : nombre de commandes ;
- **Montant** : montant total dépensé.

## 3. Structure du projet

```text
projet-final-algo-bdd-rfm/
│
├── bdd/
│   ├── schema.sql
│   ├── insert-data.sql
│   └── database.sql
│
├── requetes/
│   ├── select.sql
│   ├── view.sql
│   ├── function-procedure.sql
│   └── rfm.sql
│
├── python/
│   ├── pipeline.py
│   ├── dashboard.py
│   └── requirements.txt
│
├── images/
│   ├── schema_db.png
│   ├── dashboard_rfm.png
│   ├── mysql_tables.png
│   └── mysql_rfm_results.png
│
├── .env.example
├── .gitignore
└── README.md