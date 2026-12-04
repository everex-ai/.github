"""검사 표의 하위 기준(criteria) 조립: 결과 계산, 내용 칸 줄, 형식 검증, 통과에서 보류로 바꾸는 규칙, prompts 하위 기준표와의 일치."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.append(str(ROOT / "scripts"))  # scripts/src 패키지를 불러오기 위함

CRITERIA_TABLE_HEADER = "| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |"


@pytest.fixture(scope="module")
def check():
    """scripts/src/constant/check.py (모듈 이름 src.constant.check)."""
    return importlib.import_module("src.constant.check")


@pytest.fixture(scope="module")
def jv():
    """scripts/src/jira/verdict.py (모듈 이름 src.jira.verdict)."""
    return importlib.import_module("src.jira.verdict")


@pytest.fixture(scope="module")
def jcm():
    """scripts/src/jira/comment.py (모듈 이름 src.jira.comment)."""
    return importlib.import_module("src.jira.comment")


@pytest.fixture(scope="module")
def render():
    """scripts/src/dev/samples/render.py (모듈 이름 src.dev.samples.render)."""
    return importlib.import_module("src.dev.samples.render")


@pytest.fixture(scope="module")
def ja():
    """scripts/apply.py (모듈 이름 jira_apply). tests/jira/test_render.py와 같은 이름으로 한 번만 불러온다."""
    name = "jira_apply"
    if name not in sys.modules:
        saved = list(sys.path)  # apply.py가 scripts/를 sys.path 맨 앞에 넣으므로 불러온 뒤 되돌린다
        spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "apply.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.path[:] = saved
    return sys.modules[name]


@pytest.fixture(autouse=True)
def slack(monkeypatch):
    """Slack에 보내려던 본문을 모으고, 팀장 이름 환경 변수와 webhook을 고정한다."""
    jsl = importlib.import_module("src.jira.slack")
    sent: list[str] = []
    monkeypatch.setenv("JIRA_LEAD_NAME", "Kai")
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(jsl, "slack_post", lambda text: sent.append(text) or "전송 완료")
    return sent


def crit(cid: str, **mets: str) -> list[dict]:
    """CHECK_CRITERIA[cid]의 모든 하위 기준을 넣은 criteria. mets에 없는 키는 pass다."""
    check = importlib.import_module("src.constant.check")
    return [{"key": k, "met": mets.get(k, "pass"), "note": f"{n} 근거"} for k, n in check.CHECK_CRITERIA[cid]]


def verdict_with(checks: list[dict], verdict: str = "pass") -> dict:
    """Bug나 Issue 검수 모드의 verdict.json 내용."""
    return {
        "issueKey": "INNO-50",
        "mode": "review",
        "verdict": verdict,
        "checks": checks,
        "items": [],
        "extra": [],
        "requests": [],
    }


def test_criteria_result_fail_wins():
    assert (
        importlib.import_module("src.jira.verdict").criteria_result([{"met": "pass"}, {"met": "fail"}, {"met": "n/a"}])
        == "fail"
    )


def test_criteria_result_all_na_is_na(jv):
    assert jv.criteria_result([{"met": "n/a"}, {"met": "n/a"}]) == "n/a"


def test_criteria_result_pass_with_na_is_pass(jv):
    assert jv.criteria_result([{"met": "pass"}, {"met": "n/a"}]) == "pass"


def test_check_ref_puts_id_before_name(jv):
    assert jv.check_ref("A2") == "A2(request 전환 뒤 완료 기준을 바꾸지 않았는가)"
    assert jv.check_label("A2") == "request 전환 뒤 완료 기준을 바꾸지 않았는가 (A2)"


def test_criteria_lines_follow_definition_order_and_format(jcm):
    reversed_input = [
        {"key": "context", "met": "fail", "note": "진행 배경에 링크가 없음"},
        {"key": "target", "met": "n/a", "note": "해당 없음"},
        {"key": "why", "met": "pass", "note": "고객 불만 2건"},
    ]
    assert jcm.criteria_lines("T4", reversed_input) == [
        "✅ 이 일을 하는 이유: 고객 불만 2건",
        "➖ 작업 대상: 해당 없음",
        "❌ 관련 문서나 선행 ticket 링크: 진행 배경에 링크가 없음",
    ]


def test_check_table_cell_is_criteria_lines_and_result_is_computed(jv, jcm):
    checks = [{"id": "T4", "result": "pass", "criteria": crit("T4", context="fail")}]  # CI agent는 pass라 했다
    jv.apply_criteria_results(checks)
    row = jcm.check_table(checks).splitlines()[1]
    assert row.startswith("| 진행 배경을 구체적으로 작성했는가 (T4) | ❌ 보완 필요 | ✅ 이 일을 하는 이유: ")
    assert row.count(" \\\\ ") == 2
    assert "❌ 관련 문서나 선행 ticket 링크: 관련 문서나 선행 ticket 링크 근거" in row


def test_check_table_uses_detail_without_criteria(jcm):
    checks = [{"id": "T7", "result": "n/a", "detail": "sub-task 없음", "criteria": []}]
    assert (
        jcm.check_table(checks).splitlines()[1]
        == "| sub-task마다 목적과 결과를 기록했는가 (T7) | ➖ 해당 없음 | sub-task 없음 |"
    )


def test_doc_review_md_uses_criteria_lines(jcm):
    checks = [{"id": "I5", "result": "fail", "criteria": crit("I5", reason="fail")}]
    row = jcm.doc_review_md("INNO-1", checks)[4]
    assert "✅ 검토한 대안이나 의견: " in row and "<br>❌ 결정 이유: " in row


def verdict_for_validation(checks: list[dict]) -> dict:
    return verdict_with(checks) | {"feedback": []}


def test_validate_verdict_accepts_complete_criteria_in_any_order(jv):
    criteria = list(reversed(crit("T4")))
    assert (
        jv.validate_verdict(
            verdict_for_validation([{"id": "T4", "result": "pass", "criteria": criteria}]), "review", "INNO-50"
        )
        is None
    )


def test_validate_verdict_reports_unknown_missing_and_duplicate_keys(jv):
    def run(criteria: list[dict]) -> str | None:
        return jv.validate_verdict(
            verdict_for_validation([{"id": "T4", "result": "pass", "criteria": criteria}]), "review", "INNO-50"
        )

    unknown = crit("T4") + [{"key": "extra", "met": "pass", "note": "x"}]
    assert "정의에 없는 key: extra" in run(unknown)
    assert "빠진 key(하위 기준 키): context" in run([c for c in crit("T4") if c["key"] != "context"])
    assert "중복 key(하위 기준 키): why" in run(crit("T4") + [crit("T4")[0]])
    bad_met = crit("T4")
    bad_met[0]["met"] = "maybe"
    assert "met(하위 기준 판정) 값 오류" in run(bad_met)


@pytest.mark.parametrize(
    ("result", "ok"), [("n/a", True), ("pass", False), ("fail", False)], ids=["n/a 허용", "pass 오류", "fail 오류"]
)
@pytest.mark.parametrize("empty", [True, False], ids=["빈 배열", "criteria 없음"])
def test_validate_verdict_empty_criteria_requires_na(jv, result, ok, empty):
    check = {"id": "T7", "result": result} | ({"criteria": []} if empty else {})
    err = jv.validate_verdict(verdict_for_validation([check]), "review", "INNO-50")
    assert (err is None) is ok
    if not ok:
        assert "T7" in err and "criteria" in err


def test_validate_verdict_ignores_script_checks_and_r5(jv):
    checks = [{"id": "R5", "result": "fail", "detail": "x"}, {"id": "T1", "result": "pass", "detail": "y"}]
    assert jv.validate_verdict(verdict_for_validation(checks), "review", "INNO-50") is None


def test_validate_verdict_feedback_has_no_points_requirement(jv):
    v = verdict_for_validation([]) | {"feedback": [{"id": "T4", "request": "링크 추가 필요"}]}
    assert jv.validate_verdict(v, "review", "INNO-50") is None
    v["feedback"] = [{"id": "T4", "request": 3}]
    assert "feedback" in jv.validate_verdict(v, "review", "INNO-50")


BUG_PRE = {
    "B1": {"result": "pass", "detail": "기본 정보 채워짐"},
    "B2": {"result": "pass", "detail": "개선(To-Be) 있음"},
    "A2": {"result": "n/a", "detail": "request 전환 이력 없음"},
    "R4": {"result": "n/a", "detail": "stop 이력 없음"},
}
ISSUE_PRE = {
    "I1": {"result": "pass", "detail": "유형 선택됨"},
    "I2": {"result": "pass", "detail": "이슈 내용 2줄"},
    "R4": {"result": "n/a", "detail": "stop 이력 없음"},
}


def run_review(render, ja, work: Path, itype: str, pre: dict, checks: list[dict], verdict: str = "pass"):
    """INNO-50(Bug 또는 Issue)을 CI agent 판정 verdict로 검수 모드 실행하고 FakeJira를 돌려준다."""
    ctx, out = work / "ctx", work / "out"
    render.write_issue(ctx, "INNO-50", itype, [], pre)
    render.write_out(out, "INNO-50", verdict_with(checks, verdict) | {"feedback": []}, "* 요약")
    j = render.FakeJira({"INNO-50": ""})
    ja.apply_issue(j, ctx / "INNO-50", out, "review", False, "acc-lead", ja.Summary(str(work / "summary.md")))
    return j


def test_apply_issue_overwrites_result_with_criteria(render, ja, tmp_path):
    checks = [{"id": "B4", "result": "pass", "criteria": crit("B4", confirm="fail")}]
    j = run_review(render, ja, tmp_path, "Bug", BUG_PRE, checks)
    row = next(r for r in j.comments[0][1].splitlines() if "(B4)" in r)
    assert row.startswith(
        "| To-Be 동작을 확인한 comment가 있는가 (B4) | ❌ 보완 필요 | ❌ 해결 뒤 사람이 남긴 확인 comment: "
    )


def test_apply_issue_b3_fail_turns_pass_into_hold(render, ja, tmp_path, slack):
    checks = [{"id": "B3", "result": "pass", "criteria": crit("B3", fix="fail")}]
    j = run_review(render, ja, tmp_path, "Bug", BUG_PRE, checks)
    body = j.comments[0][1]
    assert "검수 결과: *보류*" in body
    assert "* 검사 결과에 보완 필요 항목이 있어 통과에서 보류로 바꿈: B3(원인과 해결에 근거 링크가 있는가)\n" in body
    assert "| 원인과 해결에 근거 링크가 있는가 (B3) | ❌ 보완 필요 |" in body
    assert "\n• 보완 필요: 원인과 해결에 근거 링크가 있는가\n" in slack[0]


def test_apply_issue_r2_link_fail_turns_pass_into_hold(render, ja, tmp_path):
    checks = [{"id": "R2", "result": "pass", "criteria": crit("R2", link="fail")}]
    j = run_review(render, ja, tmp_path, "Issue", ISSUE_PRE, checks)
    body = j.comments[0][1]
    assert "검수 결과: *보류*" in body
    assert "통과에서 보류로 바꿈: R2(1년 뒤에도 이해할 수 있게 기록했는가)의 결과마다 확인 링크\n" in body


def test_apply_issue_r2_other_criteria_fail_keeps_pass(render, ja, tmp_path):
    checks = [{"id": "R2", "result": "pass", "criteria": crit("R2", why="fail")}]
    j = run_review(render, ja, tmp_path, "Issue", ISSUE_PRE, checks)
    body = j.comments[0][1]
    assert "검수 결과: *통과*" in body
    assert "| 1년 뒤에도 이해할 수 있게 기록했는가 (R2) | ❌ 보완 필요 |" in body


def test_apply_issue_criteria_error_goes_to_failure(render, ja, tmp_path):
    checks = [{"id": "B3", "result": "pass", "criteria": crit("B3")[:1]}]
    ctx, out = tmp_path / "ctx", tmp_path / "out"
    render.write_issue(ctx, "INNO-50", "Bug", [], BUG_PRE)
    render.write_out(out, "INNO-50", verdict_with(checks) | {"feedback": []}, "* 요약")
    j = render.FakeJira({"INNO-50": ""})
    failure = ja.apply_issue(j, ctx / "INNO-50", out, "review", False, "acc-lead", ja.Summary(str(tmp_path / "s.md")))
    assert failure is not None and "빠진 key(하위 기준 키): fix" in failure["reason"]
    assert j.comments == []


def prompt_criteria_rows() -> dict[str, list[tuple[str, str]]]:
    """prompts/review.md와 prompts/types/*/review.md의 하위 기준표에서 ID별 (키, 이름) 목록을 모은다."""
    files = [ROOT / "prompts" / "review.md", *sorted((ROOT / "prompts" / "types").glob("*/review.md"))]
    found: dict[str, list[tuple[str, str]]] = {}
    for f in files:
        in_table = False
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip() == CRITERIA_TABLE_HEADER:
                in_table = True
                continue
            if in_table and line.startswith("|---"):
                continue
            if in_table and line.startswith("|"):
                cid, key, name = (c.strip() for c in line.strip().strip("|").split("|")[:3])
                found.setdefault(cid, []).append((key, name))
            else:
                in_table = False
    return found


