import os
import sys

os.environ['LOCAL'] = 'local'
os.environ['SESSION_SECRET_KEY'] = 'test'
os.environ['SUPABASE_PROJECT_URL'] = 'https://example.supabase.co'
os.environ['SUPABASE_ANON_PUBLIC_KEY'] = 'a.b.c'
os.environ['POSTHOG_QUERY_API_KEY'] = ''

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
