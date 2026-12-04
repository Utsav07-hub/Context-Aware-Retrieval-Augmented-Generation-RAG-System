class ContextBuilder:

    def __init__(self, max_chars: int = 8000):
        self.max_chars = max_chars

    def build(self, documents):

        context_parts = []
        total_chars = 0

        for index, document in enumerate(
            documents,
            start=1
        ):

            metadata = document.metadata

            text = document.page_content.strip()
            document_types = {"pdf", "docx", "txt", "md", "markdown"}
            is_document = (
                metadata.get("source_type") in document_types
                or metadata.get("file_name")
                or metadata.get("page") is not None
            )

            if metadata.get("video_id") or not is_document:
                video_id = metadata.get("video_id", "unknown")
                start_time = metadata.get("start_time", 0)
                end_time = metadata.get("end_time", 0)
                location = (
                    f"Video ID: {video_id}\n"
                    f"Timestamp: {self.format_time(start_time)}"
                    f" - {self.format_time(end_time)}\n"
                )
            else:
                file_name = metadata.get("file_name") or metadata.get(
                    "source", "unknown"
                )
                location = f"Document: {file_name}\n"
                if metadata.get("page") is not None:
                    location += f"Page: {metadata['page']}\n"

            context = (
                f"[SOURCE {index}]\n"
                f"{location}"
                f"Content:\n"
                f"{text}\n"
            )

            if total_chars + len(context) > self.max_chars:
                break

            context_parts.append(context)
            total_chars += len(context)

        return "\n---\n".join(context_parts)

    @staticmethod
    def format_time(seconds):

        seconds = int(seconds)

        minutes = seconds // 60
        remaining_seconds = seconds % 60

        return f"{minutes:02d}:{remaining_seconds:02d}"