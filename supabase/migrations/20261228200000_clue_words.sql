-- The hand-picked words of Ters Sözlük, and the function that picks the next one.
-- Run this before deploying the code that uses it. The old code keeps working after it.
-- The old "turkish-dictionary" table stays as a source of new words. Patients no longer see it.

create table public.clue_words (
    word text primary key
  , clue text not null
  , accepted text[] not null default '{}'
  , level smallint not null
        check (level between 1 and 3)
  , is_approved boolean not null default false
);

comment on table public.clue_words is
    'Words and clues of Ters Sözlük. The rules are in docs/agents/ters-sozluk-words.md.';
comment on column public.clue_words.accepted is
    'Other words that count as right, because they mean the same.';
comment on column public.clue_words.level is
    '1 easy, 2 medium, 3 hard.';

alter table public.clue_words enable row level security;

create policy "Logged-in users can read approved words"
on public.clue_words
for select
to authenticated
using (is_approved);

-- Newer Supabase projects do not give this by themselves
grant select on public.clue_words to authenticated;

-- The next word for the logged-in patient. Never seen words come first, then the one seen
-- longest ago, so nothing repeats until the whole list is seen.
-- wants_missed puts a missed word first, if one was last seen at least 3 days ago. Missed means
-- the last answer was not right, or needed a hint.
-- current_word is the word on screen, which may not be saved yet.
-- It runs as the caller, so patients only reach their own answers.
create function public.next_clue_word(wants_missed boolean default false, current_word text default null)
returns table (word text, clue text, accepted text[])
language sql
volatile
set search_path = ''
as $$
    with
        last_answers as (
            select distinct on (user_exercise_engagement.to_be_guessed)
                user_exercise_engagement.to_be_guessed as word
              , user_exercise_engagement."timestamp" as seen_at
              , user_exercise_engagement.result <> 'right'
                    or user_exercise_engagement.hints_used > 0 as is_missed
            from
                public.user_exercise_engagement
            where true
                and user_exercise_engagement.user_id = (select auth.uid())
                and user_exercise_engagement.exercise_name = 'reverse_dictionary'
            order by
                user_exercise_engagement.to_be_guessed
              , user_exercise_engagement."timestamp" desc
        )

    select
        clue_words.word
      , clue_words.clue
      , clue_words.accepted
    from
        public.clue_words
    left join
        last_answers
        on last_answers.word = clue_words.word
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

grant execute on function public.next_clue_word(boolean, text) to authenticated;
