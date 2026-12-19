# Food Delivery Market Intelligence — Pipeline ETL & BI (EE.UU.)

Pipeline **ETL** end-to-end construido en **Python (Pandas + SQLAlchemy + SQLite)** junto con un análisis de **Business Intelligence (SQL + Matplotlib/Seaborn)** para evaluar penetración geográfica, estructura de precios y relación precio-calidad en restaurantes consolidados de delivery en Estados Unidos.

## Contexto de negocio

Una plataforma de delivery necesita responder cuatro preguntas estratégicas antes de definir su política de expansión y precios:

1. **¿Dónde está la mayor concentración de oferta consolidada** (restaurantes con >100 calificaciones)?
2. **¿Predominan los restaurantes caros o los económicos?**
3. **¿Cuánto cuesta un plato en los principales mercados** y qué impacto tienen los combos de catering en el promedio?
4. **¿Pagar más garantiza una mejor calificación por parte del cliente?**

## Arquitectura del pipeline

```text
[CSV Crudos: restaurants.csv + 10 particiones de menús]
                        │
                        ▼
        src/etl_pipeline.py (Extract & Transform)
        • Normalización de rangos de precio y texto
        • Decodificación de entidades HTML (&amp;, etc.)
        • Parseo robusto de direcciones (regex + rsplit)
        • Filtro de calidad (puntaje > 0 y >100 ratings)
        • Deduplicación de ítems de menú
                        │
                        ▼
        SQLite (delivery_insights.db)
        • Tablas normalizadas: restaurants + menu_items
        • Índices por restaurant_id, ciudad y precio
        • Vista analítica: master_food_data
                        │
                        ▼
        BI & Visualización (SQL + Seaborn/Matplotlib)
```

## Hallazgos clave

Tras consolidar **63,469 restaurantes** y **836,350 ítems de menú** originales, el cruce sobre restaurantes consolidados (>100 calificaciones) resultó en **671 restaurantes** y **63,186 platos** analizados:

| Indicador | Resultado | Implicancia de negocio |
|---|---|---|
| **Mercados líderes** | Milwaukee (124) y Seattle (120) | Concentran 244 de los 671 restaurantes; el área metropolitana de Seattle ocupa 3 puestos del Top 5 (Seattle, Lynnwood, Bellevue). |
| **Estructura de precios** | 67.1% Económico · 23.4% Moderado · 0.6% Caro | El 90.5% de la oferta consolidada es accesible; el segmento premium es marginal (n = 4). |
| **Brecha de precio por plato** | Seattle: \$11.87 prom / **\$11.85 med** vs. Milwaukee: \$9.57 prom / **\$7.20 med** | Los combos de catering (hasta \$287.50) inflan el promedio en Milwaukee. Al usar la **mediana**, Seattle es **64.6% más caro**, no solo 24%. |
| **Relación precio-calidad** | Económico: 4.62 · Moderado: 4.64 · Caro: 4.45 | Un ticket más alto no se traduce en mejor rating. |

### Visualizaciones principales

![Top 5 ciudades](assets/01_top_ciudades.png)

![Distribución de precios](assets/02_distribucion_precios.png)

![Precio promedio vs mediano](assets/03_precio_promedio_vs_mediana.png)

![Puntaje según rango de precios](assets/04_puntaje_vs_precio.png)

## Limitaciones y calidad de datos

- **Cobertura geográfica:** Aunque el catálogo inicial abarca múltiples estados, las particiones de menú disponibles concentran el cruce final principalmente en **Washington (466 restaurantes)** y **Wisconsin (177)**, con presencia menor en Illinois (25) y Oregón (1). Las conclusiones aplican a estos mercados regionales y no deben extrapolarse a todo EE.UU. sin el resto de particiones.
- **Limpieza aplicada:** Se eliminaron 2,537 platos duplicados exactos, se decodificaron entidades HTML presentes en >6,300 registros de texto y se aislaron los promedios de calificación por restaurante único (`DISTINCT restaurant_id`) para evitar sesgo por tamaño de menú.

## Estructura del repositorio

```text
Quito-proyecto-etl-delivery/
├── assets/                     # Gráficos listos para reporte y README
├── data/                       # Archivos CSV de entrada (restaurants y 10 particiones de menús)
├── notebooks/
│   └── 01_food_delivery_bi.ipynb
├── sql/
│   └── business_queries.sql    # Consultas SQL reutilizables
├── src/
│   └── etl_pipeline.py         # Pipeline ETL modular y ejecutable por CLI
├── .gitignore
├── requirements.txt
└── README.md
```

## Cómo ejecutar el proyecto

1. Clona el repositorio e instala dependencias:
   ```bash
   git clone [https://github.com/AntonyQuito/Quito-proyecto-etl-delivery.git](https://github.com/AntonyQuito/Quito-proyecto-etl-delivery.git)
   cd Quito-proyecto-etl-delivery
   pip install -r requirements.txt
   ```
2. Coloca `restaurants.csv` y `restaurant_menus_parte_1..10.csv` dentro de la carpeta `data/`.
3. Ejecuta el pipeline ETL para generar la base SQLite (`delivery_insights.db`):
   ```bash
   python src/etl_pipeline.py --data-dir data --db-path delivery_insights.db
   ```
4. Abre el notebook de análisis o ejecuta las consultas SQL en `sql/business_queries.sql`:
   ```bash
   jupyter notebook notebooks/01_food_delivery_bi.ipynb
   ```

## Stack tecnológico

`Python` · `Pandas` · `SQLAlchemy` · `SQLite` · `SQL` · `Matplotlib` · `Seaborn` · `Jupyter`
