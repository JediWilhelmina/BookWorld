-- Référentiel des pays. Une ligne par code pays.
CREATE TABLE IF NOT EXISTS countries (
    country_code TEXT NOT NULL PRIMARY KEY,
    country_name TEXT NOT NULL
);

-- Ventes détaillées. Une ligne par commande dans le CSV BookWorld.
CREATE TABLE IF NOT EXISTS sales (
    order_id TEXT NOT NULL PRIMARY KEY,
    country_code TEXT NOT NULL,
    order_date TEXT NOT NULL,
    book_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    discount_rate REAL NOT NULL CHECK (discount_rate BETWEEN 0 AND 1),
    unit_price_gbp REAL NOT NULL,
    revenue_gbp REAL NOT NULL,
    revenue_eur REAL NOT NULL,
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);

-- Synthèse. Une ligne au maximum par code pays.
CREATE TABLE IF NOT EXISTS sales_by_country (
    country_code TEXT NOT NULL PRIMARY KEY,
    total_orders INTEGER NOT NULL,
    total_quantity INTEGER NOT NULL,
    total_revenue_gbp REAL NOT NULL,
    total_revenue_eur REAL NOT NULL,
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);