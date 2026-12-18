-- =============================================================================
-- Consultas de Inteligencia de Negocio — Food Delivery Market Intelligence
-- Compatible con la vista `master_food_data` y las tablas normalizadas
-- =============================================================================

-- 1. Penetración geográfica: Top 5 ciudades con más restaurantes consolidados
SELECT
    ciudad,
    estado,
    COUNT(DISTINCT restaurant_id) AS total_restaurantes
FROM master_food_data
WHERE ciudad IS NOT NULL
GROUP BY ciudad, estado
ORDER BY total_restaurantes DESC
LIMIT 5;


-- 2. Distribución de restaurantes por rango de precios
WITH restaurantes_unicos AS (
    SELECT DISTINCT restaurant_id, rango_de_precios
    FROM master_food_data
)
SELECT
    rango_de_precios,
    COUNT(*) AS total_restaurantes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS porcentaje
FROM restaurantes_unicos
GROUP BY rango_de_precios
ORDER BY total_restaurantes DESC;


-- 3. Estrategia de menú: precio promedio y conteo de platos en el Top 3 de ciudades
WITH top_ciudades AS (
    SELECT ciudad
    FROM master_food_data
    WHERE ciudad IS NOT NULL
    GROUP BY ciudad
    ORDER BY COUNT(DISTINCT restaurant_id) DESC
    LIMIT 3
)
SELECT
    m.ciudad,
    ROUND(AVG(m.precio), 2) AS precio_promedio_plato,
    ROUND(MAX(m.precio), 2) AS precio_maximo_plato,
    COUNT(*) AS total_platos
FROM master_food_data m
INNER JOIN top_ciudades t ON m.ciudad = t.ciudad
GROUP BY m.ciudad
ORDER BY precio_promedio_plato DESC;


-- 4. Correlación precio-calidad (evitando sesgo por cantidad de platos por restaurante)
SELECT
    rango_de_precios,
    ROUND(AVG(puntaje), 3) AS puntaje_promedio,
    COUNT(*) AS total_restaurantes
FROM (
    SELECT DISTINCT restaurant_id, rango_de_precios, puntaje
    FROM master_food_data
    WHERE rango_de_precios <> 'Sin información'
)
GROUP BY rango_de_precios
ORDER BY puntaje_promedio DESC;


-- 5. Cobertura geográfica por estado (control de sesgo muestral)
SELECT
    COALESCE(estado, 'Sin dato') AS estado,
    COUNT(DISTINCT restaurant_id) AS total_restaurantes,
    COUNT(*) AS total_platos
FROM master_food_data
GROUP BY estado
ORDER BY total_restaurantes DESC;
