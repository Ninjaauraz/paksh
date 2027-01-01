-- Takes away everything 001_desk.sql made, and with it every total collected. Export desk_counts first if it should be kept.
drop function if exists desk_take(text, int, date, jsonb, boolean), desk_close(), desk_prune(), desk_add(date, jsonb);
drop table if exists desk_open, desk_seen, desk_counts, desk_money;