def test_prompt_criteria_tables_match_check_criteria(check):
    """prompts의 하위 기준표(ID, 키, 이름 칸)가 CHECK_CRITERIA와 순서까지 같다. prompts 수정 뒤에 통과한다."""
    want = {cid: list(rows) for cid, rows in check.CHECK_CRITERIA.items() if cid != "R5"}
    assert prompt_criteria_rows() == want


TASK_ITEMS = [
    {"id": "1", "done": True, "result": "재현 테스트 3건 추가"},
    {"id": "2", "done": False, "result": "수치만 있음", "why": "라벨 재수집이 다음 분기로 밀림"},
]
TASK_EXPECTED = [{"id": "1", "text": "재현 테스트 추가"}, {"id": "2", "text": "오류율 1% 미만"}]


def run_task(render, ja, work: Path, checks: list[dict], verdict: str, items: list[dict]):
    """INNO-17(Task)을 관찰 모드로 실행하고 FakeJira를 돌려준다."""
    ctx, out = work / "ctx", work / "out"
    render.write_issue(ctx, "INNO-17", "Task", TASK_EXPECTED, {})
    v = verdict_with(checks, verdict) | {"issueKey": "INNO-17", "items": items, "feedback": []}
    render.write_out(out, "INNO-17", v, "* 요약")
    j = render.FakeJira({"INNO-17": ""})
    ja.apply_issue(j, ctx / "INNO-17", out, "review", False, "acc-lead", ja.Summary(str(work / "summary.md")))
    return j


