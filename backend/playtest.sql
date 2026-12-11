-- Owner migration. Existing observations stay readable only to the owner.
begin;
create table if not exists public.shroud_playtest (
    participant uuid not null,
    run_id uuid not null,
    room_no integer not null,
    stage text not null,
    attempt integer not null,
    event jsonb not null,
    primary key (participant, run_id, room_no, stage, attempt)
);
alter table public.shroud_playtest add column if not exists received_at timestamptz not null default now();
alter table public.shroud_playtest enable row level security;
revoke all on public.shroud_playtest from public, anon, authenticated;

create table if not exists public.shroud_upload_budget (
    minute timestamptz not null, bucket text not null, accepted integer not null,
    primary key(minute,bucket)
);
alter table public.shroud_upload_budget enable row level security;
revoke all on public.shroud_upload_budget from public, anon, authenticated;

-- Prevent an offline client from immediately restoring a deleted record.
create table if not exists public.shroud_suppression (
    digest bytea primary key, until_at timestamptz not null
);
alter table public.shroud_suppression enable row level security;
revoke all on public.shroud_suppression from public, anon, authenticated;

create or replace function public.submit_shroud_room(event jsonb)
returns void language plpgsql security definer set search_path = '' as $$
declare
    fields text[] := array['schema','participant','run_id','played_on','room_no','room_count','stage','attempt','rules',
                           'pace','layout','biome','trial','power','metrics'];
    metrics text[] := array['seconds','touch','attacks','melee','throws','distant','bolts','dodges','injuries','deaths',
        'ward_misses','ward_answered','route','offered','cover','guard','recovery','counter','withdrawal','overcommit',
        'hits_shuriken','hits_slash','hits_dash','fortitude_net','fortitude_weight','adaptability_net',
        'adaptability_weight','risk_taking_net','risk_taking_weight','guards_ninja','guards_tank','guards_skirmisher',
        'guards_deflector','guards_warden','used_slash','used_throw','used_dash','mastery',
        'picked_sharpening','picked_reach','picked_quick_charge','picked_footwork','picked_rapid_throw',
        'picked_long_throw','picked_lingering_echo','picked_parry','picked_smoke_veil','picked_haste','picked_frenzy','picked_flow'];
    campaign text[] := array['training_01','temple_01','temple_02','rooftop_01','rooftop_02','rooftop_03',
                            'misty_01','misty_02','misty_03','autumn_02','autumn_03','autumn_04',
                            'snow_01','snow_02','snow_04','temple_04','final_01','final_02'];
    guardians text[] := array['guardian','duelist','keeper','guardian','duelist','warden'];
    chapter_no integer;
    position_no integer;
    expected_boss text := 'none';
    over_budget boolean;
