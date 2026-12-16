from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.edtech_upload import CourseMedia, deadline_status, report_deadlines


def test_deadline_report_drives_educator_view():
    records = [
        CourseMedia("c1", "l1", "a.mp4", date(2026, 9, 12), 10),
        CourseMedia("c1", "l2", "b.mp4", date(2026, 9, 11), 10),
    ]
    assert deadline_status(records[0], date(2026, 9, 12)) == "on_track"
    assert report_deadlines(records, date(2026, 9, 12)) == {"on_track": 1, "overdue": 1}
