"""Every page that is not an exercise."""
from therapy.pages.account_deletion import account_deletion_bp
from therapy.pages.auth import auth_bp
from therapy.pages.exercise_list import exercise_list_bp
from therapy.pages.family_photos import family_photos_bp
from therapy.pages.menu import menu_bp
from therapy.pages.progress import progress_bp
from therapy.pages.today import today_bp

PAGE_BLUEPRINTS = [account_deletion_bp, auth_bp, exercise_list_bp, family_photos_bp, menu_bp, progress_bp,
                   today_bp]
