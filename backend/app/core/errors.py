class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, detail: object = None):
        self.code, self.message, self.status, self.detail = code, message, status, detail
        super().__init__(message)
