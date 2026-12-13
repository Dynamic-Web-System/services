from __future__ import annotations


class UserNotFound(Exception):
    pass


class IntegrationFailure(Exception):
    pass


class MailDeliveryFailure(Exception):
    pass
