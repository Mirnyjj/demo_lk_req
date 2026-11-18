from io import BytesIO

from django.conf import settings
from rest_framework.parsers import JSONParser

from .errors import ApiFailure


class LimitedJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
        body = stream.read(limit + 1)
        if len(body) > limit:
            raise ApiFailure(
                "REQUEST_TOO_LARGE", 413, "Запрос превышает допустимый размер."
            )
        return super().parse(BytesIO(body), media_type, parser_context)
