-- Rebuild the Unity Catalog objects for this project from scratch.
-- Safe to re-run (everything is IF NOT EXISTS).
-- Run with: python scripts/run_sql.py scripts/setup_databricks.sql

create catalog if not exists restaurant_inspections
comment 'NYC DOHMH restaurant inspections portfolio project';

create schema if not exists restaurant_inspections.bronze
comment 'Raw, append-only landing tables';

create schema if not exists restaurant_inspections.silver
comment 'Cleaned, deduplicated, current-state tables';

create schema if not exists restaurant_inspections.gold
comment 'Star schema for analytics';

create volume if not exists restaurant_inspections.bronze.raw_files
comment 'Raw API extracts (one file per ingestion run)';
