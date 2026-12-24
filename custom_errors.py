class InvalidDatabaseNameError(ValueError):
    pass


class UserCancelledError(Exception):
    pass


class DatabaseConnectionFailedError(RuntimeError):
    def __init__(self, readable_message, is_authentication_failure=False):
        super().__init__(readable_message)
        self.is_authentication_failure = is_authentication_failure


class InvalidTableNameError(ValueError):
    pass


class MissingDatabaseContextError(ValueError):
    pass


class UnsafeQueryError(ValueError):
    pass


class QuestionNotAnswerableError(ValueError):
    pass


class QueryDeclinedByUserError(Exception):
    pass


class DailyQuotaExhaustedError(RuntimeError):
    pass
