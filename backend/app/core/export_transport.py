"""Bound temporary download bytes and hold capacity until streaming stops."""

from collections.abc import Buffer, Iterator
from io import RawIOBase
from tempfile import TemporaryFile
from threading import BoundedSemaphore
from typing import IO
from uuid import UUID

from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from ..services.result_export import ExportKind, ExportSource, write_export
from .execution_store import ExecutionRejection, ExecutionStore
from .limits import MAX_CONCURRENT_EXPORTS, MAX_EXPORT_BYTES

_slots = BoundedSemaphore(MAX_CONCURRENT_EXPORTS)
_CHUNK_BYTES = 64 * 1024


class _BoundedWriter(RawIOBase):
    """Write sequentially so the same limit covers Joblib, JSON and archive overhead."""

    def __init__(self, file: IO[bytes], limit: int) -> None:
        """Track the bytes written without taking ownership of the temporary file."""
        self.file = file
        self.limit = limit
        self.size = 0

    def write(self, buffer: Buffer, /) -> int:
        """Reject an oversized export before writing beyond the disk budget."""
        if self.size + memoryview(buffer).nbytes > self.limit:
            raise ExecutionRejection(413, "This download exceeds the export size limit. Try a smaller artifact or export the configuration.")
        written = self.file.write(memoryview(buffer))
        self.size += written
        return written


class _Download(StreamingResponse):
    """Own the temporary download and its resource slot through the ASGI response."""

    def __init__(
        self, file: IO[bytes], filename: str, media_type: str, size: int, slots: BoundedSemaphore,
    ) -> None:
        """Stream a prepared file with an attachment name based on validated IDs."""
        self.file = file
        self.slots = slots
        super().__init__(self._chunks(), media_type=media_type, headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(size),
        })

    def _chunks(self) -> Iterator[bytes]:
        """Read a fixed amount per iteration, with disk reads handled off the event loop."""
        while chunk := self.file.read(_CHUNK_BYTES):
            yield chunk

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Release temporary resources on completion, send failure or disconnect."""
        try:
            await super().__call__(scope, receive, send)
        finally:
            try:
                self.file.close()
            finally:
                self.slots.release()


def prepare_download(store: ExecutionStore, execution_id: UUID, result_id: UUID, kind: ExportKind) -> StreamingResponse:
    """Prepare a bounded download off the event loop before sending response headers."""
    source = ExportSource(*store.export_source(execution_id, result_id))
    slots = _slots
    if not slots.acquire(blocking=False):
        raise ExecutionRejection(429, "Download capacity is busy. Retry when the active download finishes.")
    file: IO[bytes] | None = None
    try:
        file = TemporaryFile(mode="w+b")
        with _BoundedWriter(file, MAX_EXPORT_BYTES) as writer:
            write_export(writer, kind, source)
        size = file.tell()
        file.seek(0)
        extension, media_type = (
            ("json", "application/json") if kind == "configuration" else ("zip", "application/zip")
        )
        return _Download(file, f"ml-workbench-{result_id}-{kind}.{extension}", media_type, size, slots)
    except BaseException:
        try:
            if file is not None:
                file.close()
        finally:
            slots.release()
        raise
