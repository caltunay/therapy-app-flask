-- Family photos: the name and relation of each photo on the Ailem page.
-- Run this before deploying the code that uses it. The old code keeps working after it.

create table public.family_photos (
    id uuid primary key
  , user_id uuid not null references auth.users (id) on delete cascade
  , name text not null check (length(name) between 1 and 30)
  , relation text not null check (length(relation) <= 30)
  , created_at timestamptz not null default now()
);

comment on table public.family_photos is
    'People and pets the patient knows. The file is private in S3 at family/<user_id>/<id>.jpg. See family_photos.py.';
comment on column public.family_photos.name is
    'What the patient says out loud. It is the right answer.';

create index family_photos_user_id on public.family_photos (user_id);

alter table public.family_photos enable row level security;

create policy "Patients can read their own photos"
on public.family_photos
for select
to authenticated
using ((select auth.uid()) = user_id);

create policy "Patients can add their own photos"
on public.family_photos
for insert
to authenticated
with check ((select auth.uid()) = user_id);

create policy "Patients can delete their own photos"
on public.family_photos
for delete
to authenticated
using ((select auth.uid()) = user_id);

grant select, insert, delete on public.family_photos to authenticated;
