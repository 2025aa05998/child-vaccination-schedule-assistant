"""In-memory mock backend used to demonstrate a confirmed write and failure."""

from datetime import date


class MockServiceError(Exception):
    """The simulated history service could not complete a write."""


class MockHistoryService:
    def __init__(self) -> None:
        self.fail_next_write = False

    def save_dose(self, doses: dict[tuple[str, str], date], key: tuple[str, str], administered: date) -> None:
        if self.fail_next_write:
            self.fail_next_write = False
            raise MockServiceError("simulated service outage")
        doses[key] = administered
