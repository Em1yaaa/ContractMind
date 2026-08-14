from dataclasses import dataclass


@dataclass
class LlmServiceError(Exception):
    code: str
    message: str
    status_code: int
    retryable: bool = False
