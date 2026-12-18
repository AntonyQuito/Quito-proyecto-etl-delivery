"""
Pipeline ETL — Inteligencia de Mercado Food Delivery (EE.UU.)

Flujo:
    1. Extract: lectura de restaurants.csv y particiones restaurant_menus_parte_*.csv
    2. Transform: limpieza de precios, decodificación de entidades HTML, parseo robusto
       de direcciones, filtrado de restaurantes consolidados (>100 calificaciones) y deduplicación
    3. Load: carga normalizada en SQLite (tablas `restaurants` y `menu_items` + índices +
       vista analítica `master_food_data`)
"""

from __future__ import annotations

import argparse
import glob
import html
import logging
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

PRICE_MAP = {
    "$": "Económico",
    "$$": "Moderadamente caro",
    "$$$": "Caro",
    "$$$$": "Muy caro",
}

ADDRESS_PATTERN = re.compile(
    r"^(?P<calle>.+?),\s*(?P<ciudad>[^,]+?),\s*(?P<estado>[A-Z]{2}),\s*(?P<zip>\d{5}(?:-\d{4})?)$"
)


def extract_data(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lee el catálogo de restaurantes y concatena las particiones de menús."""
    rest_path = data_dir / "restaurants.csv"
    if not rest_path.exists():
        raise FileNotFoundError(f"No se encontró {rest_path}")

    df_rest = pd.read_csv(rest_path)
    menu_files = sorted(glob.glob(str(data_dir / "restaurant_menus_parte_*.csv")))
    if not menu_files:
        raise FileNotFoundError(f"No se encontraron archivos restaurant_menus_parte_*.csv en {data_dir}")

    logger.info("Restaurantes leídos: %s filas | Particiones de menú: %d", f"{len(df_rest):,}", len(menu_files))
    df_menus = pd.concat((pd.read_csv(f) for f in menu_files), ignore_index=True)
    logger.info("Ítems de menú leídos: %s filas", f"{len(df_menus):,}")
    return df_rest, df_menus


def parse_address(series: pd.Series) -> pd.DataFrame:
    """Extrae calle, ciudad, estado y código postal manejando comas extra y formatos atípicos."""
    cleaned = series.fillna("").astype(str).str.strip()
    parsed = cleaned.str.extract(ADDRESS_PATTERN)

    # Respaldo con rsplit para direcciones con formato parcial (sin ZIP estándar)
    missing = parsed["ciudad"].isna() & cleaned.str.contains(",")
    if missing.any():
        parts = cleaned[missing].str.rsplit(",", n=3, expand=True)
        if parts.shape[1] >= 4:
            parsed.loc[missing, "calle"] = parts[0].str.strip()
            parsed.loc[missing, "ciudad"] = parts[1].str.strip()
            parsed.loc[missing, "estado"] = parts[2].str.strip()
            parsed.loc[missing, "zip"] = parts[3].str.strip()

    parsed["calle"] = parsed["calle"].str.strip()
    parsed["ciudad"] = parsed["ciudad"].str.strip().str.title()
    parsed["estado"] = parsed["estado"].str.strip().str.upper()
    parsed["estado_zip"] = (
        parsed["estado"].fillna("") + ", " + parsed["zip"].fillna("")
    ).str.strip(", ")
    parsed.loc[parsed["estado_zip"] == "", "estado_zip"] = None
    return parsed[["calle", "ciudad", "estado", "estado_zip"]]


def transform_restaurants(df_rest: pd.DataFrame, min_ratings: int = 100) -> pd.DataFrame:
    """Limpia y estandariza el catálogo de restaurantes consolidados."""
    df = df_rest.rename(
        columns={
            "id": "restaurant_id",
            "name": "nombre",
            "score": "puntaje",
            "ratings": "calificaciones",
            "category": "categoria",
            "price_range": "rango_de_precios",
            "full_address": "direccion_completa",
        }
    ).copy()

    df["nombre"] = df["nombre"].astype(str).map(html.unescape).str.strip()
    df["rango_de_precios"] = df["rango_de_precios"].map(PRICE_MAP).fillna("Sin información")

    addr_cols = parse_address(df["direccion_completa"])
    df = pd.concat([df, addr_cols], axis=1)

    # Filtro de calidad: puntaje válido y restaurantes consolidados
    df = df[df["puntaje"].notna() & (df["puntaje"] > 0)]
    df = df[df["calificaciones"].notna() & (df["calificaciones"] > min_ratings)].copy()

    df["calificaciones"] = df["calificaciones"].astype("int32")
    df["categoria"] = df["categoria"].fillna("").astype(str).map(html.unescape).str.lower().str.strip()

    keep_cols = [
        "restaurant_id",
        "nombre",
        "puntaje",
        "calificaciones",
        "categoria",
        "rango_de_precios",
        "lat",
        "lng",
        "calle",
        "ciudad",
        "estado_zip",
        "estado",
    ]
    df = df[keep_cols].drop_duplicates(subset=["restaurant_id"])
    logger.info("Restaurantes consolidados (>%d calificaciones): %s", min_ratings, f"{len(df):,}")
    return df


def transform_menus(df_menus: pd.DataFrame, valid_restaurant_ids: set[int]) -> pd.DataFrame:
    """Limpia precios, decodifica entidades HTML, deduplica y filtra a restaurantes consolidados."""
    df = df_menus.rename(
        columns={
            "category": "categoria_plato",
            "name": "nombre_plato",
            "description": "descripcion",
            "price": "precio",
        }
    ).copy()

    df = df[df["restaurant_id"].isin(valid_restaurant_ids)].copy()

    df["precio"] = (
        df["precio"]
        .astype(str)
        .str.replace(" USD", "", regex=False)
        .str.replace(",", ".", regex=False)
        .str.strip()
    )
    df["precio"] = pd.to_numeric(df["precio"], errors="coerce")
    df = df[df["precio"].notna() & (df["precio"] > 0)].copy()

    # Decodificar entidades HTML (&amp;, &quot;, etc.)
    for col in ["categoria_plato", "nombre_plato"]:
        df[col] = df[col].fillna("").astype(str).map(html.unescape).str.strip()

    before_dedup = len(df)
    df = df[["restaurant_id", "categoria_plato", "nombre_plato", "precio"]].drop_duplicates()
    logger.info(
        "Ítems de menú limpios: %s (duplicados eliminados: %s)",
        f"{len(df):,}",
        f"{before_dedup - len(df):,}",
    )
    return df


def load_to_sqlite(df_rest: pd.DataFrame, df_menus: pd.DataFrame, db_path: Path) -> None:
    """Carga tablas normalizadas, crea índices y expone la vista analítica master_food_data."""
    # Mantener solo restaurantes con al menos un plato en el menú (equivalente al INNER JOIN)
    rest_with_menu = set(df_menus["restaurant_id"].unique())
    df_rest_final = df_rest[df_rest["restaurant_id"].isin(rest_with_menu)].copy()

    engine = create_engine(f"sqlite:///{db_path}")

    with engine.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS master_food_data"))
        conn.execute(text("DROP TABLE IF EXISTS menu_items"))
        conn.execute(text("DROP TABLE IF EXISTS restaurants"))

    df_rest_final.to_sql("restaurants", con=engine, if_exists="replace", index=False)
    df_menus.to_sql("menu_items", con=engine, if_exists="replace", index=False, chunksize=50_000)

    with engine.begin() as conn:
        conn.execute(text("CREATE INDEX idx_restaurants_id ON restaurants(restaurant_id)"))
        conn.execute(text("CREATE INDEX idx_restaurants_ciudad ON restaurants(ciudad)"))
        conn.execute(text("CREATE INDEX idx_restaurants_precio ON restaurants(rango_de_precios)"))
        conn.execute(text("CREATE INDEX idx_menu_restaurant_id ON menu_items(restaurant_id)"))
        conn.execute(
            text(
                """
                CREATE VIEW master_food_data AS
                SELECT
                    r.restaurant_id,
                    r.nombre,
                    r.puntaje,
                    r.calificaciones,
                    r.categoria,
                    r.rango_de_precios,
                    r.lat,
                    r.lng,
                    r.calle,
                    r.ciudad,
                    r.estado_zip,
                    r.estado,
                    m.categoria_plato,
                    m.nombre_plato,
                    m.precio
                FROM restaurants r
                INNER JOIN menu_items m ON r.restaurant_id = m.restaurant_id
                """
            )
        )

    logger.info(
        "Carga completada en %s -> restaurants: %s | menu_items: %s",
        db_path,
        f"{len(df_rest_final):,}",
        f"{len(df_menus):,}",
    )


def run_pipeline(data_dir: Path, db_path: Path, min_ratings: int = 100) -> None:
    df_rest_raw, df_menus_raw = extract_data(data_dir)
    df_rest_clean = transform_restaurants(df_rest_raw, min_ratings=min_ratings)
    df_menus_clean = transform_menus(df_menus_raw, set(df_rest_clean["restaurant_id"]))
    load_to_sqlite(df_rest_clean, df_menus_clean, db_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ejecuta el pipeline ETL de Food Delivery.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Carpeta con los CSV de entrada")
    parser.add_argument("--db-path", type=Path, default=Path("delivery_insights.db"), help="Ruta de la base SQLite de salida")
    parser.add_argument("--min-ratings", type=int, default=100, help="Mínimo de calificaciones para considerar un restaurante consolidado")
    args = parser.parse_args()

    run_pipeline(args.data_dir, args.db_path, args.min_ratings)