def test_task_r2_decision_fail_with_owner_reasons_escalates(render, ja, tmp_path):
    """R2는 link 하위 기준만 보류로 이어지므로 decision만 fail이면 담당자 사유가 있는 미달성은 검토 요청이다."""
    checks = [{"id": "R2", "result": "pass", "criteria": crit("R2", decision="fail")}]
    j = run_task(render, ja, tmp_path, checks, "fix", TASK_ITEMS)
    assert "검수 결과: *검토 요청*" in j.comments[0][1]


def test_task_r2_link_fail_with_owner_reasons_stays_hold(render, ja, tmp_path):
    checks = [{"id": "R2", "result": "pass", "criteria": crit("R2", link="fail")}]
    j = run_task(render, ja, tmp_path, checks, "fix", TASK_ITEMS)
    assert "검수 결과: *보류*" in j.comments[0][1]


def test_owner_fails_counts_r2_only_for_link_or_without_criteria(jv):
    link = {"id": "R2", "result": "fail", "criteria": crit("R2", link="fail")}
    decision = {"id": "R2", "result": "fail", "criteria": crit("R2", decision="fail")}
    no_criteria = {"id": "R2", "result": "fail", "detail": "링크 없음"}
    assert jv.owner_fails([link]) == [link]
    assert jv.owner_fails([decision]) == []
    assert jv.owner_fails([no_criteria]) == [no_criteria]
    assert jv.r2_link_failed(link) and not jv.r2_link_failed(decision) and not jv.r2_link_failed(no_criteria)


