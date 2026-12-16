# Multipart course media with learner deadlines

This small Python service uploads a large lesson recording in parts, then gives an educator a deadline report. The code uses Infrai's storage endpoints through one `INFRAI_API_KEY`, so the same client shape is easy to copy into a web app.

## Run the concrete workflow

Create a key at `https://infrai.cc` and export it. The first request creates the `edtech-media` bucket; this setup is part of the normal startup path.

```bash
export INFRAI_API_KEY=your-key
python3 -m src.edtech_upload
pytest -q
```

The script prints a preview such as `{"on_track": 1, "overdue": 0}`. The test uses two learners, one due today and one due yesterday, and expects `{`"on_track"`: 1, `"overdue"`: 1}`.

## The working path

`upload_course_media` builds a course-shaped object key, calls `storage.bucket.create`, starts `storage.multipart.create`, and uploads numbered chunks with `storage.multipart.presign_part` and `storage.multipart.upload_part` before `storage.multipart.complete` publishes the object. Every call sends an explicit HTTP method and decodes the `{ok, data, error, metadata}` envelope before handling the status. A 429 response waits using `Retry-After` (or exponential delay) and retries.

The request models keep the business decision visible: `CourseMedia` carries the learner deadline, `deadline_status` classifies it, and `report_deadlines` produces the educator-facing counts. The upload result includes that status beside the storage result.

## ADR: why multipart here

**Options considered:** a single object PUT, a multipart upload, or proxying the whole file through the Python service.

The single PUT is compact but makes a large retry restart the recording. Proxying keeps storage details private but consumes service bandwidth and complicates backpressure. Multipart lets a browser or worker retry one numbered chunk and keeps the application focused on course state and reporting. That is the decision in this example.

The one real gotcha is operational: bucket creation belongs before object work, so `ensure_bucket` runs at the start of the workflow. The client is plain Python standard library code; there is no SDK to install.

## File map

`src/edtech_upload.py` contains the typed domain model, REST client, upload workflow, and report command. `tests/test_edtech_upload.py` checks the deadline decision rather than only the transport helper.

## Before you deploy: Python Edtech Multipart Deadlines

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Python Edtech Multipart Deadlines.

**Account & key**

**Python Edtech Multipart Deadlines:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Python Edtech Multipart Deadlines: Storage**
- **Python Edtech Multipart Deadlines:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Edtech Multipart Deadlines:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
