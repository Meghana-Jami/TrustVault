
from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateFileSystemStorage(FileSystemStorage):

    def __init__(self, *args, **kwargs):
        super().__init__(
            location=settings.BASE_DIR / "private_uploads",
            base_url=None,
        )

    def url(self, name):
        raise ValueError(
            "Private documents cannot be accessed through public URLs."
        )
