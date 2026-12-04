"""스크립트가 계산하는 검사(T1, T2, T8, B1, B2, I1, I2, R4, A2)의 하위 기준(SCRIPT_CRITERIA) 판정과 검사 표 내용 칸 줄."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.append(str(ROOT / "scripts"))  # scripts/src 패키지를 불러오기 위함

LINES_NOTE = "(안내문과 빈 줄을 뺀 줄 수)"
BREAK = " \\\\"  # scripts/src/jira/wiki.py의 CELL_BREAK
EXPECTED = [{"id": "1", "text": "재현 테스트 추가"}, {"id": "2", "text": "오류율 1% 미만"}]
DONE = {"id": "1", "done": True, "result": "병합"}
MISSED = {"id": "2", "done": False, "result": "수치만 있음", "why": ""}
MISSED_REASONED = {**MISSED, "why": "기기 사양이 정해지지 않음"}
STOP = {"created": "2026-09-08T18:00:00.000+0900", "field": "status", "to": "Backlog"}
BACK = {"created": "2026-09-10T09:30:00.000+0900", "field": "status", "to": "In Progress"}
NOW = "2026-09-29T09:00:00+09:00"


@pytest.fixture(scope="module")
def check():
    """scripts/src/constant/check.py."""
    return importlib.import_module("src.constant.check")


@pytest.fixture(scope="module")
def tpl():
    """scripts/src/jira/precheck/template.py."""
    return importlib.import_module("src.jira.precheck.template")


@pytest.fixture(scope="module")
def hist():
    """scripts/src/jira/precheck/history.py."""
    return importlib.import_module("src.jira.precheck.history")


@pytest.fixture(scope="module")
def jv():
    """scripts/src/jira/verdict.py."""
    return importlib.import_module("src.jira.verdict")


@pytest.fixture(scope="module")
def jcm():
    """scripts/src/jira/comment.py."""
    return importlib.import_module("src.jira.comment")


def rows(c: dict) -> list[tuple[str, str, str]]:
    """검사 결과의 criteria를 (key, met, note) 목록으로 바꾼다."""
    return [(a["key"], a["met"], a["note"]) for a in c["criteria"]]


def assert_consistent(cid: str, c: dict, check) -> None:
    """criteria의 key가 SCRIPT_CRITERIA 정의와 같고, fail met가 있는 것과 result가 fail인 것이 같은지 확인한다."""
    assert [a["key"] for a in c["criteria"]] == [k for k, _ in check.SCRIPT_CRITERIA[cid]]
    assert all(a["met"] in ("pass", "fail") for a in c["criteria"])
    assert (c["result"] == "fail") == any(a["met"] == "fail" for a in c["criteria"]), cid


def task_desc(expected: str, background: str) -> str:
    """Task description. 두 구역의 본문을 그대로 넣는다."""
    return f"h2. 진행 배경\n{background}\n\nh2. 예상 산출물\n{expected}\n"


def bug_desc(info: dict[str, str], problem: str, tobe: str) -> str:
    """Bug description. info의 빈 값은 "발생 일자: "로 남긴다."""
    lines = ["h2. 기본 정보", *(f"* {k}: {v}" for k, v in info.items()), ""]
    return "\n".join([*lines, "h2. 문제(As-Is)", f"* {problem}", "", "h2. 개선(To-Be)", f"* {tobe}"])


BUG_INFO = {"발생 기기/서비스": "앱", "발생 일자": "2026-09-15", "발생 장비": "Galaxy S24", "발생 계정": "qa01"}


def test_script_criteria_definition_is_unique_to_script_checks(check):
    assert set(check.SCRIPT_CRITERIA) == {"T1", "T2", "T3", "T8", "B1", "B2", "I1", "I2", "R4", "A2"}
    assert not set(check.SCRIPT_CRITERIA) & set(check.CHECK_CRITERIA)
    assert [n for _, n in check.SCRIPT_CRITERIA["B1"]] == ["기본 정보 항목", "문제(As-Is) 내용", "첨부 파일"]


def test_t1_t2_pass(tpl, check):
    t = tpl.check_task_template(task_desc("* a\n* b", "* 이유\n* 대상\n* 링크\n* 기타"))
    assert rows(t["T1"]) == [("items", "pass", "2개")]
    assert rows(t["T2"]) == [("lines", "pass", f"4줄{LINES_NOTE}")]
    assert_consistent("T1", t["T1"], check)
    assert_consistent("T2", t["T2"], check)
    assert t["T1"]["detail"] == "예상 산출물 2개"  # detail은 그대로


def test_t1_t2_fail(tpl, check):
    t = tpl.check_task_template(task_desc("(안내문)", "* 이유"))
    assert rows(t["T1"]) == [("items", "fail", "항목 없음")]
    assert rows(t["T2"]) == [("lines", "fail", f"1줄{LINES_NOTE}. 2줄 이상 필요")]
    assert_consistent("T1", t["T1"], check)
    assert_consistent("T2", t["T2"], check)
    assert t["T1"]["detail"] == "예상 산출물 항목 없음"


def test_b1_b2_pass(tpl, check):
    t = tpl.check_bug_template(bug_desc(BUG_INFO, "a\n* b\n* c\n* d\n* e\n* f", "x\n* y"), 1)
    assert rows(t["B1"]) == [
        ("info", "pass", "4개(발생 기기/서비스, 발생 일자, 발생 장비, 발생 계정) 모두 채워짐"),
        ("problem", "pass", f"6줄{LINES_NOTE}"),
        ("attachment", "pass", "1개"),
    ]
    assert rows(t["B2"]) == [("tobe", "pass", f"2줄{LINES_NOTE}")]
    assert_consistent("B1", t["B1"], check)
    assert_consistent("B2", t["B2"], check)


def test_b1_b2_fail(tpl, check):
    t = tpl.check_bug_template(bug_desc(BUG_INFO | {"발생 일자": ""}, "(오류 동작에 대한 설명)", "(정상 동작)"), 0)
    assert rows(t["B1"]) == [
        ("info", "fail", "비어 있는 항목 1개(발생 일자)"),
        ("problem", "fail", f"0줄{LINES_NOTE}"),
        ("attachment", "fail", "0개"),
    ]
    assert rows(t["B2"]) == [("tobe", "fail", f"0줄{LINES_NOTE}")]
    assert_consistent("B1", t["B1"], check)
    assert_consistent("B2", t["B2"], check)


@pytest.mark.parametrize(
    ("desc_override", "attachments", "failed_key"),
    [
        ({"발생 장비": ""}, 1, "info"),
        ({}, 0, "attachment"),
    ],
    ids=["info만 fail", "attachment만 fail"],
)
def test_b1_single_failed_criterion_makes_result_fail(tpl, check, desc_override, attachments, failed_key):
    b1 = tpl.check_bug_template(bug_desc(BUG_INFO | desc_override, "문제", "개선"), attachments)["B1"]
    assert [a["key"] for a in b1["criteria"] if a["met"] == "fail"] == [failed_key]
    assert_consistent("B1", b1, check)


def test_i1_i2_pass(tpl, check):
    t = tpl.check_issue_template("h2. 이슈 유형\n\n* [x] 제안\n\nh2. 이슈 내용\n\n* a\n* b\n* c\n")
    assert rows(t["I1"]) == [("kind", "pass", "유형 선택됨")]
    assert rows(t["I2"]) == [("body", "pass", f"3줄{LINES_NOTE}")]
    assert_consistent("I1", t["I1"], check)
    assert_consistent("I2", t["I2"], check)


def test_i1_i2_fail(tpl, check):
    t = tpl.check_issue_template("h2. 이슈 유형\n\n* [ ] 제안\n\nh2. 이슈 내용\n\n* a\n")
    assert rows(t["I1"]) == [("kind", "fail", "체크된 유형 없음")]
    assert rows(t["I2"]) == [("body", "fail", f"1줄{LINES_NOTE}. 2줄 이상이나 1줄 40자 이상 필요")]
    assert_consistent("I1", t["I1"], check)
    assert_consistent("I2", t["I2"], check)


def test_i1_unknown_has_no_criteria(tpl):
    i1 = tpl.check_issue_template("h2. 이슈 유형\n\n* 제안\n* 이슈\n\nh2. 이슈 내용\n\n* a\n* b\n")["I1"]
    assert i1["result"] == "unknown"
    assert "criteria" not in i1


def test_r4_pass_fail_na(hist, check):
    assert "criteria" not in hist.check_r4([])  # stop 이력 없음은 n/a이고 detail을 쓴다
    assert hist.check_r4([])["result"] == "n/a"
    reasoned = {"at": "2026-09-08T18:00:00.000+0900", "hasReason": True, "late": False}
    r4 = hist.check_r4([reasoned])
    assert rows(r4) == [("reason", "pass", "stop 1회 모두 사유 comment 있음")]
    assert_consistent("R4", r4, check)
    missing = hist.check_r4([{**reasoned, "hasReason": False}])
    assert rows(missing) == [
        (
            "reason",
            "fail",
            "stop 전환(In Progress → Backlog)에 대한 사유를 담당자가 comment에 남기지 않음(stop 시점: 2026-09-08)",
        )
    ]
    assert_consistent("R4", missing, check)


def test_r4_late_reason_keeps_late_text_in_note(hist, check):
    late = {
        "at": "2026-09-08T18:00:00.000+0900",
        "hasReason": True,
        "late": True,
        "lateReasonAt": "2026-09-25T11:00:00.000+0900",
        "reasonUrl": "",
    }
    r4 = hist.check_r4([late])
    [(key, met, note)] = rows(r4)
    assert (key, met) == ("reason", "pass")
    assert note == r4["detail"]
    assert note.startswith("stop 1회 모두 사유 comment 있음. 늦게 기록: stop 2026-09-08")
    assert r4["late"] is True
    assert_consistent("R4", r4, check)


def test_a2_pass_fail_na(hist, check):
    assert "criteria" not in hist.check_a2([], "개선")
    request = {"field": "status", "to": "Ready-to-Done", "created": "2026-09-19T17:40:00.000+0900"}
    ok = hist.check_a2([request], "개선")
    assert ok["result"] == "pass"
    assert rows(ok) == [("unchanged", "pass", f"마지막 {hist.REQUEST_KO} 이후 완료 기준 변경 없음")]
    assert_consistent("A2", ok, check)
    change = {
        "field": "description",
        "from": "h2. 개선\n* a",
        "to": "h2. 개선\n* b",
        "created": "2026-09-20T10:12:00.000+0900",
    }
    bad = hist.check_a2([request, change], "개선", "개선(To-Be)")
    [(key, met, note)] = rows(bad)
    assert (key, met) == ("unchanged", "fail")
    assert note.startswith("2026-09-20 10:12에 '개선(To-Be)' 구역이 바뀜 (마지막 request 전환(")
    assert_consistent("A2", bad, check)


def test_t8_criteria_pass_with_targets(jv, check):
    t8 = jv.check_t8(EXPECTED, [DONE, MISSED_REASONED], [{"result": "대시보드", "why": "회의 결정"}])
    assert rows(t8) == [("miss", "pass", "미달성 항목 2번 사유 있음"), ("extra", "pass", "초과 달성 1건 사유 있음")]
    assert_consistent("T8", t8, check)


def test_t8_criteria_pass_without_targets(jv, check):
    t8 = jv.check_t8(EXPECTED, [DONE, {**DONE, "id": "2"}], [])
    assert rows(t8) == [("miss", "pass", "미달성 항목 없음"), ("extra", "pass", "초과 달성 없음")]
    assert_consistent("T8", t8, check)


def test_t8_criteria_fail_marks_only_the_failing_line(jv, check):
    only_miss = jv.check_t8(EXPECTED, [DONE, MISSED], [])
    assert rows(only_miss) == [("miss", "fail", "사유 없는 미달성 항목 2번"), ("extra", "pass", "초과 달성 없음")]
    assert_consistent("T8", only_miss, check)
    only_extra = jv.check_t8(EXPECTED, [DONE, MISSED_REASONED], [{"result": "대시보드", "why": ""}])
    assert rows(only_extra) == [
        ("miss", "pass", "미달성 항목 2번 사유 있음"),
        ("extra", "fail", "사유 없는 초과 달성 1건('대시보드')"),
    ]
    assert_consistent("T8", only_extra, check)
    both = jv.check_t8(EXPECTED, [DONE, MISSED], [{"result": "대시보드", "why": ""}])
    assert [a["met"] for a in both["criteria"]] == ["fail", "fail"]
    assert both["detail"] == "사유 없는 미달성 항목 2번, 사유 없는 초과 달성 1건('대시보드')"  # detail은 그대로
    assert_consistent("T8", both, check)


def test_t8_na_has_no_criteria(jv):
    t8 = jv.check_t8([], [], [])
    assert t8["result"] == "n/a" and "criteria" not in t8


def test_criteria_lines_use_script_criteria_names(jcm):
    lines = jcm.criteria_lines(
        "B1",
        [
            {"key": "attachment", "met": "pass", "note": "1개"},
            {"key": "info", "met": "fail", "note": "비어 있는 항목 1개(발생 일자)"},
            {"key": "problem", "met": "pass", "note": "6줄"},
        ],
    )
    assert lines == [
        "❌ 기본 정보 항목: 비어 있는 항목 1개(발생 일자)",  # 입력 순서와 관계없이 정의 순서
        "✅ 문제(As-Is) 내용: 6줄",
        "✅ 첨부 파일: 1개",
    ]
    assert jcm.criteria_lines("R5", [{"key": "x", "met": "pass", "note": "n"}]) == []


def test_criteria_lines_still_use_check_criteria_first(jcm):
    assert jcm.criteria_lines("T4", [{"key": "why", "met": "pass", "note": "n"}]) == ["✅ 이 일을 하는 이유: n"]


def test_check_table_b1_cell_has_three_lines(tpl, jcm):
    b1 = {"id": "B1", **tpl.check_bug_template(bug_desc(BUG_INFO, "a\n* b", "x"), 1)["B1"]}
    table = jcm.check_table([b1])
    [row] = [r for r in table.splitlines() if "(B1)" in r]
    cell = row.split(" | ", 2)[2].removesuffix(" |")
    assert cell.count(BREAK) == 2
    assert cell.split(BREAK) == [
        "✅ 기본 정보 항목: 4개(발생 기기/서비스, 발생 일자, 발생 장비, 발생 계정) 모두 채워짐",
        f"✅ 문제(As-Is) 내용: 2줄{LINES_NOTE}",
        "✅ 첨부 파일: 1개",
    ]


def test_check_table_script_check_without_criteria_uses_detail(jcm):
    table = jcm.check_table([{"id": "R4", "result": "n/a", "detail": "stop 이력 없음"}])
    assert "| stop 사유를 comment로 남겼는가 (R4) | ➖ 해당 없음 | stop 이력 없음 |" in table


def test_doc_review_md_uses_script_criteria_lines(jv, jcm):
    t8 = jv.check_t8(EXPECTED, [DONE, MISSED], [])
    md = "\n".join(jcm.doc_review_md("INNO-17", [t8]))
    assert "❌ 미달성 항목의 사유: 사유 없는 미달성 항목 2번<br>✅ 초과 달성 항목의 사유: 초과 달성 없음" in md


def test_ci_agent_criteria_handling_ignores_script_checks(jv):
    """apply_criteria_results와 validate_verdict는 CHECK_CRITERIA의 검사만 다룬다."""
    checks = [{"id": "B1", "result": "pass", "detail": "x", "criteria": [{"key": "info", "met": "fail", "note": "n"}]}]
    jv.apply_criteria_results(checks)
    assert checks[0]["result"] == "pass"  # B1은 CI agent 출력의 criteria로 result를 다시 계산하지 않음
    v = {"issueKey": "INNO-1", "mode": "review", "verdict": "pass", "items": [], "extra": [], "requests": []}
    assert jv.validate_verdict(v | {"checks": checks}, "review", "INNO-1") is None
