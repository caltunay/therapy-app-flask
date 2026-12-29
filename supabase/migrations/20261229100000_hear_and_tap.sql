-- Resmi Bul: the patient hears a word and taps its picture. The hand-picked pictures, and the
-- function that picks the next word with its choices.
-- Run this before deploying the code that uses it. The old code keeps working after it.

-- 1. The pictures. One per word, so no two choices can ever be right.
create table public.tap_pictures (
    word text primary key
  , s3_key text not null unique
  , kind text not null
  , theme text not null
);

comment on table public.tap_pictures is
    'Words and pictures of Resmi Bul. The rules are in docs/agents/tap-pictures.md.';
comment on column public.tap_pictures.kind is
    'What the picture is, such as fruit. The hardest level shows four of one kind.';
comment on column public.tap_pictures.theme is
    'A wider group of kinds, such as food. Unrelated pictures never share a theme.';

alter table public.tap_pictures enable row level security;

create policy "Logged-in users can read the pictures"
on public.tap_pictures
for select
to authenticated
using (true);

grant select on public.tap_pictures to authenticated;

-- 2. The next word for the logged-in patient, picked like next_word. choices holds the word and
-- picture of every choice, the right one first. The others are of the same kind, or each of
-- another theme.
create function public.next_picture_choices(
    choice_count integer
  , is_same_kind boolean
  , wants_missed boolean default false
  , current_word text default null
)
returns table (word text, choices jsonb)
language sql
volatile
set search_path = ''
as $$
    with
        next_picture as materialized (
            select
                tap_pictures.word
              , tap_pictures.s3_key
              , tap_pictures.kind
              , tap_pictures.theme
            from
                public.tap_pictures
            left join
                public.last_answers('hear_and_tap') as last_answers
                on last_answers.item = tap_pictures.word
            where true
                and tap_pictures.word is distinct from next_picture_choices.current_word
            order by
                coalesce(
                    next_picture_choices.wants_missed
                    and last_answers.is_missed
                    and last_answers.seen_at < now() - interval '3 days'
                  , false
                ) desc
              , last_answers.seen_at nulls first
              , random()
            limit 1
        )

      , candidates as materialized (
            select
                tap_pictures.word
              , tap_pictures.s3_key
              , row_number() over (partition by tap_pictures.theme order by random()) as place_in_theme
            from
                public.tap_pictures
            cross join
                next_picture
            where true
                and tap_pictures.word <> next_picture.word
                and case
                        when next_picture_choices.is_same_kind then tap_pictures.kind = next_picture.kind
                        else tap_pictures.theme <> next_picture.theme
                    end
        )

      , wrong_choices as materialized (
            select
                candidates.word
              , candidates.s3_key
            from
                candidates
            where true
                and (next_picture_choices.is_same_kind or candidates.place_in_theme = 1)
            order by
                random()
            limit next_picture_choices.choice_count - 1
        )

    select
        next_picture.word
      , jsonb_build_array(jsonb_build_object('word', next_picture.word, 's3_key', next_picture.s3_key))
            || (
                select
                    jsonb_agg(jsonb_build_object('word', wrong_choices.word, 's3_key', wrong_choices.s3_key))
                from
                    wrong_choices
            ) as choices
    from
        next_picture
$$;

grant execute on function public.next_picture_choices(integer, boolean, boolean, text) to authenticated;

