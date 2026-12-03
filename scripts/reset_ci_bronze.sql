-- Drop the CI-only Bronze tables so each CI run starts empty.
-- Never touches the production `bronze` schema.

drop table if exists restaurant_inspections.ci_bronze.inspections_raw;

drop table if exists restaurant_inspections.ci_bronze._ingestion_state;

drop table if exists restaurant_inspections.ci_bronze._snapshot_keys;
