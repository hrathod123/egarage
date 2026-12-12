import os

from .settings import *


INSTALLED_APPS = [
    "daphne",
    *[
        app for app in INSTALLED_APPS
        if app != "daphne"
    ]
]


ASGI_APPLICATION = "config.asgi.application"


CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                os.environ.get(
                    "REDIS_URL",
                    "redis://127.0.0.1:6379/0"
                )
            ]
        }
    }
}