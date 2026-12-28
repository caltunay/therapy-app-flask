-- Save one answer per item, and pick random items inside the database.
-- Run this before deploying the code that uses it. The old code keeps working after it.

-- 1. New columns. The table is empty, so the new rules cannot fail on old rows.
alter table public.user_exercise_engagement
    alter column user_id set not null
  , add column result text not null
        check (result in ('right', 'close', 'wrong', 'skipped'))
  , add column score smallint not null
        check (score between 0 and 100)
  , add column tries smallint not null
        check (tries >= 0)
  , add column hints_used smallint not null default 0
        check (hints_used >= 0)
  , add column difficulty text
;

comment on table public.user_exercise_engagement is
    'One answer per item. A later try on the same item updates its row. Audio is never saved.';

-- 2. Random picks. Each returns one row, so the app no longer downloads whole lists.
-- They run as the caller, so the read rules on the tables still apply.
create function public.random_word()
returns table (s3_key text, eng_word text, tr_word text)
language sql
volatile
set search_path = ''
as $$
    select
        "speech-therapy-s3-keys".s3_key
      , "speech-therapy-s3-keys".eng_word
      , "speech-therapy-s3-keys".tr_word
    from
        public."speech-therapy-s3-keys"
    where true
        and "speech-therapy-s3-keys".is_confirmed
    order by random()
    limit 1
$$;

-- Leave ease_degrees out to pick from every sentence
create function public.random_sentence(ease_degrees smallint[] default null)
returns table (sentence text, ease_degree smallint)
language sql
volatile
set search_path = ''
as $$
    select
        "sentence-list".sentence
      , "sentence-list".ease_degree
    from
        public."sentence-list"
    where true
        and (
            random_sentence.ease_degrees is null
            or "sentence-list".ease_degree = any (random_sentence.ease_degrees)
        )
    order by random()
    limit 1
$$;

-- Sorting all 133,000 rows takes about 0.3 seconds, so this jumps to a random id instead
create function public.random_dictionary_entry()
returns table (word text, description_formatted text)
language sql
volatile
set search_path = ''
as $$
    with
        random_id as materialized (
            select
                floor(random() * max("turkish-dictionary".id)) + 1 as id
            from
                public."turkish-dictionary"
        )

    select
        "turkish-dictionary".word::text
      , "turkish-dictionary".description_formatted
    from
        public."turkish-dictionary"
    where true
        and "turkish-dictionary".id >= (select random_id.id::bigint from random_id)
    order by "turkish-dictionary".id
    limit 1
$$;
