"""Multipart course-media workflow with a small Infrai REST client."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode()
        for attempt in range(4):
            req = urllib.request.Request(self.base_url + path, data=payload, method=method)
            req.add_header("Authorization", "Bearer " + self.api_key)
            req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    status, raw, headers = response.status, response.read(), response.headers
            except urllib.error.HTTPError as exc:
                status, raw, headers = exc.code, exc.read(), exc.headers
            except urllib.error.URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue
            env = json.loads(raw.decode())
            if not env.get("ok"):
                error = env.get("error") or {}
                if status == 429 and attempt < 3:
                    delay = int(headers.get("Retry-After", 2**attempt))
                    time.sleep(delay)
                    continue
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return env.get("data")
        raise RuntimeError("request retries exhausted")

    def ensure_bucket(self, name: str) -> None:
        self.call("POST", "/v1/storage/bucket/create", {"name": name})

    def multipart_create(self, bucket: str, key: str, content_type: str) -> dict[str, Any]:
        # Capability marker: storage.multipart.create
        return self.call("POST", f"/v1/storage/multipart/create/{bucket}", {"key": key, "content_type": content_type})

    def presign_part(self, upload_id: str, part_number: int) -> dict[str, Any]:
        return self.call("POST", f"/v1/storage/multipart/presign_part/{upload_id}/{part_number}", {"upload_id": upload_id, "part_number": part_number})

    def upload_part(self, upload_id: str, part_number: int, data: bytes) -> dict[str, Any]:
        return self.call("PUT", f"/v1/storage/multipart/upload_part/{upload_id}/{part_number}", {"upload_id": upload_id, "part_number": part_number, "data_base64": base64.b64encode(data).decode()})

    def complete(self, upload_id: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
        return self.call("POST", f"/v1/storage/multipart/complete/{upload_id}", {"parts": parts})


@dataclass(frozen=True)
class CourseMedia:
    course_id: str
    learner_id: str
    title: str
    deadline: date
    size_bytes: int


def deadline_status(media: CourseMedia, today: date) -> str:
    return "overdue" if today > media.deadline else "on_track"


def upload_course_media(client: InfraiClient, media: CourseMedia, chunks: list[bytes], bucket: str = "edtech-media") -> dict[str, Any]:
    client.ensure_bucket(bucket)
    key = f"courses/{media.course_id}/{media.learner_id}/{media.title}"
    created = client.multipart_create(bucket, key, "video/mp4")
    upload_id = created["upload_id"]
    parts = []
    for number, chunk in enumerate(chunks, 1):
        signed = client.presign_part(upload_id, number)
        uploaded = client.upload_part(upload_id, number, chunk)
        parts.append({"part_number": number, "etag": uploaded.get("etag", signed.get("etag"))})
    result = client.complete(upload_id, parts)
    return {"course_id": media.course_id, "learner_id": media.learner_id, "object_key": key, "deadline_status": deadline_status(media, date.today()), "upload": result}


def report_deadlines(records: list[CourseMedia], today: date) -> dict[str, int]:
    statuses = [deadline_status(item, today) for item in records]
    return {"on_track": statuses.count("on_track"), "overdue": statuses.count("overdue")}


if __name__ == "__main__":
    example = CourseMedia("python-101", "learner-7", "lesson-01.mp4", date(2026, 10, 1), 8)
    upload_course_media(InfraiClient(), example, [b"demo mp4"])
    print(json.dumps({"preview": report_deadlines([example], date(2026, 9, 12))}, indent=2))
