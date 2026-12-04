from pydantic import BaseModel


class ChatRequest(BaseModel):
    source_id: str
    question: str


class ChatSource(BaseModel):
    source_number: int
    video_id: str | None = None
    video_title: str | None = None
    start_time: float | None = None
    end_time: float | None = None
    source: str | None = None
    chunk_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]