
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import Storage, FileSystemStorage
from django.utils.deconstruct import deconstructible

from storages.backends.s3 import S3Storage


@deconstructible
class PrivateFileSystemStorage(Storage):

    def __init__(self):
        enabled_value = os.environ.get("TIGRIS_STORAGE_ENABLED")

        if enabled_value is None:
            use_tigris = not settings.DEBUG
        else:
            use_tigris = enabled_value.strip().lower() in (
                "true", "1", "yes", "on"
            )

            if not settings.DEBUG and not use_tigris:
                raise ImproperlyConfigured(
                    "Tigris storage must be enabled in production."
                )

        if use_tigris:
            required_variables = [
                "AWS_ACCESS_KEY_ID",
                "AWS_SECRET_ACCESS_KEY",
                "AWS_STORAGE_BUCKET_NAME",
                "AWS_S3_ENDPOINT_URL",
                "AWS_S3_REGION_NAME",
            ]

            missing = [
                name for name in required_variables
                if not os.environ.get(name)
            ]

            if missing:
                raise ImproperlyConfigured(
                    "Missing Tigris configuration: "
                    + ", ".join(missing)
                )

            self._backend = S3Storage(
                access_key=os.environ["AWS_ACCESS_KEY_ID"],
                secret_key=os.environ["AWS_SECRET_ACCESS_KEY"],
                bucket_name=os.environ["AWS_STORAGE_BUCKET_NAME"],
                endpoint_url=os.environ["AWS_S3_ENDPOINT_URL"],
                region_name=os.environ["AWS_S3_REGION_NAME"],
                default_acl=None,
                file_overwrite=False,
                querystring_auth=True,
                addressing_style="virtual",
            )

        else:
            self._backend = FileSystemStorage(
                location=settings.BASE_DIR / "private_uploads",
                base_url=None,
            )

    def open(self, name, mode="rb"):
        return self._backend.open(name, mode)

    def save(self, name, content, max_length=None):
        return self._backend.save(
            name,
            content,
            max_length=max_length,
        )

    def delete(self, name):
        return self._backend.delete(name)

    def exists(self, name):
        return self._backend.exists(name)

    def listdir(self, path):
        return self._backend.listdir(path)

    def size(self, name):
        return self._backend.size(name)

    def path(self, name):
        return self._backend.path(name)

    def url(self, name):
        raise ValueError(
            "Private documents cannot be accessed through public URLs."
        )

    def get_accessed_time(self, name):
        return self._backend.get_accessed_time(name)

    def get_created_time(self, name):
        return self._backend.get_created_time(name)

    def get_modified_time(self, name):
        return self._backend.get_modified_time(name)
