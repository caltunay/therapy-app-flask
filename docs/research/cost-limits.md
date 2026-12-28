# What does the app cost as users grow?

Research for [issue 6](https://github.com/caltunay/therapy-app-flask/issues/6). Prices read on 28 December 2026, in US dollars.

## Short answer
- **The first thing to break is the server, not a quota.** With gunicorn's default settings, one person on the breathing page blocks everyone else. That can happen with 2 users.
- **The first free limit to run out is Google speech-to-text, at about 5 users.** It does not stop. It bills: about $1.56 a month at 10 users, $29 at 100, $299 at 1,000.
- **The first Supabase limit is traffic, at about 28 users.** The cause is code that downloads a whole list to pick one word. The fix is small.
- **Cheapest plan:** fix the breathing page and the list downloads, limit speech-to-text, keep photos in S3 and shrink them, save each audio clip once. My estimate is then about $0 at 10 and 100 users, and a few dollars a month at 1,000.

## Assumptions (guesses, not measurements)
"User" means someone who practises **every day**. If people practise half the days, double the user counts below.

| Per user | Value |
|---|---|
| Sessions and answers | 1 session a day, 30 answers each = 900 answers a month |
| List downloads | 2 per answer, 100 KB each (1,000 rows x about 100 bytes) |
| Speaking | 5 recordings a session, 5 seconds each = 12.5 minutes a month |
| Audio plays | 1 per answer, 25 characters on average = 22,500 characters a month |
| Pictures shown | 20 a session, 150 KB each = 90 MB a month |
| Family photos | 20 photos. 4 MB each straight from a phone, or 150 KB each after shrinking |
| Saved answer | 200 bytes with indexes = 180 KB a month |
| PostHog events | 100 a session = 3,000 a month |

## Which free limit runs out first
| Limit | Free amount | Arithmetic | Runs out at |
|---|---|---|---|
| Google speech-to-text | 60 min a month [1] | 60 / 12.5 | **5 users** |
| Supabase Storage, phone-size photos | 1 GB [2] | 1,000 MB / 80 MB | 12 users |
| Supabase traffic, code as it is | 5 GB a month [2] | 5 GB / 180 MB | **28 users** |
| Supabase Storage, shrunk photos | 1 GB [2] | 1,000 MB / 3 MB | 333 users |
| PostHog events | 1 million a month [3] | 1,000,000 / 3,000 | 333 users |
| S3 downloads | 100 GB a month [4] | 100 GB / 90 MB | 1,111 users |

## Usage at 10, 100 and 1,000 users
| Per month | 10 | 100 | 1,000 |
|---|---|---|---|
| Supabase traffic now (limit 5 GB) | 1.8 GB | **18 GB** | **180 GB** |
| Supabase traffic after the fix (about 3 KB per answer) | 0.03 GB | 0.3 GB | 2.7 GB |
| Saved answers | 1.8 MB | 18 MB | 180 MB |
| Months until the database is full (447 MB left) | 248 | 25 | **2.5** |
| Speech-to-text minutes (60 free) | **125** | **1,250** | **12,500** |
| Speech-to-text bill at $0.024 a minute [1] | $1.56 | $28.56 | $298.56 |
| Shrunk photos in total | 0.03 GB | 0.3 GB | 3 GB |
| S3 downloads (100 GB free) | 0.9 GB | 9 GB | 90 GB |
| gTTS requests per day | 300 | 3,000 | 30,000 |
| PostHog events (1 million free) | 30,000 | 300,000 | **3 million** |

Bold means over the limit. The 447 MB is 500 MB minus the 53 MB used today. Other projects in the same organization make it smaller.

## Service by service
**Server (breathing page).** [`breathing.py`](https://github.com/caltunay/therapy-app-flask/blob/10eb4f4/breathing.py#L38-L111) keeps one request open and sleeps between frames. Gunicorn defaults to 1 worker that handles one request at a time, and kills it after 30 seconds of silence [5]. I ran this page locally on gunicorn 23.0.0 with default settings: a second visitor waited **29 seconds**, then the worker was killed. With `--worker-class gthread --threads 20` and 5 people breathing, a visitor waited 0.001 seconds. Railway's builder starts Flask with plain `gunicorn`, so it uses the defaults unless someone set a custom command [6].
*Fix:* use threads today. Later, run the animation in the browser, which needs no open connection.

**Supabase traffic.** [`data_services.py`](https://github.com/caltunay/therapy-app-flask/blob/10eb4f4/data_services.py#L17-L64) and [`reverse_dictionary.py`](https://github.com/caltunay/therapy-app-flask/blob/10eb4f4/reverse_dictionary.py#L19-L38) download up to about 1,000 rows and keep one, so about 99.9% is wasted. Fill in the blanks does this 5 times per question. Database replies count as traffic, and the limit covers the whole organization [2]. After a warning and a grace period, requests fail with error 402 until the next billing month [7].
*Fix:* keep the word and sentence lists in server memory, or ask the database for one random row.

**Supabase database.** The limit is 500 MB, judged on the daily average across the organization [8]. Answers only matter at 1,000 users.
*Fix:* keep 30 days of single answers (180 MB at 1,000 users) and one summary row per user and day (6 MB a month). That lasts about 44 months: (447 - 180) / 6. The dictionary is 24 MB with 133,034 rows, but the current query reaches only about the first 1,000, so most of it could go.

**Supabase pausing.** Free projects pause after 7 days of low activity. A few database requests a day are normally enough to prevent it. A warning email comes about a week before, and a paused project can be restored for 1 year [9]. The risk is the quiet time before and between pilots.

**Supabase emails.** The built-in sender allows only **2 emails an hour** for the whole project [10]. Sign-up and password reset both use it. If three families sign up in the same hour, the third gets no email.
*Fix:* connect your own email sender before the pilot. The default then becomes 30 new users an hour [11].

**Photos.** Keep them in S3. After its 100 free GB, S3 charges $0.09 per GB [4]. At 1,000 users, storage is 3.2 GB x $0.0245 = $0.08 and downloads are 600,000 x $0.0043 per 10,000 = $0.26, so about **$0.34 a month** (Frankfurt prices) [4]. The same pictures in Supabase Storage would pass 5 GB at about 55 users.
*Fix:* shrink each photo to about 1,000 pixels on upload. The app also makes a new signed link each time, so browsers cannot reuse a picture they already have. Reuse the link for an hour.

**Speech-to-text.** Only the word pronunciation exercise uses it. Time is rounded up to the second, and replies with no words are billed too [1]. When Google hears nothing, [the code tries up to 7 more times](https://github.com/caltunay/therapy-app-flask/blob/10eb4f4/word_pronunciation.py#L39-L113), so one silent recording can be billed up to 8 times.
*Fix:* retry only on errors, not on silence. Set a daily limit in the app. Cheapest of all: let the patient hear their own recording and mark it themselves, which costs nothing. Google's cheaper $0.016 rate needs data logging [1], which means sharing patients' voices, so avoid it.

**Text-to-speech (gTTS).** gTTS says it uses an "undocumented" Google Translate feature, is not affiliated with Google, and can break without notice [12]. There is no published limit, so I cannot say at how many users it fails. Users have reported "Too Many Requests" errors [13]. All requests come from one server, so a block would silence the app for everyone. Google's terms also forbid automated access that ignores the rules in a site's robots.txt [14].
*Fix:* move to the official Google Text-to-Speech. It gives 4 million free characters a month for Standard and WaveNet voices, then $4 per million [15], and has Turkish voices [16]. Without saving clips, that covers about 177 users (4,000,000 / 22,500), and 1,000 users cost about $74. If each clip is made once and saved, 1,000 words, 1,000 sentences and 1,000 definitions need about 138,000 characters, once. That stays free at any size.

**PostHog.** Over the limit, the free plan stops collecting until the next month and never charges [3]. The daily minutes chart would then show gaps. Free history is 1 year [3]. Every home page visit also runs a query, and those have a limit of 2,400 an hour plus an hourly data budget [17].
*Fix:* turn off automatic click tracking (1,000 users fit if a session sends 33 events or fewer), and save the chart data for an hour per user.

**Hosting (Railway).** The free plan includes $5 of use a month. When it runs out, **the app stops until the next month** [18]. Memory costs $10 per GB a month and a processor $20 a month [19]. The app used 168 MB when I loaded it locally, so about 0.2 GB x $10 = $2 a month if always on, plus processor time and traffic. That fits in $5 at 10 users and probably at 100. The next plan is $5 a month and includes $5 of use [18].

## What to do, in order
1. Start gunicorn with threads. Before the pilot, free.
2. Set up an email sender. Before the pilot.
3. Stop retrying silent recordings, and set a daily speech-to-text limit. Before the pilot.
4. Stop downloading whole lists. Before about 25 users.
5. Shrink photos on upload and keep them in S3. When family photos are built.
6. Move to official text-to-speech and save each clip. Before going public.
7. Summarise old answers and cut PostHog events. Before about 300 users.

If this is not enough, Supabase Pro is $25 a month with 250 GB of traffic and 8 GB of database, and never pauses [2].

## What I could not verify
- **Real usage.** I did not open any account or the live database. The 53 MB, 24 MB, row count and 1,300 images were given to me. Sizes of rows, pictures and photos are guesses. If the S3 pictures are 1 MB, the 100 GB runs out at about 166 users.
- **Compression.** If Supabase counts compressed data, the traffic problem starts later than 28 users.
- **Railway setup:** which plan and start command the app uses, and the price of outgoing traffic.
- **S3 region**, and whether the account has other free credits.
- **gTTS:** its real request limit, and what the robots.txt of Google Translate says.
- **Official text-to-speech:** whether Google's terms allow saving clips for reuse. Check before step 6.
- **Pages I could not open here:** [14] and [16] were read through search results only. Railway pages were read through Railway's docs search, and S3 prices through AWS's public price files.

## Sources
1. [Google speech-to-text pricing](https://cloud.google.com/speech-to-text/pricing) (V1, which the app uses)
2. [Supabase billing](https://supabase.com/docs/guides/platform/billing-on-supabase), [traffic](https://supabase.com/docs/guides/platform/manage-your-usage/egress), [storage](https://supabase.com/docs/guides/platform/manage-your-usage/storage-size)
3. [PostHog: price of an event](https://posthog.com/docs/billing/what-you-pay-for-per-event), [PostHog FAQ](https://posthog.com/faq)
4. AWS price files: [S3 Frankfurt](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/eu-central-1/index.json), [data transfer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/current/eu-central-1/index.json)
5. [Gunicorn 23 settings](https://github.com/benoitc/gunicorn/blob/23.0.0/docs/source/settings.rst): `workers`, `worker_class`, `timeout`
6. [Railpack, Python](https://github.com/railwayapp/railpack/blob/main/docs/src/content/docs/languages/python.md)
7. [Supabase fair use policy](https://supabase.com/docs/guides/platform/billing-faq#fair-use-policy)
8. [Supabase database size](https://supabase.com/docs/guides/platform/database-size)
9. [Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)
10. [Supabase sign-in limits](https://supabase.com/docs/guides/auth/rate-limits), value in [Supabase's config file](https://github.com/supabase/supabase/blob/master/packages/shared-data/config.ts)
11. [Supabase production checklist](https://supabase.com/docs/guides/deployment/going-into-prod)
12. [gTTS 2.5.4 README](https://pypi.org/project/gTTS/2.5.4/)
13. [gTTS issue 259](https://github.com/pndurette/gTTS/issues/259) (title only)
14. [Google Terms of Service](https://policies.google.com/terms?hl=en-US)
15. [Google text-to-speech pricing](https://cloud.google.com/text-to-speech/pricing)
16. [Google text-to-speech voices](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types)
17. [PostHog API limits](https://posthog.com/docs/api), [query budget](https://posthog.com/docs/api/queries#hourly-read-budget)
18. [Railway free plan](https://docs.railway.com/pricing/free-plan), [plans](https://docs.railway.com/pricing/plans)
19. [Railway prices](https://docs.railway.com/platform/compare-to-northflank#railway-2)
