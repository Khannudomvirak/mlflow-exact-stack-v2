-- Two databases in one server, on purpose: the mart tables Airflow writes and
-- Superset's own metadata are different concerns, and the demo has no room for
-- a second container.
CREATE DATABASE superset;
