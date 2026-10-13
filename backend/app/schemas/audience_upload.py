
from pydantic import BaseModel


class AudienceUploadFailure(BaseModel):
    row: int
    email: str | None = None
    reason: str


class AudienceUploadSummary(BaseModel):
    total_rows: int
    added: int
    failed: int
    failures: list[AudienceUploadFailure]
