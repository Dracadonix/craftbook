"""Settings for running Craftbook on your own computer."""
from .base import *  # noqa: F401,F403
from .base import SECRET_KEY, env_bool, env_list

DEBUG = env_bool("DJANGO_DEBUG", True)
# A throwaway key is fine locally; production refuses to start without a real one.
SECRET_KEY = SECRET_KEY or "local-dev-only-not-secret"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")

# Emails (like password resets) are printed in the terminal instead of sent.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
