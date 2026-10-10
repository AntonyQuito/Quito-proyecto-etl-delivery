# 🍔 Proyecto ETL — Inteligencia de Mercado Food Delivery (EE.UU.)

Pipeline ETL con Python (Pandas + SQLAlchemy + SQLite) y reporte de BI (SQL + Seaborn).

## Estructura
- `TPI_ETL_Delivery.ipynb` — notebook completo (Extract → Transform → Load → BI)
- `delivery_insights.db` — base SQLite generada (tabla `master_food_data`)
- `data/` — CSV de entrada (`restaurants.csv`, `restaurant_menus_parte_1..10.csv`)

## Cómo ejecutar
```bash
pip install pandas matplotlib seaborn sqlalchemy jupyter
jupyter notebook TPI_ETL_Delivery.ipynb
```
En Google Colab: subir los CSV a `/content/data`.