def test_slack_hold_points_name_r2_only_for_link_fail(check):
    jsl = importlib.import_module("src.jira.slack")
    link = {"id": "R2", "result": "fail", "criteria": crit("R2", link="fail")}
    decision = {"id": "R2", "result": "fail", "criteria": crit("R2", decision="fail")}
    name = check.CHECK_NAMES["R2"]
    assert jsl.review_slack_reasons("fix", "Bug", [], [], [], [link], [], []) == [f"보완 필요: {name}"]
    assert jsl.review_slack_reasons("fix", "Bug", [], [], [], [decision], [], []) == []


def test_apply_issue_observe_doc_review_uses_computed_t4_result(render, ja, tmp_path):
    """CI agent가 T4를 pass로 냈어도 context 하위 기준이 fail이면 문서화 리뷰는 보완 필요이고 docFails에 T4가 남는다."""
    checks = [{"id": "T4", "result": "pass", "criteria": crit("T4", context="fail")}]
    items = [{**TASK_ITEMS[0]}, {**TASK_ITEMS[1], "done": True}]
    j = run_task(render, ja, tmp_path, checks, "pass", items)
    assert len(j.comments) == 2
    assert "검수 결과: *통과*" in j.comments[0][1]  # 관찰 모드는 검수 결과를 바꾸지 않음
    doc = j.comments[1][1]
    assert "문서화 리뷰 결과(관찰 모드): *보완 필요*" in doc
    assert "| 진행 배경을 구체적으로 작성했는가 (T4) | ❌ 보완 필요 |" in doc
    assert j.props_set[-1][1]["docFails"] == ["T4"]
