-- The daily session: each patient's plan, and words and sentences that come back when missed.
-- Run this before deploying the code that uses it. The old code keeps working after it.

-- 1. One row per patient: their picks, levels and today's session.
create table public.practice_plans (
    user_id uuid primary key references auth.users (id) on delete cascade
  , picks jsonb not null default '[null, null, null]'
  , levels jsonb not null default '{}'
  , strong_steps jsonb not null default '{}'
  , daily_session jsonb
);

comment on table public.practice_plans is
    'What each patient practises, at which level, and how far today''s session is. See daily_session.py.';
comment on column public.practice_plans.picks is
    'The exercise the patient picked for each of the 3 steps. null means the app picks.';
comment on column public.practice_plans.levels is
    'The level of each exercise. One that is missing is at its first level.';
comment on column public.practice_plans.strong_steps is
    'For each exercise, how many steps in a row were strong at the top level.';
comment on column public.practice_plans.daily_session is
    'The last session the patient started: its date in Turkey, its number and its steps.';

alter table public.practice_plans enable row level security;

create policy "Patients can read their own plan"
on public.practice_plans
for select
to authenticated
using ((select auth.uid()) = user_id);

create policy "Patients can add their own plan"
on public.practice_plans
for insert
to authenticated
with check ((select auth.uid()) = user_id);

create policy "Patients can change their own plan"
on public.practice_plans
for update
to authenticated
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

grant select, insert, update on public.practice_plans to authenticated;

-- 2. The logged-in patient's last answer to each word or sentence of one exercise. Missed means
-- not right on the first try, or needed a hint.
-- Boşluk saves the hidden word, with its sentence in exercise_data.
-- It runs as the caller, so patients only reach their own answers.
create function public.last_answers(exercise text)
returns table (item text, word text, seen_at timestamptz, is_missed boolean)
language sql
stable
set search_path = ''
as $$
    with
        answers as (
            select
                coalesce(
                    user_exercise_engagement.exercise_data ->> 'sentence'
                  , user_exercise_engagement.to_be_guessed
                ) as item
              , user_exercise_engagement.to_be_guessed as word
              , user_exercise_engagement."timestamp" as seen_at
              , user_exercise_engagement.result <> 'right'
                    or user_exercise_engagement.tries > 1
                    or user_exercise_engagement.hints_used > 0 as is_missed
            from
                public.user_exercise_engagement
            where true
                and user_exercise_engagement.user_id = (select auth.uid())
                and user_exercise_engagement.exercise_name = last_answers.exercise
        )

    select distinct on (answers.item)
        answers.item
      , answers.word
      , answers.seen_at
      , answers.is_missed
    from
        answers
    order by
        answers.item
      , answers.seen_at desc
$$;

-- 3. The next picture word and the next sentence. Both pick like next_clue_word: never seen first,
-- then seen longest ago. wants_missed puts one missed at least 3 days ago first.
-- needs_hints leaves out words without hints.
create function public.next_word(
    exercise text
  , needs_hints boolean default false
  , wants_missed boolean default false
  , current_word text default null
)
returns table (s3_key text, tr_word text, meaning_hint text, first_syllable text)
language sql
volatile
set search_path = ''
as $$
    select
        "speech-therapy-s3-keys".s3_key
      , "speech-therapy-s3-keys".tr_word
      , "speech-therapy-s3-keys".meaning_hint
      , "speech-therapy-s3-keys".first_syllable
    from
        public."speech-therapy-s3-keys"
    left join
        public.last_answers(next_word.exercise) as last_answers
        on last_answers.item = "speech-therapy-s3-keys".tr_word
    where true
        and "speech-therapy-s3-keys".is_confirmed
        and (not next_word.needs_hints or "speech-therapy-s3-keys".meaning_hint is not null)
        and "speech-therapy-s3-keys".tr_word is distinct from next_word.current_word
    order by
        coalesce(
            next_word.wants_missed
            and last_answers.is_missed
            and last_answers.seen_at < now() - interval '3 days'
          , false
        ) desc
      , last_answers.seen_at nulls first
      , random()
    limit 1
$$;

-- last_word is the word that was hidden the last time, or null for a new sentence.
-- Leave ease_degrees out to pick from every sentence.
create function public.next_sentence(
    exercise text
  , ease_degrees smallint[] default null
  , wants_missed boolean default false
  , current_sentence text default null
)
returns table (sentence text, last_word text)
language sql
volatile
set search_path = ''
as $$
    select
        "sentence-list".sentence
      , last_answers.word as last_word
    from
        public."sentence-list"
    left join
        public.last_answers(next_sentence.exercise) as last_answers
        on last_answers.item = "sentence-list".sentence
    where true
        and (
            next_sentence.ease_degrees is null
            or "sentence-list".ease_degree = any (next_sentence.ease_degrees)
        )
        and "sentence-list".sentence is distinct from next_sentence.current_sentence
    order by
        coalesce(
            next_sentence.wants_missed
            and last_answers.is_missed
            and last_answers.seen_at < now() - interval '3 days'
          , false
        ) desc
      , last_answers.seen_at nulls first
      , random()
    limit 1
$$;

-- 4. Ters Sözlük uses the same meaning of missed. Nothing else about it changes.
create or replace function public.next_clue_word(wants_missed boolean default false, current_word text default null)
returns table (word text, clue text, accepted text[])
language sql
volatile
set search_path = ''
as $$
    select
        clue_words.word
      , clue_words.clue
      , clue_words.accepted
    from
        public.clue_words
    left join
        public.last_answers('reverse_dictionary') as last_answers
        on last_answers.item = clue_words.word
    where true
        and clue_words.is_approved
        and clue_words.word is distinct from next_clue_word.current_word
    order by
        coalesce(
            next_clue_word.wants_missed
            and last_answers.is_missed
            and last_answers.seen_at < now() - interval '3 days'
          , false
        ) desc
      , last_answers.seen_at nulls first
      , random()
    limit 1
$$;

grant execute on function public.last_answers(text) to authenticated;
grant execute on function public.next_word(text, boolean, boolean, text) to authenticated;
grant execute on function public.next_sentence(text, smallint[], boolean, text) to authenticated;
