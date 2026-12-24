from pathlib import Path

EXAM_PAPER_UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads" / "exam-papers"
MAX_EXAM_PAPER_SIZE = 20 * 1024 * 1024
EXAM_PAPER_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK\x03\x04"),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK\x03\x04"),
    ".xls": ("application/vnd.ms-excel", bytes.fromhex("D0CF11E0A1B11AE1")),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
}