begin
    if event is null or jsonb_typeof(event) <> 'object' or octet_length(event::text) > 4096 then
        raise exception 'Invalid room envelope' using errcode = '22023';
    end if;
    -- This endpoint deliberately accepts only the new consenting cohort.
    fields := fields || array['entry_pace','guided','chapter','platform','boss','aim','consent'];
    metrics := metrics || array['early_return','overlap','rushed_throw','timed_throw','pace_drops',
                                'assisted_taps','cache_opens','seal_purchases','gear_changes',
                                'keys','mouse','boss_cycles','boss_hits','objective','parries'];
    if event->'schema' <> '2'::jsonb or event->'rules' <> '17'::jsonb or event->'consent' <> '3'::jsonb
       or event->>'entry_pace' not in ('gentle','balanced','demanding')
       or event->>'platform' not in ('desktop','browser','ios')
       or event->>'boss' not in ('none','guardian','duelist','keeper','warden')
       or event->>'aim' not in ('manual','guided','assisted')
       or jsonb_typeof(event->'guided') <> 'boolean'
       or event->>'chapter' !~ '^[0-6]$'
       or (event->>'chapter' = '0' and event->>'guided' = 'true')
       or (event->>'chapter' <> '0' and event->>'room_count' <> '3')
       or exists (select from jsonb_each(event) kv
                  where kv.key in ('schema','rules','consent','room_no','room_count','chapter','attempt')
                    and (jsonb_typeof(kv.value) <> 'number' or kv.value::text !~ '^[0-9]{1,5}$'))
       or event->>'participant' !~* '^([a-f0-9]{32}|[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12})$'
       or event->>'run_id' !~* '^([a-f0-9]{32}|[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12})$' then
        raise exception 'Invalid pilot context' using errcode = '22023';
    end if;
    if not (event ?& fields) or (event - fields) <> '{}'::jsonb
       or exists (select 1 from jsonb_each(event) as v where v.value = 'null'::jsonb)
       or event->>'played_on' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
       or to_char((event->>'played_on')::date, 'YYYY-MM-DD') <> event->>'played_on'
       or (event->>'played_on')::date not between (now() at time zone 'UTC')::date - 90 and (now() at time zone 'UTC')::date + 1
       or (event->>'room_no')::integer not between 1 and (event->>'room_count')::integer
       or (event->>'room_count')::integer not between 1 and 18
       or (event->>'attempt')::integer not between 0 and 10000
       or event->>'stage' not in ('enter','death','clear')
       or ((event->>'stage' = 'death') <> ((event->>'attempt')::integer > 0))
       or event->>'pace' not in ('gentle','balanced','demanding')
       or event->>'biome' not in ('wind','bamboo','marsh','grounds','snow')
       or event->>'trial' not in ('none','close','throw','regroup')
       or event->>'layout' !~ '^(training_01|temple_0[124]|rooftop_0[123]|misty_0[123]|autumn_0[234]|snow_0[124]|final_0[12])$'
       or event->>'power' not in ('none','sharpening','reach','quick_charge','rapid_throw','long_throw')
       or jsonb_typeof(event->'metrics') <> 'object' or not ((event->'metrics') ?& metrics)
       or ((event->'metrics') - metrics) <> '{}'::jsonb then
        raise exception 'Invalid room observation' using errcode = '22023';
    end if;
    chapter_no := (event->>'chapter')::int;
    position_no := (event->>'room_no')::int;
    if chapter_no > 0 then
        if event->>'layout' <> campaign[3*(chapter_no-1)+position_no] then
            raise exception 'Inconsistent chapter position' using errcode = '22023';
        end if;
        if position_no=3 then expected_boss := guardians[chapter_no]; end if;
    elsif position_no=(event->>'room_count')::int and position_no>=3 and left(event->>'layout',6)='final_' then
        expected_boss := 'warden';
    end if;
    if event->>'boss' <> expected_boss then
        raise exception 'Inconsistent guardian' using errcode = '22023';
    end if;
    if exists (select 1 from jsonb_each(event->'metrics') as m
               where jsonb_typeof(m.value) <> 'number'
                  or case when right(m.key,4) = '_net' then abs((m.value::text)::numeric) >
                           (event->'metrics'->>(left(m.key,-4) || '_weight'))::numeric
                          when m.key = 'route' then m.value::text not in ('-1','0','1')
                          when m.key in ('touch','ward_answered','keys','mouse','objective') then m.value::text not in ('0','1')
                          when right(m.key,7) = '_weight' then (m.value::text)::numeric not between 0 and 15
                          else m.value::text !~ '^[0-9]{1,8}$' or (m.value::text)::numeric > 10000000 end)
       or (event->>'stage' = 'death' and event->'attempt' <> event->'metrics'->'deaths')
       or (event->>'stage' = 'enter' and event->'metrics'->>'deaths' <> '0')
       or (event->'metrics'->>'objective' = '1' and (event->>'stage' <> 'clear' or event->>'chapter' = '0'))
       or (event->>'boss' = 'none' and (event->'metrics'->>'boss_hits' <> '0' or event->'metrics'->>'boss_cycles' <> '0'))
       or (event->'metrics'->>'boss_hits')::int > (event->'metrics'->>'injuries')::int
       or (event->'metrics'->>'deaths')::int > (event->'metrics'->>'injuries')::int
       or (event->'metrics'->>'distant')::int > (event->'metrics'->>'throws')::int then
        raise exception 'Invalid room metric' using errcode = '22023';
    end if;
    perform pg_advisory_xact_lock(hashtextextended(((event->>'participant')::uuid)::text,0));
    if exists (select from public.shroud_suppression where until_at > now()
               and digest=sha256(uuid_send((event->>'participant')::uuid))) then
        raise exception 'Participation retired' using errcode = '22023';
    end if;
    insert into public.shroud_playtest(participant,run_id,room_no,stage,attempt,event) values ((event->>'participant')::uuid, (event->>'run_id')::uuid,
        (event->>'room_no')::integer, event->>'stage', (event->>'attempt')::integer, event)
    on conflict do nothing;
    if found then
        with counts as (
            insert into public.shroud_upload_budget as b(minute,bucket,accepted)
            values (date_trunc('minute',statement_timestamp()), 'all', 1),
                   (date_trunc('minute',statement_timestamp()), ((event->>'participant')::uuid)::text, 1)
            on conflict(minute,bucket) do update set accepted = b.accepted + 1
            returning bucket,accepted
        )
        select bool_or(accepted > case when bucket = 'all' then 600 else 30 end)
        into over_budget from counts;
        if over_budget then
            raise exception 'Study upload budget exceeded' using errcode = 'PT429';
        end if;
    end if;
end;
$$;
revoke all on function public.submit_shroud_room(jsonb) from public, authenticated;
grant execute on function public.submit_shroud_room(jsonb) to anon;

-- Schedule this owner-only function daily in Supabase Cron.
create or replace function public.prune_shroud_playtest() returns void
language sql set search_path = '' as $$
    delete from public.shroud_playtest where received_at < now() - interval '90 days';
    delete from public.shroud_suppression where until_at <= now();
    delete from public.shroud_upload_budget where minute < now() - interval '2 days';
$$;
revoke all on function public.prune_shroud_playtest() from public, anon, authenticated;

-- Operator only. Use the participant's receipt to honour a verified request.
create or replace function public.erase_shroud_participant(receipt uuid)
returns void language sql set search_path = '' as $$
    select pg_advisory_xact_lock(hashtextextended(receipt::text,0));
    insert into public.shroud_suppression values(sha256(uuid_send(receipt)),now()+interval '91 days')
        on conflict(digest) do update set until_at=excluded.until_at;
    delete from public.shroud_playtest where participant=receipt;
    delete from public.shroud_upload_budget where bucket=receipt::text;
$$;
revoke all on function public.erase_shroud_participant(uuid) from public, anon, authenticated;
commit;
