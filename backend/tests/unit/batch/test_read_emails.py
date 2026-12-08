import backend.database.models  # noqa: F401
from backend.batch.enroll_students import read_emails


def test_read_emails_validates_and_deduplicates(tmp_path):
    path = tmp_path / "emails.txt"
    path.write_text(
        "\ufeff# Student list\n\n Student@EXAMPLE.COM \nstudent@example.com\ninvalid\n",
        encoding="utf-8",
    )
    emails, counts = read_emails(path)
    assert emails == ["student@example.com"]
    assert counts["duplicates"] == 1
    assert counts["invalid"] == 1
