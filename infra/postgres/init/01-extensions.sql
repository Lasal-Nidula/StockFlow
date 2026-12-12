-- StockFlow PostgreSQL initialization.
-- Extensions only; business tables are created by Alembic migrations.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;