-- 3. The words. Claude looked at each of the 137 pictures on 2026-12-29.
insert into public.tap_pictures (word, s3_key, kind, theme)
values
    ('Aslan', 'Aslan-18797151-c3ab-4ca5-be89-bdf1e2dc56f3.jpeg', 'animal', 'animal')
  , ('Ayı', 'Ayı-5dca2e45-fd8f-4bea-a233-4151e509eee0.jpeg', 'animal', 'animal')
  , ('At', 'At-0f9bd75d-51ca-4cbd-ba75-25192f1ddc01.jpeg', 'animal', 'animal')
  , ('Fil', 'Fil-5fa91e92-0e66-4d92-98c3-1bb007f29695.jpeg', 'animal', 'animal')
  , ('Kaplan', 'Kaplan-2db1bf4f-546f-4890-94a7-80db1baf0585.jpeg', 'animal', 'animal')
  , ('Tavşan', 'Tavşan-45e69748-4072-41c2-9edc-1fb85ad02032.jpeg', 'animal', 'animal')
  , ('Geyik', 'Geyik-e2688d1c-36e2-4429-bffb-d826a8fb0c62.jpeg', 'animal', 'animal')
  , ('Kedi', 'Kedi-fd2dca26-9a4c-45ab-ae8c-e388d8ee1c50.jpeg', 'animal', 'animal')
  , ('Köpek', 'Köpek-403eae0a-7520-40b1-b392-521bea7bdafb.jpeg', 'animal', 'animal')
  , ('Domuz', 'Domuz-ccb34757-ba05-4240-9ec7-b589a6220add.jpeg', 'animal', 'animal')
  , ('Kuzu', 'Kuzu-9e7ca92d-7ccc-461a-bd56-19b774dd3da1.jpeg', 'animal', 'animal')
  , ('İnek', 'İnek-956558fe-d1e0-46a7-bd7d-071140d53790.jpeg', 'animal', 'animal')
  , ('Timsah', 'Timsah-20898724-08da-4351-83f5-26d9962f7de9.jpeg', 'animal', 'animal')
  , ('Kurbağa', 'Kurbağa-29d16519-a033-4332-adfa-55f80b9bd565.jpeg', 'animal', 'animal')
  , ('Yılan', 'Yılan-7dfcddd5-682a-4df3-9357-ad393b1835d7.jpeg', 'animal', 'animal')
  , ('Balık', 'Balık-e1977364-d794-4081-81b3-7bfee771db40.jpeg', 'animal', 'animal')
  , ('Arı', 'Arı-34143e99-7359-435f-a3ae-162e844e498a.jpeg', 'animal', 'animal')
  , ('Kelebek', 'Kelebek-37b979f0-eddb-4221-8968-7197a0973185.jpeg', 'animal', 'animal')
  , ('Yengeç', 'Yengeç-e13619a4-88bf-43a4-ad1a-de9b3001054e.jpeg', 'animal', 'animal')
  , ('Sincap', 'Sincap-cd9c48e0-96ab-42bb-a27b-c08fc85e0654.jpeg', 'animal', 'animal')
  , ('Tavuk', 'Tavuk-d363b18c-6f93-4f8f-80ea-48db59f4d969.jpeg', 'bird', 'animal')
  , ('Ördek', 'Ördek-d62667e5-4802-4246-a535-f4d89cdfd866.jpeg', 'bird', 'animal')
  , ('Papağan', 'Papağan-41aec187-7c37-41be-ba51-0e9dbaaf65ba.jpeg', 'bird', 'animal')
  , ('Karga', 'Karga-9280f9cd-ee84-45ab-ad60-ccfc7884bf14.jpeg', 'bird', 'animal')
  , ('Flamingo', 'Flamingo-67bd5bcc-918f-47a9-87e2-bac71abffed0.jpeg', 'bird', 'animal')
  , ('Ananas', 'Ananas-5b3e4a3f-1802-4bc6-8dfb-0795ebf6f877.jpeg', 'fruit', 'food')
  , ('Çilek', 'Çilek-7629c26a-48ca-4d93-8268-c3d9d9f82244.jpeg', 'fruit', 'food')
  , ('Kavun', 'Kavun-b5547658-826a-4377-8f6c-7c8b929144d7.jpeg', 'fruit', 'food')
  , ('Limon', 'Limon-e810f4cd-bfb1-480b-bd05-476e8b63a00d.jpeg', 'fruit', 'food')
  , ('Nar', 'Nar-6525d467-666f-4829-babc-ed356049f2bf.jpeg', 'fruit', 'food')
  , ('Kayısı', 'Kayısı-3364cd62-e91c-4bee-8ac2-e286b60100d4.jpeg', 'fruit', 'food')
  , ('Erik', 'Erik-a7f37486-2fe6-49c8-88e3-6b33105b2dd7.jpeg', 'fruit', 'food')
  , ('Mandalina', 'Mandalina-2fc93955-3117-445a-9d6a-cf5d520e2288.jpeg', 'fruit', 'food')
  , ('Avokado', 'Avokado-58b7f9f6-4278-4e8e-a20c-6e4a2646f104.jpeg', 'fruit', 'food')
  , ('Böğürtlen', 'Böğürtlen-b9a8bdd5-8ffc-4172-9d7e-b38dde6d050d.jpeg', 'fruit', 'food')
  , ('Biber', 'Biber-d6bbc115-560b-4ec1-8742-84d3c381ade4.jpeg', 'vegetable', 'food')
  , ('Brokoli', 'Brokoli-179b481e-c46e-41e3-8172-1a65c87864f3.jpeg', 'vegetable', 'food')
  , ('Havuç', 'Havuç-ac6e0998-30ca-4c00-91e3-61b279ae7b5b.jpeg', 'vegetable', 'food')
  , ('Karnabahar', 'Karnabahar-6fae10b2-2f8e-4546-a42f-5cdce374a55b.jpeg', 'vegetable', 'food')
  , ('Mantar', 'Mantar-5d863d30-e67a-4def-9aa0-08e4bde55b8f.jpeg', 'vegetable', 'food')
  , ('Mısır', 'Mısır-07c46b0b-8315-4104-a37d-bc752ff1117a.jpeg', 'vegetable', 'food')
  , ('Patlıcan', 'Patlıcan-05ff4ca6-52a5-4994-b3d2-47b1f8eaae55.jpeg', 'vegetable', 'food')
  , ('Turp', 'Turp-61238b8f-9c04-40bc-a218-189c55732345.jpeg', 'vegetable', 'food')
  , ('Ekmek', 'Ekmek-d93a5815-b578-43c8-b029-9c1fe05cc959.jpeg', 'dish', 'food')
  , ('Pizza', 'Pizza-be0f4b96-8e8f-4292-a388-c0da9f169d20.jpeg', 'dish', 'food')
  , ('Makarna', 'Makarna-d645a7e9-7763-400c-b96d-ef0a32003e92.jpeg', 'dish', 'food')
  , ('Çikolata', 'Çikolata-d39b119a-cdde-4080-8758-0f51afe7a663.jpeg', 'dish', 'food')
  , ('Çorba', 'Çorba-db851c25-1c90-4302-89ba-013fcaa16460.jpeg', 'dish', 'food')
  , ('Peynir', 'Peynir-463b9181-c196-4d3a-a0ee-3044b97bd97f.jpeg', 'dish', 'food')
  , ('Pasta', 'Pasta-c6b72acb-b0fa-4338-82f9-d7abc9e66894.jpeg', 'dish', 'food')
  , ('Kurabiye', 'Kurabiye-6c9fbda0-8ed8-44cc-b5e6-51b201b3342e.jpeg', 'dish', 'food')
  , ('Baklava', 'Baklava-979cc540-24d9-4939-8448-e4375cedc246.jpeg', 'dish', 'food')
  , ('Kaşık', 'Kaşık-88339853-db4f-4421-b3a0-08f82bc39e31.jpeg', 'kitchenware', 'food')
  , ('Tencere', 'Tencere-31e48d32-875f-4c3e-91d0-5549796c341c.jpeg', 'kitchenware', 'food')
  , ('Fincan', 'Fincan-a4f92603-1857-421e-b1d0-6c11bc55407a.jpeg', 'kitchenware', 'food')
  , ('Çaydanlık', 'Çaydanlık-60576bbb-f951-4951-a2bb-f3a834b95dd9.jpeg', 'kitchenware', 'food')
  , ('Kase', 'Kase-c6f2046b-d8fa-4d35-9633-d3401e7830dd.jpeg', 'kitchenware', 'food')
  , ('Kavanoz', 'Kavanoz-4d33a920-f519-4ae0-bf6f-d6d474ddeed5.jpeg', 'kitchenware', 'food')
  , ('Şişe', 'Şişe-caecfba7-6af8-480f-958f-2e7433867e19.jpeg', 'kitchenware', 'food')
  , ('Ayakkabı', 'Ayakkabı-594bf1a9-c8e2-4de5-9a6b-1c167c097060.jpeg', 'clothes', 'clothing')
  , ('Bere', 'Bere-c3b835c6-04d7-4e64-aa3c-c1da26c4d50f.jpeg', 'clothes', 'clothing')
  , ('Gömlek', 'Gömlek-4c98f1e8-b397-48f5-8d6b-628bc30f6d82.jpeg', 'clothes', 'clothing')
  , ('Kravat', 'Kravat-194f3f2b-f208-4a6e-ab41-b428bf7cbea3.jpeg', 'clothes', 'clothing')
  , ('Pantolon', 'Pantolon-896a04b7-bb39-4fad-8c6a-455b0327286d.jpeg', 'clothes', 'clothing')
  , ('Kemer', 'Kemer-62f9c9fc-0346-41dd-b51b-14cb2ab5c7aa.jpeg', 'clothes', 'clothing')
  , ('Gelinlik', 'Gelinlik-6a05a940-34b9-443b-b466-32c366704d21.jpeg', 'clothes', 'clothing')
  , ('Bornoz', 'Bornoz-e6521fca-11a3-48e1-a1ca-00e6dae654c6.jpeg', 'clothes', 'clothing')
  , ('Gözlük', 'Gözlük-3aee579d-e17a-4478-b9e7-f707ead6881c.jpeg', 'jewellery', 'clothing')
  , ('Yüzük', 'Yüzük-8a8112f2-5fff-4e96-bae6-5f3a15f6ca53.jpeg', 'jewellery', 'clothing')
  , ('Bilezik', 'Bilezik-766c8629-75bd-4233-8998-bc42cc1121b3.jpeg', 'jewellery', 'clothing')
  , ('Kol Saati', 'Kol Saati-8b40e6b5-7ed7-4e52-b096-e1ec2a4b5bff.jpeg', 'jewellery', 'clothing')
  , ('Koltuk', 'Koltuk-5063fc6d-1ea6-4788-a7f9-fa0cc721bec1.jpeg', 'furniture', 'home')
  , ('Sandalye', 'Sandalye-4a462268-2408-4884-896e-50a5174d85f3.jpeg', 'furniture', 'home')
  , ('Yatak', 'Yatak-15595e23-4f61-4887-9aa2-b0a5c60636a7.jpeg', 'furniture', 'home')
  , ('Beşik', 'Beşik-c1d4d824-aad6-4b30-a16b-5d5633f2d662.jpeg', 'furniture', 'home')
  , ('Perde', 'Perde-6a73e487-d328-4e7e-a617-aa941aa1eb1d.jpeg', 'furniture', 'home')
  , ('Küvet', 'Küvet-84526bba-3145-424d-b9c6-064132fc29c4.jpeg', 'furniture', 'home')
  , ('Lavabo', 'Banyo Lavabosu-fb7520ca-292d-40d6-8be4-a14816a40518.jpeg', 'furniture', 'home')
  , ('Televizyon', 'Televizyon-6d4f18c4-265b-407e-b451-f7176dd3b034.jpeg', 'device', 'home')
  , ('Hoparlör', 'Hoparlör-2f10b75c-0c21-431d-9fd3-4f3401ab343b.jpeg', 'device', 'home')
  , ('Kulaklık', 'Kulaklık-4c208c26-e493-43e0-a42d-14324286ac20.jpeg', 'device', 'home')
  , ('Blender', 'Blender-74937700-1e99-4355-abb1-52addf8844a2.jpeg', 'device', 'home')
  , ('Fotoğraf Makinesi', 'Fotoğraf Makinesi-9c49145c-21ed-4428-865a-14f8bf284110.jpeg', 'device', 'home')
  , ('Saç Kurutma Makinesi', 'Saç Kurutma Makinesi-7948f101-5e68-44b6-af5e-47e6b5f00dc1.jpeg', 'device', 'home')
  , ('Kitap', 'Kitap-b3f73812-a8ac-4404-9e82-e332cbce2017.jpeg', 'stationery', 'home')
  , ('Kalem', 'Tükenmez Kalem-5925f442-8638-43ba-be7c-175960e14d67.jpeg', 'stationery', 'home')
  , ('Zarf', 'Zarf-6ae12504-0ef8-4009-adf1-a9699a5b530e.jpeg', 'stationery', 'home')
  , ('Harita', 'Harita-962754df-0c65-4594-a92c-d58089e88a95.jpeg', 'stationery', 'home')
  , ('Sırt Çantası', 'Sırt Çantası-9108b9b9-76bc-4fc8-a8fd-f240bfbe8f63.jpeg', 'stationery', 'home')
  , ('Kara Tahta', 'Kara Tahta-468f796b-ef96-4837-a3f3-3d0f71293835.jpeg', 'stationery', 'home')
  , ('Şemsiye', 'Şemsiye-d4e752de-9329-4573-ba06-9936274e8e7f.jpeg', 'belonging', 'home')
  , ('Mum', 'Mum-b5cafb2f-21a0-4671-a0d5-9ad62ddec60a.jpeg', 'belonging', 'home')
  , ('Baston', 'Baston-eb8e3350-56f7-4d9f-8734-c5dd8c8dd8dd.jpeg', 'belonging', 'home')
  , ('Sepet', 'Sepet-797caa8c-b41c-490e-809a-4737f9c15f92.jpeg', 'belonging', 'home')
  , ('Dürbün', 'Dürbün-a5f6bd87-35e3-4f04-9227-143f36554af6.jpeg', 'belonging', 'home')
  , ('Ruj', 'Ruj-27915b61-e15e-49d2-8a56-58bb44c3fdb8.jpeg', 'belonging', 'home')
  , ('Parfüm', 'Parfüm-c30909cc-e93f-47ad-b02a-a29fe629dbaf.jpeg', 'belonging', 'home')
  , ('Biberon', 'Biberon-df86aec2-fc6e-4a4c-9e10-42d8eac192b9.jpeg', 'belonging', 'home')
  , ('Kilit', 'Asma Kilit-ce6b0be6-a6f9-4256-bbe2-41e58062e94d.jpeg', 'belonging', 'home')
  , ('Araba', 'Araba-a024803a-e768-412c-8beb-799cc604d626.jpeg', 'vehicle', 'vehicle')
  , ('Otobüs', 'Otobüs-86a5d23a-d290-4732-9fab-e0a22faa4c19.jpeg', 'vehicle', 'vehicle')
  , ('Bisiklet', 'Bisiklet-eeb9afb2-3d26-4323-acdc-a542fb355a59.jpeg', 'vehicle', 'vehicle')
  , ('Motosiklet', 'Motosiklet-502a142b-9ed2-4393-89dd-d4635c4def1d.jpeg', 'vehicle', 'vehicle')
  , ('Gemi', 'Gemi-16b0cb33-102d-440e-8ee2-e26de170e60a.jpeg', 'vehicle', 'vehicle')
  , ('Karavan', 'Karavan-16d0e56f-f043-442a-a1a7-8230ee7acdb4.jpeg', 'vehicle', 'vehicle')
  , ('Gitar', 'Gitar-f677b79a-b521-4166-9591-d6e0fc081eb1.jpeg', 'instrument', 'music')
  , ('Keman', 'Keman-60b5f7d3-d683-4a2d-b85c-856053f141ef.jpeg', 'instrument', 'music')
  , ('Piyano', 'Piyano-afa99e81-4018-47df-80c1-a4f58b5762bb.jpeg', 'instrument', 'music')
  , ('Davul', 'Davul-af87cf73-4a10-4eae-ab85-8942de867fab.jpeg', 'instrument', 'music')
  , ('Akordeon', 'Akordeon-cd24090a-8ede-421a-b380-e417bf5f5e10.jpeg', 'instrument', 'music')
  , ('Trompet', 'Trompet-c556c294-48c6-4a08-b31e-20b9c1ea2779.jpeg', 'instrument', 'music')
  , ('Balta', 'Balta-641378cf-87ac-4799-8e39-a895259b850d.jpeg', 'tool', 'tool')
  , ('Pense', 'Pense-c301d03f-b30b-4dbc-a2f2-b7521d373a64.jpeg', 'tool', 'tool')
  , ('Merdiven', 'Merdiven-a4ca5512-4db5-496e-a091-034b9b4d7cc8.jpeg', 'tool', 'tool')
  , ('Hortum', 'Hortum-9741d4c8-70dc-415d-93c8-d9477927664d.jpeg', 'tool', 'tool')
  , ('Fırça', 'Fırça-d09b1ddc-efc0-48ad-af86-51418426d2aa.jpeg', 'tool', 'tool')
  , ('Ağaç', 'Ağaç-24737902-d7b6-4997-8acb-90f566907686.jpeg', 'nature', 'nature')
  , ('Kaktüs', 'Kaktüs-20164a2b-0edb-4554-a883-5b4e1cd61a91.jpeg', 'nature', 'nature')
  , ('Lale', 'Lale-0f1d7ebb-01e4-466d-a2ce-c9191688e711.jpeg', 'nature', 'nature')
  , ('Papatya', 'Papatya-d320cae8-62b8-485b-9d59-16db5d34450d.jpeg', 'nature', 'nature')
  , ('Dağ', 'Dağ-4354b403-8281-439c-b423-3c19f9be74ef.jpeg', 'nature', 'nature')
  , ('Yıldırım', 'Yıldırım-d2cdb1de-c688-4f31-ba17-5cef8b9b546e.jpeg', 'nature', 'nature')
  , ('Dalga', 'Dalga-bc53719a-682b-44f3-8006-a4a50c4d12de.jpeg', 'nature', 'nature')
  , ('Doktor', 'Doktor-a10f4a8c-ad27-42f8-b8bb-047bd30c9c67.jpeg', 'job', 'person')
  , ('Astronot', 'Astronot-cc4deadf-a29a-47fc-84a7-2a161b1aab39.jpeg', 'job', 'person')
  , ('Balerin', 'Balerin-463828c5-e203-4b7d-81f3-708366fe9c41.jpeg', 'job', 'person')
  , ('Marangoz', 'Marangoz-39570c28-161a-49cb-9a88-2c719bef4113.jpeg', 'job', 'person')
  , ('Köprü', 'Köprü-7ad5e20a-5491-4129-90ec-6fba4fd44147.jpeg', 'building', 'building')
  , ('Kale', 'Kale-6f08c42f-42c8-4937-a9df-da264461fb19.jpeg', 'building', 'building')
  , ('Piramit', 'Piramit-a4fd7002-04a5-49a4-a2f5-e50ef1c6ac74.jpeg', 'building', 'building')
  , ('Stadyum', 'Stadyum-0f8dc52f-bafb-4144-b3f2-0e09907cfd7d.jpeg', 'building', 'building')
  , ('Futbol Topu', 'Futbol Topu-ae62c63f-606f-4b9e-a338-12652bc1203b.jpeg', 'play', 'play')
  , ('Tenis Raketi', 'Tenis Raketi-13f2f2d8-c6d6-4a4c-9b0c-0c4ac2240cf5.jpeg', 'play', 'play')
  , ('Satranç', 'Satranç Tahtası-7d180b72-d049-4c9d-a37a-877a3ea3979c.jpeg', 'play', 'play')
  , ('Domino', 'Domino-618bdd5d-7327-489f-8285-6e301a5d1971.jpeg', 'play', 'play')
  , ('Kaykay', 'Kaykay-9307cce2-c525-45ae-90c3-2bca91f13a2a.jpeg', 'play', 'play')
  , ('Uçurtma', 'Uçurtma-a3b9930d-9a49-468a-805e-7d875d384b0d.jpeg', 'play', 'play')
;
