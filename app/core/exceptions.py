class KypcarAPIError(Exception):
    def __init__(self, status_code: int, detail: str = ""):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Kypcar API error {status_code}: {detail}")


class AuthenticationError(KypcarAPIError):
    pass


class WebhookRegistrationError(KypcarAPIError):
    pass


class VehicleNotFoundError(KypcarAPIError):
    pass


class ReservationError(KypcarAPIError):
    pass
