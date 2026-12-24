from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
import re
from typing import Optional
import openpyxl


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")


def _cell_str(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def _parse_int(value: object) -> Optional[int]:
    text = _cell_str(value)
    if not text:
        return None
    try:
        dec = Decimal(text)
        if dec.is_finite() and dec == dec.to_integral_value():
            return int(dec)
    except (InvalidOperation, ValueError):
        return None
    return None


def _parse_decimal(value: object) -> Optional[Decimal]:
    text = _cell_str(value)
    if not text:
        return None
    try:
        dec = Decimal(text)
        if dec.is_finite():
            return dec
    except InvalidOperation:
        return None
    return None


def split_total_marks(total_marks: Decimal, question_count: int) -> list[Decimal]:
    if question_count <= 0:
        return []
    total_cents = int((total_marks * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    base_cents, extra_cents = divmod(total_cents, question_count)
    return [
        Decimal(base_cents + (1 if index < extra_cents else 0)) / 100
        for index in range(question_count)
    ]


_Q_NUM_KEYS = {"s_no", "sno", "sr_no", "q_no", "qno", "question_no", "question_number", "question_id"}
_Q_TEXT_KEYS = {"questions", "question", "question_text"}
_OPT_A_KEYS = {"option_1", "option1", "option_a", "a", "opt_1", "opt_a"}
_OPT_B_KEYS = {"option_2", "option2", "option_b", "b", "opt_2", "opt_b"}
_OPT_C_KEYS = {"option_3", "option3", "option_c", "c", "opt_3", "opt_c"}
_OPT_D_KEYS = {"option_4", "option4", "option_d", "d", "opt_4", "opt_d"}
_ANS_KEYS = {"correct_answer", "correct_option", "answer", "answer_key", "key"}
_MARKS_KEYS = {"marks", "mark", "score"}
_NEG_KEYS = {"negative_marks", "neg_marks", "negative"}


def _extract_tabular_questions(rows: list[tuple]) -> dict[int, dict]:
    """Parses Sheet1 format: S.NO | Questions | Option 1 | Option 2 | Option 3 | Option4 (+ optional Answer/Marks)."""
    header_idx = None
    col_map: dict[str, int] = {}
    for idx, row in enumerate(rows[:20]):
        normalized = [_norm(c) for c in row]
        has_q_col = any(c in _Q_TEXT_KEYS for c in normalized)
        has_opt = any(c in _OPT_A_KEYS for c in normalized)
        if has_q_col and has_opt:
            header_idx = idx
            for c_idx, cname in enumerate(normalized):
                if cname in _Q_NUM_KEYS and "q_num" not in col_map:
                    col_map["q_num"] = c_idx
                elif cname in _Q_TEXT_KEYS and "q_text" not in col_map:
                    col_map["q_text"] = c_idx
                elif cname in _OPT_A_KEYS and "opt_a" not in col_map:
                    col_map["opt_a"] = c_idx
                elif cname in _OPT_B_KEYS and "opt_b" not in col_map:
                    col_map["opt_b"] = c_idx
                elif cname in _OPT_C_KEYS and "opt_c" not in col_map:
                    col_map["opt_c"] = c_idx
                elif cname in _OPT_D_KEYS and "opt_d" not in col_map:
                    col_map["opt_d"] = c_idx
                elif cname in _ANS_KEYS and "answer" not in col_map:
                    col_map["answer"] = c_idx
                elif cname in _MARKS_KEYS and "marks" not in col_map:
                    col_map["marks"] = c_idx
                elif cname in _NEG_KEYS and "negative_marks" not in col_map:
                    col_map["negative_marks"] = c_idx
            break

    if header_idx is None:
        return {}

    questions: dict[int, dict] = {}
    seq = 1
    for row in rows[header_idx + 1 :]:
        q_text = _cell_str(row[col_map["q_text"]]) if "q_text" in col_map and col_map["q_text"] < len(row) else ""
        if not q_text:
            continue
        q_num = (
            _parse_int(row[col_map["q_num"]])
            if "q_num" in col_map and col_map["q_num"] < len(row)
            else None
        ) or seq
        seq = q_num + 1

        def _get(key: str) -> str:
            c_idx = col_map.get(key)
            return _cell_str(row[c_idx]) if c_idx is not None and c_idx < len(row) else ""

        ans = _get("answer").upper()
        if ans in {"1", "OPTION 1", "OPTION1", "OPTION A"}:
            ans = "A"
        elif ans in {"2", "OPTION 2", "OPTION2", "OPTION B"}:
            ans = "B"
        elif ans in {"3", "OPTION 3", "OPTION3", "OPTION C"}:
            ans = "C"
        elif ans in {"4", "OPTION 4", "OPTION4", "OPTION D"}:
            ans = "D"

        questions[q_num] = {
            "question_number": q_num,
            "question_text": q_text,
            "option_a": _get("opt_a"),
            "option_b": _get("opt_b"),
            "option_c": _get("opt_c"),
            "option_d": _get("opt_d"),
            "correct_option": ans if ans in {"A", "B", "C", "D"} else "",
            "marks": _parse_decimal(_get("marks")),
            "negative_marks": _parse_decimal(_get("negative_marks")),
        }
    return questions


def _extract_stacked_questions(rows: list[tuple]) -> dict[int, dict]:
    """Parses stacked Aptitude Test sheet format: row N = (q_num, text), row N+1 = (None, '(A) ...', '(B) ...', '(C) ...', '(D) ...')."""
    questions: dict[int, dict] = {}
    i = 0
    while i < len(rows):
        row = rows[i]
        q_num = _parse_int(row[0]) if len(row) > 0 else None
        q_text = _cell_str(row[1]) if len(row) > 1 else ""
        if q_num is not None and q_text and i + 1 < len(rows):
            opt_row = rows[i + 1]
            opts = [_cell_str(c) for c in opt_row[1:5]]
            cleaned = [re.sub(r"^\([A-Da-d]\)\s*", "", o).strip() for o in opts]
            if len(cleaned) >= 4 and any(cleaned):
                questions[q_num] = {
                    "question_number": q_num,
                    "question_text": q_text,
                    "option_a": cleaned[0],
                    "option_b": cleaned[1],
                    "option_c": cleaned[2],
                    "option_d": cleaned[3],
                    "correct_option": "",
                    "marks": None,
                    "negative_marks": None,
                }
                i += 2
                continue
        i += 1
    return questions


def _extract_answer_key_rows(rows: list[tuple]) -> dict[int, dict]:
    """Parses Sheet2 / Answer Key sheet regardless of header row offset."""
    header_idx = None
    col_map: dict[str, int] = {}
    for idx, row in enumerate(rows[:20]):
        normalized = [_norm(c) for c in row]
        q_col = next((i for i, c in enumerate(normalized) if c in _Q_NUM_KEYS or c == "question"), None)
        a_col = next((i for i, c in enumerate(normalized) if c in _ANS_KEYS), None)
        if q_col is not None and a_col is not None:
            header_idx = idx
            col_map["q_num"] = q_col
            col_map["answer"] = a_col
            for c_idx, cname in enumerate(normalized):
                if cname in _MARKS_KEYS and "marks" not in col_map:
                    col_map["marks"] = c_idx
                elif cname in _NEG_KEYS and "negative_marks" not in col_map:
                    col_map["negative_marks"] = c_idx
            break

    if header_idx is None:
        return {}

    answers: dict[int, dict] = {}
    for row in rows[header_idx + 1 :]:
        q_num = _parse_int(row[col_map["q_num"]]) if col_map["q_num"] < len(row) else None
        if q_num is None:
            continue
        ans = _cell_str(row[col_map["answer"]]).upper() if col_map["answer"] < len(row) else ""
        if ans in {"1", "OPTION 1", "OPTION1", "OPTION A"}:
            ans = "A"
        elif ans in {"2", "OPTION 2", "OPTION2", "OPTION B"}:
            ans = "B"
        elif ans in {"3", "OPTION 3", "OPTION3", "OPTION C"}:
            ans = "C"
        elif ans in {"4", "OPTION 4", "OPTION4", "OPTION D"}:
            ans = "D"
        if ans not in {"A", "B", "C", "D"}:
            continue
        marks_idx = col_map.get("marks")
        neg_idx = col_map.get("negative_marks")
        answers[q_num] = {
            "question_number": q_num,
            "correct_option": ans,
            "marks": _parse_decimal(row[marks_idx]) if marks_idx is not None and marks_idx < len(row) else None,
            "negative_marks": _parse_decimal(row[neg_idx]) if neg_idx is not None and neg_idx < len(row) else None,
        }
    return answers


def parse_excel_paper_workbook(content: bytes) -> dict:
    """
    Parses an uploaded .xlsx/.xls workbook and returns:
      {
        "questions": { q_num: {question_number, question_text, option_a..d, correct_option, marks, negative_marks} },
        "answer_keys": { q_num: {question_number, correct_option, marks, negative_marks} },
      }
    Supports multi-sheet (Sheet1 questions + Sheet2 answers, or Aptitude Test + Answer Key) and single-sheet workbooks.
    """
    questions: dict[int, dict] = {}
    answer_keys: dict[int, dict] = {}

    try:
        wb = openpyxl.load_workbook(BytesIO(content), data_only=True)
        sheets_rows = {
            name: list(wb[name].iter_rows(values_only=True))
            for name in wb.sheetnames
        }
    except Exception:
        # Fallback for legacy .xls via pandas
        try:
            import pandas as pd
            xl = pd.ExcelFile(BytesIO(content))
            sheets_rows = {}
            for name in xl.sheet_names:
                df = xl.parse(name, header=None)
                sheets_rows[name] = [tuple(None if pd.isna(v) else v for v in r) for r in df.values]
        except Exception:
            return {"questions": {}, "answer_keys": {}}

    for _, rows in sheets_rows.items():
        if not rows:
            continue
        tab_q = _extract_tabular_questions(rows)
        if tab_q:
            questions.update(tab_q)
            for qnum, qdata in tab_q.items():
                if qdata.get("correct_option"):
                    answer_keys[qnum] = {
                        "question_number": qnum,
                        "correct_option": qdata["correct_option"],
                        "marks": qdata.get("marks"),
                        "negative_marks": qdata.get("negative_marks"),
                    }
            continue

        ans_k = _extract_answer_key_rows(rows)
        if ans_k and not _extract_stacked_questions(rows):
            answer_keys.update(ans_k)
            continue

        stacked_q = _extract_stacked_questions(rows)
        if stacked_q:
            questions.update(stacked_q)

    # Merge answers into questions
    for qnum, qdata in questions.items():
        if qnum in answer_keys:
            qdata["correct_option"] = answer_keys[qnum]["correct_option"]
            if answer_keys[qnum].get("marks") is not None:
                qdata["marks"] = answer_keys[qnum]["marks"]
            if answer_keys[qnum].get("negative_marks") is not None:
                qdata["negative_marks"] = answer_keys[qnum]["negative_marks"]

    return {"questions": questions, "answer_keys": answer_keys}
