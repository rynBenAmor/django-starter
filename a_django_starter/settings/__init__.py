from decouple import config

if config("DJANGO_IS_PRODUCTION", default=True, cast=bool):
    from .prod import *  # noqa: F401, F403
else:
    from .dev import *  # noqa: F401, F403
