"""Application-level errors, independent of HTTP and framework details."""


class CoreError(Exception):
    status_code = 500
    code = "application_error"


class InvalidTickerError(CoreError):
    status_code = 422
    code = "invalid_ticker"


class InvalidTimeRangeError(CoreError):
    status_code = 422
    code = "invalid_time_range"


class PriceNotFoundError(CoreError):
    status_code = 404
    code = "price_not_found"


class DeribitClientError(CoreError):
    status_code = 502
    code = "deribit_error"


class PriceCollectionError(CoreError):
    code = "price_collection_failed"


class ServiceUnavailableError(CoreError):
    status_code = 503
    code = "service_unavailable"
