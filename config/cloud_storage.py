from django.urls import reverse
from storages.backends.s3 import S3Storage


class SupabaseMediaStorage(S3Storage):

    def url(self, name, parameters=None,
            expire=None, http_method=None):

        return reverse(
            "deployment_media",
            kwargs={"name": name}
        )