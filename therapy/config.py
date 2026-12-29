"""Settings from the environment, or from the .env file on a developer's computer."""
import os

from dotenv import load_dotenv

load_dotenv()

SESSION_SECRET_KEY = os.getenv('SESSION_SECRET_KEY')

SUPABASE_KEY = os.getenv('SUPABASE_PUBLISHABLE_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')

AWS_ACCESS_KEY = os.getenv('AWS_ACCESS_KEY')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION')

POSTHOG_QUERY_API_KEY = os.getenv('POSTHOG_QUERY_API_KEY')
POSTHOG_PROJECT_ID = os.getenv('POSTHOG_PROJECT_ID')
