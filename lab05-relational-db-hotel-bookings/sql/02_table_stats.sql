SELECT relpages, reltuples::bigint AS reltuples, pg_size_pretty(pg_relation_size('bookings')) AS table_size
FROM pg_class
WHERE relname = 'bookings';
SELECT attname, correlation
FROM pg_stats
WHERE tablename = 'bookings' AND attname IN ('status', 'created_at');
SELECT count(*) AS matching_rows
FROM bookings
WHERE status = 'paid' AND created_at >= '2026-01-01';
