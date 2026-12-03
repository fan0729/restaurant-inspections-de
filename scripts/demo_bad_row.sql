-- DEMO ONLY (never merged): injects one impossible row into the CI sample so the
-- assert_score_not_negative test fails and CI goes red.
insert into restaurant_inspections.ci_bronze.inspections_raw
(_row_hash, _load_id, _loaded_at, camis, dba, boro, inspection_date, inspection_type, score)
values (
    'demo-bad-row', 'demo', current_timestamp(), '99999999', 'Demo Bad Row Cafe', 'Queens',
    '2026-11-30T00:00:00.000', 'Cycle Inspection / Initial Inspection', '-5'
);
