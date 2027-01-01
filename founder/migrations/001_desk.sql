-- PROPOSED, NOT RUN. Needs the owner's word. Totals only: no row describes a reader, and nothing here touches the earlier account tables.
-- To take it away again: 002_undo.sql
create table if not exists desk_counts (day date not null, name text not null, bucket jsonb not null default '{}', n bigint not null default 0, primary key (day, name, bucket));
-- a number made for one message, kept three days, so that a message sent twice is counted once
create table if not exists desk_seen (nonce text primary key, at timestamptz not null default now());
-- visits that may still go on. Each is replaced by its own newer version, added to the totals after 45 quiet minutes, and deleted
create table if not exists desk_open (nonce text primary key, seq int not null, day date not null, rows jsonb not null, at timestamptz not null default now());
create table if not exists desk_money (id bigint generated always as identity primary key, day date not null, kind text not null check (kind in ('support','partnership','recurring','hosting','database','ai','campaign','other')), label text not null default '', rupees numeric not null, estimated boolean not null default false);
create index if not exists desk_open_at on desk_open (at); create index if not exists desk_seen_at on desk_seen (at);
alter table desk_counts enable row level security; alter table desk_seen enable row level security; alter table desk_open enable row level security; alter table desk_money enable row level security;
revoke all on desk_counts, desk_seen, desk_open, desk_money from public, anon, authenticated;
-- no policies on purpose: only the server's own key can read or write

create or replace function desk_add(p_day date, p_rows jsonb) returns void language plpgsql security definer set search_path = public as $$
declare r jsonb; begin
  for r in select * from jsonb_array_elements(p_rows) loop
    if (select count(*) from desk_counts where day = p_day) >= 6000 and not exists (select 1 from desk_counts where day = p_day and name = r->>0 and bucket = r->1) then continue; end if;
    insert into desk_counts (day, name, bucket, n) values (p_day, r->>0, r->1, (r->>2)::bigint) on conflict (day, name, bucket) do update set n = desk_counts.n + excluded.n;
  end loop; end $$;

create or replace function desk_take(p_nonce text, p_seq int, p_day date, p_rows jsonb, p_hold boolean) returns text language plpgsql security definer set search_path = public as $$
begin
  -- at most 60,000 messages a day, whoever sends them
  if (select count(*) from desk_seen where at > now() - interval '1 day') >= 60000 then return 'full'; end if;
  if p_hold then
    if exists (select 1 from desk_seen where nonce = p_nonce) then return 'again'; end if;
    insert into desk_open (nonce, seq, day, rows) values (p_nonce, p_seq, p_day, p_rows)
      on conflict (nonce) do update set seq = excluded.seq, rows = excluded.rows, at = now() where desk_open.seq < excluded.seq;
    return case when found then 'held' else 'again' end;
  end if;
  insert into desk_seen (nonce) values (p_nonce) on conflict do nothing; if not found then return 'again'; end if;
  perform desk_add(p_day, p_rows); return 'counted'; end $$;

create or replace function desk_close() returns int language plpgsql security definer set search_path = public as $$
declare o record; k int := 0; begin
  for o in select * from desk_open where at < now() - interval '45 minutes' order by at limit 2000 for update skip locked loop
    insert into desk_seen (nonce) values (o.nonce) on conflict do nothing; if found then perform desk_add(o.day, o.rows); end if;
    delete from desk_open where nonce = o.nonce; k := k + 1; end loop; return k; end $$;

create or replace function desk_prune() returns void language sql security definer set search_path = public as $$
  delete from desk_seen where at < now() - interval '3 days';
  delete from desk_counts where (name = 'beat' and day < current_date - 1) or (name = 'story' and day < current_date - 120) or (name = 'pub' and day < current_date - 200) or day < current_date - 400 $$;
revoke execute on function desk_add(date, jsonb), desk_take(text, int, date, jsonb, boolean), desk_close(), desk_prune() from public, anon, authenticated;
grant execute on function desk_add(date, jsonb), desk_take(text, int, date, jsonb, boolean), desk_close(), desk_prune() to service_role;
grant select, insert, update, delete on desk_counts, desk_seen, desk_open, desk_money to service_role;
