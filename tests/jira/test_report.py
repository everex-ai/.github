"""scripts/src/jira/report/(정기 보고 메시지)의 계산과 Slack 본문.

검수 comment와 문서화 리뷰 comment는 scripts/src/jira/comment.py의 review_comment, doc_review_comment, agent_comment로 만들어
실제 형식과 같게 한다. Jira는 읽기 메서드(search, changelog, comments, prop_get)만 가진 가짜 객체로 대신하고
실제 API를 호출하지 않는다. PR 검색(gh search prs)은 가짜 함수로 바꿔 gh를 실행하지 않는다.
"""

from __future__ import annotations

import importlib
import re
import sys
import types
import unicodedata
from collections.abc import Iterable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEAD_ID = "acc-lead"
LEAD = {"accountId": LEAD_ID, "displayName": "팀장", "accountType": "atlassian"}
KIM = {"accountId": "acc-kim", "displayName": "김담당", "accountType": "atlassian"}
LEE = {"accountId": "acc-lee", "displayName": "이담당", "accountType": "atlassian"}
PARK = {"accountId": "acc-park", "displayName": "박담당", "accountType": "atlassian"}
KR23 = {"key": "INNO-23", "fields": {"summary": "문서화 품질 개선", "issuetype": {"name": "KR"}}}
KR33 = {"key": "INNO-33", "fields": {"summary": "검수 자동화", "issuetype": {"name": "KR"}}}
EPIC = {"key": "INNO-40", "fields": {"summary": "기타 묶음", "issuetype": {"name": "Epic"}}}
TOKENS = {"input": 100, "output": 50, "cacheWrite": 10, "cacheRead": 1000}
HOLD_NOTE = "상태를 in-progress로 되돌림"
SITE = "https://example.atlassian.net"


@pytest.fixture(autouse=True)
def lead_name_kai(monkeypatch):
    """메시지의 팀장 이름(환경 변수 JIRA_LEAD_NAME)을 "Kai"로 둔다. 이름 테스트는 이 값을 바꾼다."""
    monkeypatch.setenv("JIRA_LEAD_NAME", "Kai")


@pytest.fixture(scope="module")
def ja():
    """scripts/src/jira/comment.py (모듈 이름 src.jira.comment). 검수 comment 조립 함수와 표시 문구를 가진다."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.append(str(ROOT / "scripts"))  # scripts/src 패키지를 불러오기 위함(test_render.py 참고)
    return importlib.import_module("src.jira.comment")


@pytest.fixture(scope="module")
def rp_time(ja):
    """scripts/src/constant/time.py (모듈 이름 src.constant.time). 한국 시간 KST를 가진다."""
    return importlib.import_module("src.constant.time")


@pytest.fixture(scope="module")
def rp_model(ja):
    """scripts/src/jira/report/model.py (모듈 이름 src.jira.report.model)."""
    return importlib.import_module("src.jira.report.model")


@pytest.fixture(scope="module")
def rp_parse(ja):
    """scripts/src/jira/report/parse.py (모듈 이름 src.jira.report.parse)."""
    return importlib.import_module("src.jira.report.parse")


@pytest.fixture(scope="module")
def rp_period(ja):
    """scripts/src/jira/report/period.py (모듈 이름 src.jira.report.period)."""
    return importlib.import_module("src.jira.report.period")


@pytest.fixture(scope="module")
def rp_fetch(ja):
    """scripts/src/jira/report/fetch.py (모듈 이름 src.jira.report.fetch). search_prs, subprocess, SEARCH_LIMIT을 찾는 모듈."""
    return importlib.import_module("src.jira.report.fetch")


@pytest.fixture(scope="module")
def rp_metrics(ja):
    """scripts/src/jira/report/metrics.py (모듈 이름 src.jira.report.metrics)."""
    return importlib.import_module("src.jira.report.metrics")


@pytest.fixture(scope="module")
def rp_text(ja):
    """scripts/src/jira/report/text.py (모듈 이름 src.jira.report.text)."""
    return importlib.import_module("src.jira.report.text")


@pytest.fixture(scope="module")
def rp_message(ja):
    """scripts/src/jira/report/message.py (모듈 이름 src.jira.report.message). Report가 dt.datetime.now를 부르는 모듈."""
    return importlib.import_module("src.jira.report.message")


@pytest.fixture(scope="module")
def rp_run(ja):
    """scripts/src/jira/report/run.py (모듈 이름 src.jira.report.run)."""
    return importlib.import_module("src.jira.report.run")


@pytest.fixture(autouse=True)
def project(monkeypatch):
    monkeypatch.setenv("JIRA_PROJECT_KEY", "INNO")
    monkeypatch.setenv("GH_ORG", "everex-ai")


@pytest.fixture(autouse=True)
def clock(rp_time, rp_message, monkeypatch):
    """Report의 실행 시각 기본값(dt.datetime.now)을 2027-01-01 09:00(한국 시간)으로 고정한다.

    매월 1일 cron 실행처럼 2026년 대상 달이 모두 끝난 뒤 시각이라 ready-to-done ticket 수는 대상 기간 끝까지 센다.
    message.py의 dt만 바꾸고 datetime 모듈 자체는 바꾸지 않는다.
    """
    real = rp_message.dt
    fixed = real.datetime(2027, 1, 1, 9, tzinfo=rp_time.KST)

    class Clock(real.datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)

    monkeypatch.setattr(rp_message, "dt", types.SimpleNamespace(**{**vars(real), "datetime": Clock}))


@pytest.fixture(autouse=True)
def no_gh(rp_fetch, monkeypatch):
    """run_report가 기본으로 부르는 search_prs를 PR 0건을 돌려주는 가짜로 바꾼다(gh를 실행하지 않음).

    바꾸기 전 search_prs를 돌려준다. search_prs 자체를 확인하는 테스트가 이 fixture 값으로 받는다.
    """
    real = rp_fetch.search_prs
    monkeypatch.setattr(rp_fetch, "search_prs", lambda org, since, until: [])
    return real


def ts(when: str) -> str:
    """'YYYY-MM-DDTHH:MM'(한국 시간)을 Jira 시각 문자열로 바꾼다."""
    return f"{when}:00.000+0900"


def change(when: str, src: str, dst: str, who: dict = LEAD) -> dict:
    return {"created": ts(when), "author": who, "items": [{"field": "status", "fromString": src, "toString": dst}]}


def desc_edit(when: str, who: dict = KIM) -> dict:
    """변경 이력의 description 항목."""
    return {"created": ts(when), "author": who, "items": [{"field": "description", "fromString": "a", "toString": "b"}]}


def human(when: str, who: dict = KIM) -> dict:
    """사람 comment(agent 표식 없음)."""
    return {"created": ts(when), "author": who, "body": "진행 상황 공유"}


def subtask(key: str, parent: str, when: str, changelog: list[dict] = (), comments: list[dict] = ()) -> dict:
    """sub-task 검색 결과 항목. changelog, comments는 FakeJira가 그 sub-task의 변경 이력과 comment로 돌려준다."""
    item = {"key": key, "fields": {"parent": {"key": parent}, "created": ts(when)}}
    return item | {"changelog": list(changelog), "comments": list(comments)}


def checks(**results: str) -> list[dict]:
    return [{"id": cid, "result": r, "detail": f"{cid} 내용"} for cid, r in results.items()]


def review(ja, when: str, v: str, rows: list[dict], note: str = "상태를 바꾸지 않고 팀장 확인을 요청함") -> dict:
    """apply_issue가 게시하는 꼴의 검수 comment."""
    body = ja.agent_comment(ja.review_comment(v, rows, [], [], [], "결과 요약", [], [note]))
    return {"created": ts(when), "author": LEAD, "body": body}


def doc(ja, when: str, rows: list[dict]) -> dict:
    """apply_issue가 게시하는 꼴의 문서화 리뷰 comment(관찰 모드)."""
    return {"created": ts(when), "author": LEAD, "body": ja.agent_comment(ja.doc_review_comment(rows, [], LEAD_ID))}


def run(when: str, no: int | None = 1, cost: float | None = 1.0, mode: str = "review", **kw) -> dict:
    """jira-doc 기록 runs 항목."""
    entry = {"at": f"{when}:00+09:00", "mode": mode, "verdict": kw.get("verdict", "pass"), "requestNo": no}
    entry |= {"retry": kw.get("retry", False), "costUsd": cost, "tokens": dict(TOKENS), "models": ["claude-opus-5-5"]}
    return entry


def ticket(
    itype="Task",
    who=None,
    parent=None,
    desc="",
    changelog=(),
    comments=(),
    runs=(),
    created=None,
    status=None,
    title="",
) -> dict:
    """가짜 Jira의 ticket 하나. created는 'YYYY-MM-DDTHH:MM'(한국 시간), status는 지금 상태 이름, title은 제목."""
    fields = {"issuetype": {"name": itype}, "assignee": who, "parent": parent, "description": desc, "summary": title}
    fields |= {"created": ts(created) if created else None, "status": {"name": status} if status else None}
    return {"fields": fields, "changelog": list(changelog), "comments": list(comments), "runs": list(runs)}


class FakeJira:
    """scripts/src/jira/report/가 부르는 Jira 읽기 메서드만 흉내 낸다. 쓰기 메서드와 issue를 부르면 AttributeError가 난다."""

    def __init__(self, tickets: dict[str, dict], subtasks: list[dict] = (), site: str = SITE):
        self.tickets = tickets
        self.subtasks = list(subtasks)
        self.site = site
        self.jql: list[str] = []
        self.searches: list[tuple[str, list[str]]] = []

    def search(self, jql: str, fields: list[str], limit: int = 500) -> list[dict]:
        """검색 결과에 요청한 필드만 담는다. ticket마다 Jira.issue를 부르지 않는지 확인하려고 issue는 두지 않는다.

        sub-task 검색(subTaskIssueTypes())이면 subtasks를 돌려준다.
        """
        self.jql.append(jql)
        self.searches.append((jql, fields))
        if "subTaskIssueTypes()" in jql:
            return self.subtasks
        return [{"key": k, "fields": {f: t["fields"].get(f) for f in fields}} for k, t in self.tickets.items()]

    def _record(self, key: str) -> dict:
        """key의 ticket 또는 sub-task 기록."""
        return self.tickets.get(key) or next(s for s in self.subtasks if s["key"] == key)

    def changelog(self, key: str) -> list[dict]:
        return self._record(key)["changelog"]

    def comments(self, key: str) -> list[dict]:
        return self._record(key)["comments"]

    def prop_get(self, key: str) -> dict:
        return {"lastVerdict": "pass", "runs": self.tickets[key]["runs"]}

    def site_url(self) -> str:
        return self.site


class Summ:
    """scripts/src/common/github.py Summary의 extra와 row만 흉내 낸다."""

    def __init__(self):
        self.extra: list[str] = []
        self.rows: list[tuple] = []

    def row(self, key: str, itype: str, mode: str, result: str, note: str = "") -> None:
        self.rows.append((key, itype, mode, result, note))


MARK_RE = re.compile(r"^\s*(?:• |◦ |‣ |\d+\. )?")
LINK_RE = re.compile(r"<[^|>]*\|([^>]*)>")


def visible(line: str) -> str:
    """줄에서 목록 기호와 들여쓰기, 백틱 안 코드, Slack 링크 문법(`<url|`과 `>`)을 뺀 글자."""
    return re.sub(r"`[^`]*`", "", LINK_RE.sub(r"\1", MARK_RE.sub("", line, count=1)))


TICKET_LIST_RE = re.compile(
    r"^[A-Z]+-\d+ .+$"
)  # 넘어온 ticket 목록 줄 "키 담당자: 제목"(visible 기준, 담당자에 공백 가능)
CHECK_LINE_RE = re.compile(
    r"^.+: ❌ \d+회( → .+)?$"
)  # 검사 이름 줄 "검사 이름: ❌ n회"와 개선 여부 "… → 결과"(visible 기준)


def is_free_line(line: str) -> bool:
    """50자 상한에서 빼는 줄인지: 넘어온 ticket 목록 줄(‣)과 구두 피드백 검사 ID 줄(◦ 또는 ‣). 제목과 검사 이름을 줄이지 않는다."""
    mark = line.lstrip()[:1]
    text = visible(line)
    return (mark == "‣" and bool(TICKET_LIST_RE.match(text))) or (
        mark in ("◦", "‣") and bool(CHECK_LINE_RE.match(text))
    )


def assert_line_length(body: str, limit: int = 50, names: Iterable[str] = ()) -> None:
    """줄마다 글자 수(공백 포함)가 limit 이하. 목록 기호와 들여쓰기, Slack 링크 문법은 셈에서 뺀다.

    제목과 검사 이름을 줄이지 않는 두 종류의 줄(is_free_line)과 code block 표 행은 세지 않는다.
    names에 담당자 이름을 넘기면 줄 안의 그 이름(escape한 꼴)은 글자 수에서 뺀다(이름은 줄이지 않으므로).
    """
    long, in_code = [], False
    for line in body.splitlines():
        if line == "```":
            in_code = not in_code
            continue
        text = visible(line)
        for n in names:
            text = text.replace(n.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), "")
        if not in_code and len(text) > limit and not is_free_line(line):
            long.append(line)
    assert long == []


def block(body: str, head: str, n: int) -> list[str]:
    """head 줄 바로 아래 n줄."""
    lines = body.splitlines()
    i = lines.index(head)
    return lines[i + 1 : i + 1 + n]


def load(rp_fetch, tickets: dict[str, dict]) -> list:
    return rp_fetch.collect(FakeJira(tickets), "jql")


def month(rp_period, m: str):
    return rp_period.months_span(m, m)


@pytest.fixture()
def sample(ja) -> dict[str, dict]:
    """2026년 10–12월 기록. 2026-12 보고에 월간, 분기, 연간 묶음이 모두 나온다.

    INNO-101(김담당, KR INNO-23): 12월 반려 2회(팀장 1회, 담당자 1회), T2 ❌ 2회 -> 12월 후보(조건 A, B).
    INNO-102(이담당, KR INNO-23): 12월 첫 검수 통과. 문서화 리뷰 T4, T6 ❌. 반영 실패 실행과 정리 모드 실행이 있음.
    INNO-103(박담당, Bug): 12월 검토 요청. 3-R 재실행.
    INNO-104(박담당, KR INNO-33): 10월 보류 뒤 팀장이 done 전환(불일치).
    INNO-106(이담당, KR INNO-33): 11월 R3 ❌ 2회 -> 11월 후보(조건 B). 12월에 R3 재발 없고 첫 검수 통과율이 오름.
    INNO-107(박담당, Issue): 11월 검수 실행 8건(전월 검수 실행 10건 조건을 채움).
    INNO-108(박담당, Task): 10월 자동 보류 전환이 있던 보류 검수 comment.

    12월 ticket 현황(기존 ticket 10개, 1일 0시에 done이나 Backlog인 INNO-104, 106, 114는 뺌):
    업데이트 7개(상태 변경 101, 102, 103, description 수정 110, 사람 comment 111, sub-task 112, PR 113),
    그중 done 전환 101, 102. 업데이트 없음 3개(ready-to-done 109, 담당자 107, 108).
    새 ticket 2개(INNO-120 To Do, INNO-121 In Progress). sub-task와 PR은 SUBTASKS, PRS에 있다.
    """
    return {
        "INNO-101": ticket(
            created="2026-11-20T09:00",
            title="PoseNet-S 경량화로 엣지 기기 실시간 추론 달성",
            status="Done",
            who=KIM,
            parent=KR23,
            desc="예상 산출물 3개 중 3개 달성",
            changelog=[
                change("2026-12-01T09:00", "In Progress", "ready-to-done", KIM),
                change("2026-12-01T10:00", "ready-to-done", "In Progress"),
                change("2026-12-02T09:00", "In Progress", "ready-to-done", KIM),
                change("2026-12-02T11:00", "ready-to-done", "In Progress", KIM),
                change("2026-12-03T09:00", "In Progress", "ready-to-done", KIM),
                change("2026-12-03T12:00", "ready-to-done", "Done"),
            ],
            comments=[
                review(ja, "2026-12-01T09:20", "fix", checks(T2="fail", R4="pass")),
                doc(ja, "2026-12-01T09:21", checks(T4="fail", T5="pass")),
                review(ja, "2026-12-02T09:30", "fix", checks(T2="fail", R4="fail")),
                review(ja, "2026-12-03T09:40", "pass", checks(T2="pass", R4="pass")),
            ],
            runs=[
                run("2026-12-01T09:20", 1, 1.0, verdict="fix"),
                run("2026-12-02T09:30", 2, 1.2, verdict="fix"),
                run("2026-12-03T09:40", 3, 0.8),
            ],
        ),
        "INNO-102": ticket(
            created="2026-11-25T09:00",
            title="검색 결과 & 정렬 개선",
            status="Done",
            who=LEE,
            parent=KR23,
            desc="예상 산출물 2개 중 1개 달성",
            changelog=[
                change("2026-12-05T09:00", "In Progress", "ready-to-done", LEE),
                change("2026-12-05T15:00", "ready-to-done", "Done"),
            ],
            comments=[
                review(ja, "2026-12-05T09:10", "pass", checks(T1="pass", T2="pass", R4="n/a")),
                doc(ja, "2026-12-05T09:11", checks(T4="fail", T6="fail")),
            ],
            runs=[
                run("2026-12-05T09:05", 1, 0.3, verdict="failed"),
                run("2026-12-05T09:10", 1, 0.9),
                run("2026-12-06T10:00", None, 0.5, mode="digest", verdict="digest"),
            ],
        ),
        "INNO-103": ticket(
            created="2026-11-01T09:00",
            title="로그인 실패 버그",
            status="In Progress",
            itype="Bug",
            who=PARK,
            changelog=[
                change("2026-12-10T09:00", "In Progress", "ready-to-done", PARK),
                change("2026-12-10T11:00", "ready-to-done", "In Progress"),
            ],
            comments=[review(ja, "2026-12-10T09:45", "escalate", checks(B1="pass", B3="fail", R4="fail"))],
            runs=[run("2026-12-10T09:45", 1, 1.1, verdict="escalate", retry=True)],
        ),
        "INNO-104": ticket(
            created="2026-10-01T09:00",
            status="Done",
            who=PARK,
            parent=KR33,
            desc="예상 산출물 4개 중 2개 달성",
            changelog=[
                change("2026-10-14T09:00", "In Progress", "ready-to-done", PARK),
                change("2026-10-15T09:00", "ready-to-done", "Done"),
            ],
            comments=[review(ja, "2026-10-14T09:30", "fix", checks(T2="fail"))],
            runs=[run("2026-10-14T09:30", 1, 1.0, verdict="fix")],
        ),
        "INNO-106": ticket(
            created="2026-11-01T09:00",
            status="Done",
            who=LEE,
            parent=KR33,
            desc="예상 산출물 2개 중 2개 달성",
            changelog=[
                change("2026-11-10T09:00", "In Progress", "ready-to-done", LEE),
                change("2026-11-10T10:00", "ready-to-done", "In Progress"),
                change("2026-11-12T09:00", "In Progress", "ready-to-done", LEE),
                change("2026-11-12T10:00", "ready-to-done", "Done"),
            ],
            comments=[
                review(ja, "2026-11-10T09:20", "fix", checks(T2="pass", R3="fail")),
                review(ja, "2026-11-12T09:20", "pass", checks(T2="pass", R3="fail")),
            ],
            runs=[run("2026-11-10T09:20", 1, 1.0, verdict="fix"), run("2026-11-12T09:20", 2, 1.0)],
        ),
        "INNO-107": ticket(
            created="2026-11-01T09:00",
            status="In Progress",
            itype="Issue",
            who=PARK,
            runs=[run(f"2026-11-{d:02d}T10:00", d - 1, 0.15) for d in range(2, 10)],
        ),
        "INNO-108": ticket(
            created="2026-10-01T09:00",
            status="In Progress",
            who=PARK,
            changelog=[
                change("2026-10-20T09:00", "In Progress", "ready-to-done", PARK),
                change("2026-10-20T09:05", "ready-to-done", "In Progress"),  # 자동 보류 전환(comment 전)
            ],
            comments=[review(ja, "2026-10-20T09:06", "fix", checks(T1="fail"), HOLD_NOTE)],
            runs=[run("2026-10-20T09:06", 1, 0.7, verdict="fix")],
        ),
        "INNO-109": ticket(  # 11월 request 전환 뒤 12월 업데이트 없음 -> ready-to-done ticket
            who=KIM,
            created="2026-10-01T09:00",
            status="ready-to-done",
            changelog=[change("2026-11-20T10:00", "In Progress", "ready-to-done", KIM)],
            comments=[human("2026-11-21T10:00")],  # 11월 사람 comment는 12월 업데이트가 아님
        ),
        "INNO-110": ticket(
            who=LEE, created="2026-11-03T09:00", status="In Progress", changelog=[desc_edit("2026-12-08T10:00")]
        ),
        "INNO-111": ticket(who=KIM, created="2026-11-03T09:00", status="To Do", comments=[human("2026-12-09T10:00")]),
        "INNO-112": ticket(who=PARK, created="2026-11-04T09:00", status="In Progress"),  # SUBTASKS의 INNO-130
        "INNO-113": ticket(who=LEE, created="2026-11-05T09:00", status="In Progress"),  # PRS의 PR
        "INNO-114": ticket(  # 1일 0시에 Backlog -> 기존 ticket 아님
            who=PARK,
            created="2026-10-01T09:00",
            status="Backlog",
            changelog=[change("2026-10-30T10:00", "In Progress", "Backlog", PARK)],
        ),
        "INNO-120": ticket(who=KIM, created="2026-12-14T09:00", status="To Do"),
        "INNO-121": ticket(who=LEE, created="2026-12-15T09:00", status="In Progress"),
    }


SUBTASKS = [subtask("INNO-130", "INNO-112", "2026-12-11T10:00")]
PRS = [
    {"title": "INNO-113 검색 기능 추가", "createdAt": "2026-12-12T01:00:00Z"},
    {"title": "INNO-1130 다른 ticket", "createdAt": "2026-12-12T01:00:00Z"},
]


def report(rp_run, sample: dict, m: str = "2026-12", prs=PRS, summ=None) -> list[str]:
    """sample과 SUBTASKS, PRS로 run_report를 실행한 메시지 목록. prs가 None이면 PR 검색 실패."""
    return rp_run.run_report(FakeJira(sample, SUBTASKS), m, LEAD_ID, summ or Summ(), pr_search=lambda o, a, b: prs)


def test_comment_format_matches_apply(rp_parse, rp_metrics, ja):
    """scripts/src/jira/report/parse.py가 따로 둔 문구가 comment.py와 같고, apply.py가 만든 comment를 읽음."""
    assert rp_parse.VERDICT_KO == {k: v for k, v in ja.VERDICT_KO.items() if k is not None}
    assert rp_parse.RESULT_KO == ja.RESULT_KO
    head = ja.review_comment("pass", [], [], [], [], "", [], []).splitlines()[0]
    assert head == f"{rp_parse.VERDICT_PREFIX}{ja.VERDICT_KO['pass']}{rp_parse.VERDICT_SUFFIX}"
    body = review(ja, "2026-12-01T09:00", "fix", checks(T2="fail", R4="pass", A2="n/a"))["body"]
    assert rp_parse.parse_review(body) == ("보류", {"T2": "fail", "R4": "pass", "A2": "n/a"})
    assert rp_parse.parse_doc_review(body) is None
    doc_body = doc(ja, "2026-12-01T09:00", checks(T4="fail", T5="pass"))["body"]
    assert rp_parse.parse_review(doc_body) is None
    assert rp_parse.parse_doc_review(doc_body) == {"T4": "fail", "T5": "pass"}
    assert rp_parse.table_rows(doc_body)[0] == ("T4", ja.check_label("T4"), "fail")
    line = ja.deliverables_summary([{"id": 1}, {"id": 2}], [{"id": 1, "done": True}], [{"result": "x"}])
    assert rp_metrics.DELIVERABLES_RE.search(line).groups() == ("2", "1")


def test_run_branch(rp_parse):
    cases = [
        ({"mode": "review", "verdict": "pass", "requestNo": 1, "retry": False}, "first"),
        ({"mode": "review", "verdict": "fix", "requestNo": None, "retry": False}, "first"),
        ({"mode": "review", "verdict": "pass", "requestNo": 2, "retry": False}, "cycle"),
        ({"mode": "review", "verdict": "escalate", "requestNo": 5, "retry": False}, "cycle"),
        ({"mode": "review", "verdict": "failed", "requestNo": 1, "retry": False}, "retry"),
        ({"mode": "review", "verdict": "pass", "requestNo": 3, "retry": True}, "retry"),
        ({"mode": "digest", "verdict": "digest", "requestNo": None, "retry": False}, "digest"),
        ({"mode": "digest", "verdict": "failed", "requestNo": None, "retry": False}, "retry"),
    ]
    assert [rp_parse.run_branch(e) for e, _ in cases] == [b for _, b in cases]


def test_usage_sums_by_kst_month(rp_period, rp_fetch, rp_metrics):
    tickets = load(
        rp_fetch,
        {
            "INNO-1": ticket(
                runs=[
                    run("2026-11-30T23:59", 1, 2.0),  # 11월
                    {**run("2026-12-01T00:00", 2, 1.0), "at": "2026-11-30T15:00:00+00:00"},  # 한국 시간 12-01 00:00
                    run("2026-12-02T10:00", None, None, mode="digest", verdict="digest"),  # 비용 없음
                    run("2026-12-03T10:00", 1, 0.5, verdict="failed"),
                    "깨진 항목",
                ]
            )
        },
    )
    u = rp_metrics.usage(tickets, month(rp_period, "2026-12"))
    assert dict(u.runs) == {"cycle": 1, "digest": 1, "retry": 1}
    assert u.cost == {"first": 0.0, "cycle": 1.0, "retry": 0.5, "digest": 0.0}
    assert (u.review_runs, u.missing_cost, u.total_runs) == (2, 1, 3)
    assert u.tokens == {"input": 300, "output": 150, "cacheWrite": 30, "cacheRead": 3000}
    assert rp_metrics.usage(tickets, month(rp_period, "2026-11")).cost["first"] == 2.0


def test_usage_judgement_boundaries(rp_model, rp_metrics):
    def u(cost: float, reviews: int):
        x = rp_model.Usage()
        x.cost["first"], x.review_runs = cost, reviews
        return x

    assert rp_metrics.usage_judgement(u(15.0, 0), u(10.0, 10)) == (
        True,
        "해당함",
        ["이번 달 15.00 USD ≥ 전월 × 1.5(15.00 USD)", "전월 검수 실행 10건 ≥ 10건"],
    )
    assert rp_metrics.usage_judgement(u(14.99, 0), u(10.0, 10))[:2] == (False, "해당하지 않음")
    assert rp_metrics.usage_judgement(u(14.99, 0), u(10.0, 10))[2][0] == "이번 달 14.99 USD < 전월 × 1.5(15.00 USD)"
    assert rp_metrics.usage_judgement(u(0.3, 0), u(0.2, 10))[0] is True  # 0.2 × 1.5의 부동소수 오차에도 경계 포함
    assert rp_metrics.usage_judgement(u(100.0, 0), u(10.0, 9)) == (None, "판정 불가", ["전월 검수 실행 9건 < 10건"])
    assert rp_metrics.usage_judgement(u(1.0, 0), u(0.0, 12)) == (None, "판정 불가", ["전월 API 환산 비용 기록 없음"])


def test_rerun_of_same_request_is_retry(rp_fetch):
    """같은 ticket에서 requestNo가 같고 반영에 성공한 review 실행이 앞서 있으면 그 뒤 실행은 재실행·실패 갈래.

    앞선 실행이 반영에 실패했으면 첫 성공 실행은 원래 갈래로 둔다.
    """
    tickets = load(
        rp_fetch,
        {
            "INNO-1": ticket(
                runs=[
                    run("2026-12-01T10:05", 1, 0.4),  # 같은 request 전환 1의 두 번째 실행
                    run("2026-12-01T10:00", 1, 0.3, verdict="failed"),  # 시각이 더 이름. 반영 실패
                    run("2026-12-02T10:00", 2, 0.5),
                    run("2026-12-02T11:00", 2, 0.6),  # 같은 request 전환 2의 두 번째 실행
                    run("2026-12-03T10:00", None, 0.2, mode="digest", verdict="digest"),
                    run("2026-12-03T11:00", None, 0.2, mode="digest", verdict="digest"),  # 정리 모드는 그대로
                ]
            ),
            "INNO-2": ticket(runs=[run("2026-12-01T10:00", 1, 1.0)]),  # 다른 ticket의 request 전환 1은 따로 셈
        },
    )
    branches = {t.key: [(r.request_no, r.branch) for r in t.runs] for t in tickets}
    assert branches == {
        "INNO-1": [(1, "retry"), (1, "first"), (2, "cycle"), (2, "retry"), (None, "digest"), (None, "digest")],
        "INNO-2": [(1, "first")],
    }


def test_candidates_conditions_a_b(rp_period, rp_fetch, rp_metrics, ja):
    tickets = load(
        rp_fetch,
        {
            "INNO-1": ticket(  # 김담당: 12월 반려 2회(팀장, 담당자 1회씩) -> 조건 A. 11월 반려는 세지 않음
                who=KIM,
                changelog=[
                    change("2026-11-30T10:00", "ready-to-done", "In Progress"),
                    change("2026-12-01T10:00", "ready-to-done", "In Progress"),
                    change("2026-12-02T10:00", "Ready-To-Done", "In Progress", KIM),
                ],
            ),
            "INNO-2": ticket(  # 이담당: T2 ❌가 두 ticket에 1회씩, T4 ❌가 두 문서화 리뷰 comment에 1회씩 -> 조건 B
                who=LEE,
                comments=[
                    review(ja, "2026-12-03T10:00", "fix", checks(T2="fail", R4="fail")),
                    doc(ja, "2026-12-03T10:01", checks(T4="fail")),
                ],
            ),
            "INNO-3": ticket(
                who=LEE,
                comments=[
                    review(ja, "2026-12-04T10:00", "fix", checks(T2="fail")),
                    doc(ja, "2026-12-04T10:01", checks(T4="fail")),
                    review(ja, "2026-11-04T10:00", "fix", checks(R4="fail")),  # 11월: 세지 않음
                ],
            ),
            "INNO-4": ticket(  # 박담당: 반려 1회, ❌ 1회 -> 후보 아님
                who=PARK,
                changelog=[change("2026-12-05T10:00", "ready-to-done", "In Progress")],
                comments=[review(ja, "2026-12-05T09:00", "fix", checks(T2="fail"))],
            ),
            "INNO-5": ticket(changelog=[change(f"2026-12-0{d}T10:00", "ready-to-done", "In Progress") for d in (1, 2)]),
        },
    )
    cands = rp_metrics.candidates(tickets, month(rp_period, "2026-12"))
    assert set(cands) == {"acc-kim", "acc-lee"}  # 담당자가 없는 INNO-5는 세지 않음
    assert (cands["acc-kim"].name, cands["acc-kim"].rejected, cands["acc-kim"].failed) == (
        "김담당",
        [("INNO-1", 2)],
        [],
    )
    assert cands["acc-lee"].rejected == []
    assert cands["acc-lee"].failed == [("T2", 2), ("T4", 2)]


def test_followup_items(rp_period, rp_fetch, rp_metrics, ja):
    """지난달 후보의 항목마다 이번 달 결과. 조건 B는 검사 ID마다 이번 달 ❌ 횟수, 조건 A는 반려 2회 이상 ticket 유무."""

    def person(who: dict, december: list[dict]) -> dict:
        nov = [
            review(ja, "2026-11-10T10:00", "fix", checks(T2="fail", T4="fail")),
            review(ja, "2026-11-12T10:00", "fix", checks(T2="fail", T4="fail")),
        ]
        return {
            f"{who['accountId']}-1": ticket(who=who, comments=nov),
            f"{who['accountId']}-2": ticket(who=who, comments=december),
        }

    a, b, c, d, e, f = ({**KIM, "accountId": f"acc-{x}", "displayName": f"담당{x}"} for x in "abcdef")
    nov_rejects = [change(f"2026-11-0{n}T10:00", "ready-to-done", "In Progress") for n in (2, 3)]
    specs = {
        **person(a, [review(ja, "2026-12-03T10:00", "fix", checks(T2="fail"))]),  # T2 재발, T4 0회
        **person(b, [review(ja, "2026-12-03T10:00", "pass", checks(T2="pass"))]),  # 모두 0회
        **person(c, [review(ja, "2026-12-03T10:00", "fix", checks(T2="pass", R3="fail"))]),  # T2, T4 모두 0회
        **person(d, []),  # 12월 검수 없음
        **person(
            f, [doc(ja, "2026-12-03T10:00", checks(T2="fail"))]
        ),  # 12월 검수 comment 없이 문서화 리뷰 comment만 있음
        "E-1": ticket(who=e, changelog=nov_rejects),  # 조건 A: 11월 반려 2회
        "E-2": ticket(who=e, comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]),
        "E-3": ticket(  # 12월 반려 3회(9, 10, 11일)
            who=e, changelog=[change(f"2026-12-{n:02d}T10:00", "ready-to-done", "In Progress") for n in (9, 10, 11)]
        ),
    }
    tickets = load(rp_fetch, specs)
    dec, nov = month(rp_period, "2026-12"), month(rp_period, "2026-11")
    prev = rp_metrics.candidates(tickets, nov)
    assert set(prev) == {"acc-a", "acc-b", "acc-c", "acc-d", "acc-e", "acc-f"}
    result = dict(rp_metrics.followup(prev, tickets, dec))
    t2, t4 = "진행 배경을 작성했는가: ❌ 2회", "진행 배경을 구체적으로 작성했는가: ❌ 2회"  # 검사 ID 대신 검사 이름
    assert result["담당a"] == [(t2, "이번 달 1회 ❌", True), (t4, "이번 달 0회 ✅", True)]
    assert result["담당b"] == [(t2, "이번 달 0회 ✅", True), (t4, "이번 달 0회 ✅", True)]
    assert result["담당c"] == [(t2, "이번 달 0회 ✅", True), (t4, "이번 달 0회 ✅", True)]
    assert result["담당d"] == [(t2, "-(이번 달 검수 없음)", True), (t4, "-(이번 달 검수 없음)", True)]
    # 문서화 리뷰 comment만 있어도 "검수 없음"이 아니고 그 comment의 ❌를 셈
    assert result["담당f"] == [(t2, "이번 달 1회 ❌", True), (t4, "이번 달 0회 ✅", True)]
    assert result["담당e"] == [("E-1 반려 2회", "이번 달 E-3 반려 3회 ❌", False)]
    # 이번 달 반려 2회 이상 ticket이 없으면 ✅(E-3의 반려가 1회뿐인 경우)
    tickets = load(
        rp_fetch,
        {
            **specs,
            "E-3": ticket(who=e, changelog=[change("2026-12-09T10:00", "ready-to-done", "In Progress")]),
        },
    )
    assert dict(rp_metrics.followup(rp_metrics.candidates(tickets, nov), tickets, dec))["담당e"] == [
        ("E-1 반려 2회", "이번 달 반려 2회 이상 ticket 없음 ✅", False)
    ]
    # 검수 comment가 없는 달에는 조건 A 항목도 ✅, ❌ 대신 "-(이번 달 검수 없음)"
    only_a = load(rp_fetch, {"E-1": specs["E-1"]})
    assert rp_metrics.followup(rp_metrics.candidates(only_a, nov), only_a, dec) == [
        ("담당e", [("E-1 반려 2회", "-(이번 달 검수 없음)", False)])
    ]


def test_judge_cells_and_exclusions(rp_period, rp_fetch, rp_metrics, ja):
    """3.3절 표의 여섯 칸, 팀장 외 전환 제외, 자동 보류 제외, 다음 검수 comment 전까지만 봄."""
    rtd, ip, done = "ready-to-done", "In Progress", "Done"

    def case(v: str, dst: str | None, who: dict = LEAD, note: str = "상태를 바꾸지 않고 팀장 확인을 요청함") -> dict:
        log = [change("2026-12-01T09:00", ip, rtd, KIM)]
        if dst:
            log.append(change("2026-12-01T11:00", rtd, dst, who))
        return ticket(who=KIM, changelog=log, comments=[review(ja, "2026-12-01T10:00", v, checks(T1="pass"), note)])

    specs = {
        "P-done": case("pass", done),
        "P-ip": case("pass", ip),
        "F-ip": case("fix", ip),
        "F-done": case("fix", done),
        "E-done": case("escalate", done),
        "E-ip": case("escalate", ip),
        "F-owner": case("fix", ip, KIM),
        "F-hold": case("fix", ip, LEAD, HOLD_NOTE),
        "P-backlog": case("pass", "Backlog"),
        "F-none": case("fix", None),
        "Two": ticket(  # 보류 뒤 전환 없이 다시 검수(통과), 그 뒤 팀장 done: 첫 검수 comment는 전환 없음
            who=KIM,
            changelog=[change("2026-12-01T09:00", ip, rtd, KIM), change("2026-12-02T11:00", rtd, done)],
            comments=[
                review(ja, "2026-12-01T10:00", "fix", checks(T1="pass")),
                review(ja, "2026-12-02T10:00", "pass", checks(T1="pass")),
            ],
        ),
    }
    tickets = {t.key: t for t in load(rp_fetch, specs)}
    got = {k: rp_metrics.judge(t.reviews, t.changes, LEAD_ID) for k, t in tickets.items()}
    assert got == {
        "P-done": ["일치"],
        "P-ip": ["불일치"],
        "F-ip": ["일치"],
        "F-done": ["불일치"],
        "E-done": ["검토 요청"],
        "E-ip": ["검토 요청"],
        "F-owner": ["팀장 외 전환"],
        "F-hold": ["자동 보류"],
        "P-backlog": ["기타 전환"],
        "F-none": ["전환 없음"],
        "Two": ["전환 없음", "일치"],
    }
    a = rp_metrics.agreement_summary(
        rp_metrics.agreement_cases(tickets.values(), LEAD_ID), rp_period.months_span("2026-10", "2026-12")
    )
    assert (a["match"], a["judged"]) == (3, 5)
    assert (a["escalate"], a["total"]) == (2, 12)
    assert a["excluded"] == {"자동 보류": 1, "팀장 외 전환": 1, "전환 없음": 2, "기타 전환": 1}
    no_lead = rp_metrics.judge(tickets["P-done"].reviews, tickets["P-done"].changes, "")
    assert no_lead == ["팀장 외 전환"]


def test_recent_20(rp_time, rp_period, rp_metrics, rp_message):
    dt = rp_message.dt
    base = dt.datetime(2026, 10, 1, tzinfo=rp_time.KST)
    cases = [(base + dt.timedelta(days=i), "불일치") for i in range(2)]
    cases += [(base + dt.timedelta(days=2 + i), "일치") for i in range(20)]
    cases += [(base + dt.timedelta(days=30), "검토 요청"), (dt.datetime(2027, 1, 2, tzinfo=rp_time.KST), "불일치")]
    a = rp_metrics.agreement_summary(sorted(cases), rp_period.months_span("2026-10", "2026-12"))
    assert (a["match"], a["judged"]) == (20, 22)  # 분기값
    assert (a["recent_match"], a["recent_n"]) == (20, 20)  # 분기 끝 전 최근 20건. 2027-01 건과 검토 요청은 뺌
    assert (a["escalate"], a["total"]) == (1, 23)


def test_kr_rows(rp_period, rp_fetch, rp_metrics):
    def task(parent, done_at: str | None, desc: str = "", itype: str = "Task") -> dict:
        log = [change(done_at, "ready-to-done", "Done")] if done_at else []
        return ticket(itype=itype, who=KIM, parent=parent, desc=desc, changelog=log)

    tickets = load(
        rp_fetch,
        {
            "INNO-1": task(KR23, "2026-11-02T10:00", "h2. 결과 산출물\n예상 산출물 3개 중 2개 달성\n# *a* / ✅ 달성"),
            "INNO-2": task(KR23, "2026-12-02T10:00", "예상 산출물 2개 중 2개 달성, 초과 달성 1건"),
            "INNO-3": task(KR23, "2026-10-02T10:00", "결과 산출물 구역 없음"),  # 달성 요약 줄 없음
            "INNO-4": task(KR23, "2026-09-30T23:59", "예상 산출물 9개 중 9개 달성"),  # 분기 전
            "INNO-5": task(KR23, None, "예상 산출물 9개 중 9개 달성"),  # done 아님
            "INNO-6": task(KR23, "2026-11-02T10:00", "예상 산출물 9개 중 9개 달성", "Bug"),  # Task 아님
            "INNO-7": task(KR33, "2026-12-03T10:00", "예상 산출물 1개 중 0개 달성"),
            "INNO-8": task(EPIC, "2026-12-03T10:00", "예상 산출물 1개 중 1개 달성"),  # 상위가 KR 아님
        },
    )
    rows = rp_metrics.kr_rows(tickets, rp_period.months_span("2026-10", "2026-12"))
    got = [(r.key, r.name, r.done, r.achieved, r.expected, r.no_line) for r in rows]
    assert got == [
        ("INNO-23", "문서화 품질 개선", 3, 4, 5, 1),
        ("INNO-33", "검수 자동화", 1, 0, 1, 0),
        ("", "상위 KR 없음", 1, 1, 1, 0),
    ]


MONTHLY = ["Kai 할 일", "판정 일치율", "팀 ticket 진행", "팀 검수 결과", "팀원별 검수 결과", "Claude 사용량"]
QUARTERLY = ["판정 일치율", "KR 진행", "팀 검수 결과", "팀원별 검수 결과", "Claude 사용량"]
YEARLY = ["판정 일치율", "팀 검수 결과", "팀원별 검수 결과", "Claude 사용량"]
DEF_LINE = "지표 정의: <https://github.com/everex-ai/.github/blob/main/docs/jira-doc-agent/alerts.md|alerts.md>"
TITLE_RE = re.compile(r"\*(\d+)\. (.+?)\*( \(.+\))?")


def assert_shape(msg: str, title: str, span: str, sections: list[str] = MONTHLY) -> None:
    """메시지 하나의 공통 규칙.

    제목 줄(굵은 제목, 대상 기간), 번호를 붙인 절 제목과 순서, 절 앞의 빈 줄, 끝의 지표 정의 줄,
    절 아래 줄의 들여쓰기와 기호(4칸 •, 8칸 ◦, 12칸 이상 ‣), code block 밖 줄마다 50자 이내.
    """
    lines = msg.splitlines()
    assert lines[0] == f"*{title}* {span}"
    assert lines[-2:] == ["", DEF_LINE]
    heads = [m for x in lines if (m := TITLE_RE.fullmatch(x))]
    assert [(int(m[1]), m[2]) for m in heads] == [(i, name) for i, name in enumerate(sections, 1)]
    for i, line in enumerate(lines):
        if TITLE_RE.fullmatch(line):
            assert lines[i - 1] == ""
    in_code = False
    for line in lines[1:-2]:
        if line == "```":
            in_code = not in_code
        elif in_code or line == "" or TITLE_RE.fullmatch(line):
            continue
        else:
            # 절 제목 아래 줄은 한 단계 더 들여 씀: 4칸 •, 8칸 ◦, 12칸 이상 ‣
            assert line.startswith(("    • ", "        ◦ ", "            ‣ ", "                ‣ ")), line
    assert not in_code
    assert_line_length(msg)


@pytest.mark.parametrize("m", range(1, 13))
def test_bundles_by_month_and_empty_data(rp_period, rp_message, rp_run, m):
    fake, summ = FakeJira({}), Summ()
    msgs = rp_run.run_report(fake, f"2026-{m:02d}", LEAD_ID, summ)
    assert len(msgs) == (3 if m == 12 else 2 if m % 3 == 0 else 1)
    last = (
        (rp_period.months_span(f"2026-{m:02d}", f"2026-{m:02d}")[1] - rp_message.dt.timedelta(days=1))
        .date()
        .isoformat()
    )
    assert_shape(msgs[0], f"[2026-{m:02d} jira-doc 월간 보고]", f"2026-{m:02d}-01–{last}")
    if m % 3 == 0:
        assert_shape(msgs[1], f"[2026 Q{m // 3} jira-doc 분기 보고]", f"2026-{m - 2:02d}-01–{last}", QUARTERLY)
    if m == 12:
        assert_shape(msgs[2], "[2026 jira-doc 연간 보고]", "2026-01-01–2026-12-31", YEARLY)
    body = "\n".join(msgs)
    assert "기록 없음임" not in body
    assert "PR 검색 실패" not in body
    assert block(msgs[0], "*1. Kai 할 일*", 4) == [
        "    • ready-to-done 전환 대기 0건",
        "    • 구두 피드백 대상 0명",
        "    • 지난달 피드백 대상 없음",
        "",
    ]
    assert block(msgs[0], "*2. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)", 3) == [
        "    • 이번 달 -, 최근 20건 -",
        "    • Kai 확인까지 걸린 시간: -",
        "",
    ]
    assert block(msgs[0], "*3. 팀 ticket 진행*", 9) == [
        "    • 지난달에서 넘어온 ticket 0개",
        "        ◦ 완료 0",
        "        ◦ 업데이트 있음 0",
        "        ◦ 업데이트 없음 0",
        "    • 이번 달에 만들어진 ticket 0개",
        "        ◦ 이번 달 done 0",
        "        ◦ 진행 중 0",
        "    • 다음 달로 넘어갈 ticket 0개(넘어온 0, 만들어진 0)",
        "",
    ]
    assert block(msgs[0], "*4. 팀 검수 결과*", 3) == [
        "    • 첫 검수 통과율 - (전월 기록 없음)",
        "    • 최대 검수 반복 -",
        "    • stop 사유 기록률 대상 없음",
    ]
    assert block(msgs[0], "*5. 팀원별 검수 결과*", 1) == ["    • 기록 없음"]
    for i, msg in enumerate(msgs):
        want = [
            "    • API 환산 금액 0.00 USD (직전 기록 없음)",
            "    • 자동 검수 소요 시간 -",
            "    • 비용 상위 ticket: -",
        ]
        if i == 2:  # 연간 묶음
            want.insert(1, "        ◦ 분기별: Q1 -, Q2 -, Q3 -, Q4 -")
        title = msg.splitlines().index(next(x for x in msg.splitlines() if x.endswith(". Claude 사용량*")))
        assert msg.splitlines()[title + 1 : title + 1 + len(want)] == want
    # 읽기 시작 달: 전월, 분기 묶음이 붙는 달은 전 분기 첫 달, 연간 묶음이 붙는 달은 전년 1월(JQL은 하루 앞선 날)
    since = {1: "2025-11-30", 3: "2025-09-30", 6: "2025-12-31", 9: "2026-03-31", 11: "2026-09-30", 12: "2024-12-31"}
    if m in since:
        assert fake.jql[0] == (
            "project = INNO AND issuetype in (Task, Bug, Issue) "
            f'AND (updated >= "{since[m]}" OR status not in ("done", "Backlog", "Deleted"))'
        )
    sp = rp_period.months_span(f"2026-{m:02d}", f"2026-{m:02d}")
    sub_day = (sp[0] - rp_message.dt.timedelta(days=1)).date().isoformat()
    assert fake.searches[1] == (
        "project = INNO AND issuetype in subTaskIssueTypes() "
        f'AND updated >= "{sub_day}" AND created < "{(sp[1] + rp_message.dt.timedelta(days=1)).date().isoformat()}"',
        ["parent", "created"],
    )
    assert summ.extra and summ.rows == []


def test_build_jql(rp_fetch, rp_message):
    assert rp_fetch.build_jql("INNO", rp_message.dt.date(2026, 10, 1)) == (
        'project = INNO AND issuetype in (Task, Bug, Issue) AND (updated >= "2026-09-30" '
        'OR status not in ("done", "Backlog", "Deleted"))'
    )


def test_collect_skips_test_tickets(rp_fetch):
    """제목이 시험 ticket 머리말(앞 공백 무시)로 시작하는 ticket은 정기 보고에서 빠지고 일반 ticket만 남는다."""
    tickets = {
        "INNO-1": ticket(title="[jira-doc 테스트] 검수 확인"),
        "INNO-2": ticket(title="[jira-doc 시험] 정리 확인"),
        "INNO-3": ticket(title="[automation 테스트] 전환 확인"),
        "INNO-4": ticket(title="  [jira-doc 테스트] 앞 공백"),
        "INNO-5": ticket(title="추론 지연 개선"),
        "INNO-6": ticket(title="설명 중 [jira-doc 테스트] 언급"),  # 머리말이 앞에 없으면 일반 ticket
    }
    assert [t.key for t in load(rp_fetch, tickets)] == ["INNO-5", "INNO-6"]


def test_state_at(rp_period, rp_fetch, rp_metrics):
    """1일 0시 전 마지막 변경의 도착 상태, 없으면 뒤 첫 변경의 출발 상태, 변경이 없으면 지금 상태."""
    tickets = {
        t.key: t
        for t in load(
            rp_fetch,
            {
                "BEFORE": ticket(
                    status="done",
                    changelog=[
                        change("2026-11-05T10:00", "To Do", "In Progress"),
                        change("2026-11-30T23:59", "In Progress", "ready-to-done"),
                        change("2026-12-02T10:00", "ready-to-done", "done"),
                    ],
                ),
                "AFTER": ticket(status="In Progress", changelog=[change("2026-12-01T00:00", "Backlog", "In Progress")]),
                "NONE": ticket(status="To Do"),
            },
        )
    }
    start = rp_period.months_span("2026-12", "2026-12")[0]
    assert rp_metrics.state_at(tickets["BEFORE"], start) == "ready-to-done"
    assert rp_metrics.state_at(tickets["AFTER"], start) == "Backlog"  # 0시 정각의 변경은 그 뒤 첫 변경으로 봄
    assert rp_metrics.state_at(tickets["NONE"], start) == "To Do"


def test_ticket_overview_update_records_and_causes(rp_period, rp_fetch, rp_metrics, ja):
    """업데이트 기록 다섯 가지를 하나씩 세고, 업데이트 없는 기존 ticket은 기간 끝 상태 이름별로 셈."""
    old = "2026-11-01T09:00"
    specs = {
        "COMMENT": ticket(created=old, status="In Progress", comments=[human("2026-12-03T10:00")]),
        "DESC": ticket(created=old, status="In Progress", changelog=[desc_edit("2026-12-03T10:00")]),
        "STATUS": ticket(created=old, status="done", changelog=[change("2026-12-03T10:00", "ready-to-done", "done")]),
        "SUB": ticket(created=old, status="In Progress"),
        "INNO-5": ticket(created=old, status="In Progress"),  # PR 추가
        "AGENT": ticket(  # agent comment(검수 comment)만 있음 -> 업데이트 아님, In Progress
            created=old, status="In Progress", comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]
        ),
        "WAIT": ticket(  # 11월 request 전환 뒤 기록 없음 -> ready-to-done
            created=old, status="ready-to-done", changelog=[change("2026-11-20T10:00", "In Progress", "ready-to-done")]
        ),
        "TODO": ticket(created=old, status="To Do", comments=[human("2026-11-30T23:59")]),  # 11월 comment -> To Do
        "DONE": ticket(created=old, status="done", changelog=[change("2026-11-30T10:00", "In Progress", "done")]),
        "BACKLOG": ticket(  # 1일 0시 Backlog, 12월에 다시 진행 -> 기존 ticket 아님
            created=old, status="In Progress", changelog=[change("2026-12-05T10:00", "Backlog", "In Progress")]
        ),
        "NEW1": ticket(created="2026-12-01T00:00", status="To Do"),
        "NEW2": ticket(created="2026-12-20T10:00", status="In Progress"),
        "NEW3": ticket(created="2026-12-21T10:00", status="Done"),
        "NEW4": ticket(created="2026-12-22T10:00", status="In Progress"),
        "LATER": ticket(created="2027-01-02T10:00", status="To Do"),  # 기간 뒤에 만듦 -> 세지 않음
    }
    tickets = load(rp_fetch, specs)
    by_key = {t.key: t for t in tickets}
    sp = month(rp_period, "2026-12")
    rp_fetch.attach_updates(
        tickets,
        rp_fetch.fetch_subtasks(
            FakeJira({}, [subtask("SUB-1", "SUB", "2026-12-04T10:00")]), "INNO", sp[0].date(), sp[1].date()
        ),
        rp_fetch.pr_times([{"title": "[INNO-5] PR 추가", "createdAt": "2026-12-05T01:00:00Z"}], "INNO"),
    )
    for key in ("COMMENT", "DESC", "STATUS", "SUB", "INNO-5"):
        assert rp_metrics.updated_in(by_key[key], sp), key
    for key in ("AGENT", "WAIT", "TODO"):
        assert not rp_metrics.updated_in(by_key[key], sp), key
    ov = rp_metrics.ticket_overview(tickets, sp, sp[0])
    assert (ov.existing, ov.updated, ov.updated_done) == (8, 5, 1)
    assert dict(ov.idle) == {"ready-to-done": 1, "In Progress": 1, "To Do": 1}
    assert dict(ov.new) == {"To Do": 1, "In Progress": 2, "done": 1}
    # PR 검색이 실패하면(PR 시각 없음) PR 추가만 있는 ticket은 업데이트 없음
    rp_fetch.attach_updates(tickets, {}, {})
    assert not rp_metrics.updated_in(by_key["INNO-5"], sp)


def test_subtask_records_count_as_parent_update(rp_period, rp_fetch, rp_metrics, ja):
    """sub-task 생성뿐 아니라 기간 안의 사람 comment, 상태 변경, description 수정도 상위 ticket 업데이트로 셈.

    sub-task의 agent comment와 기간 밖 기록은 세지 않는다.
    """
    old = "2026-10-01T09:00"
    specs = {k: ticket(created=old, status="In Progress") for k in ("C", "S", "D", "AGENT", "OUT", "NONE")}
    tickets = load(rp_fetch, specs)
    by_key = {t.key: t for t in tickets}
    subs = [
        subtask("C-1", "C", old, comments=[human("2026-12-03T10:00")]),
        subtask("S-1", "S", old, changelog=[change("2026-12-04T10:00", "To Do", "In Progress")]),
        subtask("D-1", "D", old, changelog=[desc_edit("2026-12-05T10:00")]),
        subtask("AGENT-1", "AGENT", old, comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]),
        subtask("OUT-1", "OUT", old, comments=[human("2026-11-30T23:59")], changelog=[desc_edit("2027-01-02T10:00")]),
    ]
    sp = month(rp_period, "2026-12")
    j = FakeJira({}, subs)
    rp_fetch.attach_updates(tickets, rp_fetch.fetch_subtasks(j, "INNO", sp[0].date(), sp[1].date()), {})
    for key in ("C", "S", "D"):
        assert rp_metrics.updated_in(by_key[key], sp), key
    for key in ("AGENT", "OUT", "NONE"):
        assert not rp_metrics.updated_in(by_key[key], sp), key
    # 기간 시작 전날부터 갱신된 sub-task 중 기간 끝 다음 날 전에 만들어진 것을 찾는다
    assert 'updated >= "2026-11-30"' in j.jql[-1] and 'created < "2027-01-02"' in j.jql[-1]


def test_max_request_count_and_members(rp_period, rp_fetch, rp_metrics, ja):
    def reqs(who: dict, days: list[int], **kw) -> dict:
        log = [change(f"2026-12-{d:02d}T09:00", "In Progress", "ready-to-done", who) for d in days]
        return ticket(who=who, changelog=log, **kw)

    tickets = load(
        rp_fetch,
        {
            "INNO-12": reqs(KIM, [1, 2]),
            "INNO-9": reqs(KIM, [3, 4]),  # 같은 횟수면 짧은 키가 앞섬
            "INNO-30": reqs(LEE, [1, 2, 3], comments=[review(ja, "2026-12-01T10:00", "pass", checks(R4="pass"))]),
            "INNO-31": ticket(who=LEE, changelog=[change("2026-11-30T09:00", "In Progress", "ready-to-done")]),
            "INNO-40": ticket(who=PARK, created="2026-10-01T09:00", status="done"),  # 기록 없음 -> 팀원별에서 뺌
        },
    )
    sp = month(rp_period, "2026-12")
    assert rp_metrics.max_request_count(tickets, sp) == (3, "INNO-30")
    assert rp_metrics.max_request_count([t for t in tickets if t.assignee_id == "acc-kim"], sp) == (2, "INNO-9")
    assert rp_metrics.max_request_count([], sp) == (0, "")
    rows = {r.name: r for r in rp_metrics.member_rows(tickets, sp)}
    assert set(rows) == {"김담당", "이담당"}
    assert (rows["이담당"].first, rows["이담당"].max_request, rows["이담당"].stop) == ((1, 1), (3, "INNO-30"), (1, 1))
    assert rows["김담당"].max_request == (2, "INNO-9")
    assert "박담당" in {r.name for r in rp_metrics.member_rows(tickets, sp, include=["acc-park"])}


def test_lead_wait_and_confirm(rp_time, rp_period, rp_fetch, rp_metrics, rp_message, ja):
    """ready-to-done ticket은 기간 끝 ready-to-done ticket, request 전환 뒤 상태 변경까지는 팀장 계정의 전환만 셈.

    request 전환 뒤 상태 변경까지에서 자동 보류 전환(진입 뒤 전환 전 마지막 검수 comment가 자동 보류)은 뺌.
    """
    rtd, ip = "ready-to-done", "In Progress"
    tickets = load(
        rp_fetch,
        {
            "W1": ticket(  # 12-24(목) 진입 -> 12-31(목)까지 영업일 5일(25, 28, 29, 30, 31)
                status=rtd,
                changelog=[change("2026-12-01T09:00", ip, rtd, KIM), change("2026-12-24T18:00", ip, rtd, KIM)],
            ),
            "W2": ticket(status=rtd, changelog=[change("2026-12-30T09:00", ip, rtd, KIM)]),  # 1영업일
            "LATER": ticket(  # 기간 뒤 팀장 전환으로 지금은 done이지만 기간 끝에는 ready-to-done
                status="done",
                changelog=[change("2026-12-29T09:00", ip, rtd, KIM), change("2027-01-04T09:00", rtd, "done")],
            ),
            "C1": ticket(  # 팀장 전환 2회(1시간, 3시간), 담당자 전환 1회는 뺌
                status="done",
                changelog=[
                    change("2026-12-01T09:00", ip, rtd, KIM),
                    change("2026-12-01T10:00", rtd, ip, LEAD),
                    change("2026-12-02T09:00", ip, rtd, KIM),
                    change("2026-12-02T11:00", rtd, ip, KIM),
                    change("2026-12-03T09:00", ip, rtd, KIM),
                    change("2026-12-03T12:00", rtd, "done", LEAD),
                ],
            ),
            "PREV": ticket(  # 11월 진입, 12월 팀장 전환 -> 머문 시간 24시간
                status="done",
                changelog=[change("2026-11-30T10:00", ip, rtd, KIM), change("2026-12-01T10:00", rtd, "done", LEAD)],
            ),
            "HOLD": ticket(  # 자동 보류 검수 뒤 팀장 계정 전환은 뺌. 다음 진입의 보통 보류 뒤 전환(30분)은 셈
                status=ip,
                changelog=[
                    change("2026-12-07T09:00", ip, rtd, KIM),
                    change("2026-12-07T09:11", rtd, ip, LEAD),
                    change("2026-12-08T09:00", ip, rtd, KIM),
                    change("2026-12-08T09:30", rtd, ip, LEAD),
                ],
                comments=[
                    review(ja, "2026-12-07T09:05", "pass", checks(T1="pass")),
                    review(ja, "2026-12-07T09:10", "fix", checks(T1="fail"), HOLD_NOTE),
                    review(ja, "2026-12-08T09:10", "fix", checks(T1="fail")),
                ],
            ),
            "LATE": ticket(  # 실제 순서: 자동 보류 전환(09:05) 뒤에 auto_hold 검수 comment(09:06) -> 뺌
                status=ip,
                changelog=[change("2026-12-09T09:00", ip, rtd, KIM), change("2026-12-09T09:05", rtd, ip, LEAD)],
                comments=[review(ja, "2026-12-09T09:06", "fix", checks(T1="fail"), HOLD_NOTE)],
            ),
        },
    )
    sp = month(rp_period, "2026-12")
    assert rp_metrics.lead_wait(tickets, sp[1]) == (3, 5)
    assert rp_metrics.lead_wait([], sp[1]) == (0, 0)
    assert [(t.key, days) for t, days in rp_metrics.lead_wait_tickets(tickets, sp[1])] == [
        ("W1", 5),
        ("LATER", 2),
        ("W2", 1),
    ]  # 영업일이 큰 순
    assert sorted(rp_metrics.lead_confirm_minutes(tickets, sp, LEAD_ID)) == [30, 60, 180, 1440]
    assert rp_metrics.lead_confirm_minutes(tickets, sp, "") == []
    assert (
        rp_metrics.business_days(rp_message.dt.datetime(2026, 12, 4, 18, tzinfo=rp_time.KST), sp[1]) == 19
    )  # precheck와 같은 규칙


def test_lead_wait_counts_until_now(rp_time, rp_fetch, rp_message):
    """달 중간 실행이면 ready-to-done ticket의 최장 영업일을 실행 시각까지만 셈. 실행 시각 뒤 진입과 생성은 뺌."""
    rtd, ip = "ready-to-done", "In Progress"
    tickets = load(
        rp_fetch,
        {
            "W1": ticket(created="2026-11-02T09:00", status=rtd, changelog=[change("2026-12-01T09:00", ip, rtd, KIM)]),
            "W2": ticket(created="2026-11-02T09:00", status=rtd, changelog=[change("2026-12-20T09:00", ip, rtd, KIM)]),
            "NEW": ticket(created="2026-12-15T09:00", status=rtd),
        },
    )
    mid = rp_message.Report(
        tickets, "2026-12", LEAD_ID, now=rp_message.dt.datetime(2026, 12, 10, 12, tzinfo=rp_time.KST)
    )
    assert block(mid.monthly_message(), "*1. 팀장 할 일*", 3) == [
        "    • ready-to-done 전환 대기 1건",
        "        ◦ W1 -, 대기 7영업일",  # 12-02–12-10의 영업일. 담당자 없음, site 없음이라 링크 없음
        "    • 구두 피드백 대상 0명",
    ]
    assert "- ready-to-done ticket: 1건(최장 7영업일)" in mid.summary_lines()
    full = rp_message.Report(tickets, "2026-12", LEAD_ID)  # 실행 시각 2027-01-01(clock fixture): 기간 끝까지 셈
    assert block(full.monthly_message(), "*1. 팀장 할 일*", 5) == [  # 12-02–12-31의 영업일. 대기일 큰 순
        "    • ready-to-done 전환 대기 3건",
        "        ◦ W1 -, 대기 22영업일",
        "        ◦ NEW -, 대기 12영업일",
        "        ◦ W2 -, 대기 9영업일",
        "    • 구두 피드백 대상 0명",
    ]


def test_idle_status_names(rp_period, rp_fetch, rp_message):
    """업데이트 없음 묶음은 상태 이름과 상관없이 끝 상태가 진행 상태인 ticket을 키 순으로 한 줄씩 적음."""
    old = "2026-10-01T09:00"
    names = ["QA", "ready-to-done", "To Do", "In Progress", "In Progress"]
    tickets = load(rp_fetch, {f"INNO-{i}": ticket(created=old, status=n) for i, n in enumerate(names)})
    lines = rp_message.Report(tickets, "2026-12", LEAD_ID).progress_section(month(rp_period, "2026-12"))[2]
    assert lines[:10] == [
        "• 지난달에서 넘어온 ticket 5개",
        "    ◦ 완료 0",
        "    ◦ 업데이트 있음 0",
        "    ◦ 업데이트 없음 5",
        "        ‣ INNO-0 -",  # 담당자도 제목도 없으면 키와 "-"만 적음
        "        ‣ INNO-1 -",
        "        ‣ INNO-2 -",
        "        ‣ INNO-3 -",
        "        ‣ INNO-4 -",
        "• 이번 달에 만들어진 ticket 0개",
    ]
    many = [f"상태{i:02d}" for i in range(12)]
    tickets = load(rp_fetch, {f"INNO-{i}": ticket(created=old, status=n) for i, n in enumerate(many)})
    lines = rp_message.Report(tickets, "2026-12", LEAD_ID).progress_section(month(rp_period, "2026-12"))[2]
    assert lines[3:17] == [
        "    ◦ 업데이트 없음 12",
        *[f"        ‣ INNO-{i} -" for i in range(12)],
        "• 이번 달에 만들어진 ticket 0개",
    ]


def test_pr_search_failure(rp_fetch, rp_message, rp_run, sample, monkeypatch, no_gh):
    """GH_TOKEN이 없거나 gh가 실패하면 None. 그때 PR 추가를 업데이트에서 빼고 월간 메시지에 한 줄 적음."""
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert no_gh("everex-ai", rp_message.dt.date(2026, 11, 30), rp_message.dt.date(2026, 12, 31)) is None
    calls = []

    def fake_run(args, **kw):
        calls.append(args)
        return rp_fetch.subprocess.CompletedProcess(args, 1, "", "HTTP 401")

    monkeypatch.setenv("GH_TOKEN", "x")
    monkeypatch.setattr(rp_fetch.subprocess, "run", fake_run)
    assert no_gh("everex-ai", rp_message.dt.date(2026, 11, 30), rp_message.dt.date(2026, 12, 31)) is None
    assert calls == [
        ["gh", "search", "prs", "--owner", "everex-ai", "--created", "2026-11-30..2026-12-31"]
        + ["--json", "title,createdAt", "--limit", "1000"]
    ]
    out = '[{"title": "INNO-1 a", "createdAt": "2026-12-01T00:00:00Z"}]'
    monkeypatch.setattr(
        rp_fetch.subprocess, "run", lambda args, **kw: rp_fetch.subprocess.CompletedProcess(args, 0, out, "")
    )
    assert no_gh("everex-ai", rp_message.dt.date(2026, 11, 30), rp_message.dt.date(2026, 12, 31)) == [
        {"title": "INNO-1 a", "createdAt": "2026-12-01T00:00:00Z"}
    ]
    seen = []
    summ = Summ()
    msgs = rp_run.run_report(
        FakeJira(sample, SUBTASKS), "2026-12", LEAD_ID, summ, pr_search=lambda *a: seen.append(a) or None
    )
    assert seen == [("everex-ai", rp_message.dt.date(2026, 11, 30), rp_message.dt.date(2026, 12, 31))]
    lk = lambda k: f"<{SITE}/browse/{k}|{k}>"  # noqa: E731
    assert block(msgs[0], "*3. 팀 ticket 진행*", 17) == [
        # PR 추가만 있는 INNO-113이 업데이트에서 빠짐: 업데이트 있음 4(103, 110–112), 업데이트 없음 4(107–109, 113)
        "    • 지난달에서 넘어온 ticket 10개",
        "        ◦ 완료 2",
        f"            ‣ {lk('INNO-101')} 김담당: PoseNet-S 경량화로 엣지 기기 실시간 추론 달성",
        f"            ‣ {lk('INNO-102')} 이담당: 검색 결과 &amp; 정렬 개선",
        "        ◦ 업데이트 있음 4",
        f"            ‣ {lk('INNO-103')} 박담당: 로그인 실패 버그",
        f"            ‣ {lk('INNO-110')} 이담당",
        f"            ‣ {lk('INNO-111')} 김담당",
        f"            ‣ {lk('INNO-112')} 박담당",
        "        ◦ 업데이트 없음 4",
        f"            ‣ {lk('INNO-107')} 박담당",
        f"            ‣ {lk('INNO-108')} 박담당",
        f"            ‣ {lk('INNO-109')} 김담당",
        f"            ‣ {lk('INNO-113')} 이담당",
        "    • PR 검색 실패: PR 추가는 업데이트에서 뺌",
        "    • 이번 달에 만들어진 ticket 2개",
        "        ◦ 이번 달 done 0",
    ]
    assert all("PR 검색 실패" not in m for m in msgs[1:])
    assert "- PR 검색 실패: PR 추가는 업데이트에서 뺌" in summ.extra


def test_all_members_are_in_table(rp_run, ja):
    """담당자가 30명이어도 "외 n명"으로 줄이지 않고 전원을 이름 순으로 표에 적음. 월간, 분기, 연간 모두 같다."""
    people = [
        {"accountId": f"acc-{i:02d}", "displayName": f"담당{i:02d}", "accountType": "atlassian"} for i in range(30)
    ]
    specs = {
        f"INNO-{i + 1}": ticket(who=who, comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))])
        for i, who in enumerate(people)
    }
    for msg in rp_run.run_report(FakeJira(specs), "2026-12", LEAD_ID, Summ()):
        assert "외 " not in msg
        lines = msg.splitlines()
        start = lines.index("```")
        table = lines[start + 1 : lines.index("```", start + 1)]
        assert table[0].startswith("담당자")
        assert [x.split()[0] for x in table[1:]] == [f"담당{i:02d}" for i in range(30)]
        assert all("100.0%(1/1)" in x for x in table[1:])
        assert_line_length(msg)


def disp_width(text: str) -> int:
    """고정폭 글꼴의 화면 폭. 한글은 2칸이다."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def code_rows(msg: str) -> list[str]:
    """메시지의 첫 code block 안 줄."""
    lines = msg.splitlines()
    start = lines.index("```")
    return lines[start + 1 : lines.index("```", start + 1)]


def test_member_table_alignment(rp_text):
    """칸은 한글을 2칸으로 세어 맞추고 줄 끝 공백은 없음. 칸 값의 &, <, >는 채운 뒤에 바꿈."""
    rows = [["김담당", "55.6%(5/9)", "2회"], ["Liam", "100.0%(6/6)", "-"], ["R&D<팀>", "-", "10회"]]
    table = rp_text.member_table(["담당자", "첫 검수 통과", "최대 반복"], rows)
    assert table == [
        "```",
        "담당자   첫 검수 통과  최대 반복",
        "김담당   55.6%(5/9)    2회",
        "Liam     100.0%(6/6)   -",
        "R&amp;D&lt;팀&gt;  -             10회",
        "```",
    ]
    # 채우는 칸 수는 바꾸기 전 문자열로 셈: 둘째 칸이 모든 줄에서 같은 화면 폭에서 시작함
    raw = [x.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">") for x in table[1:-1]]
    starts = {disp_width(x[: x.index(c)]) for x, c in zip(raw, ("첫", "55", "100", "-"))}
    assert len(starts) == 1


def test_table_name(rp_text):
    """표 안 이름: 백틱을 모두 지우고 비거나 공백뿐이면 "-". 이름이 길어도 줄이지 않음."""
    name = rp_text.table_name
    assert name("가나다라마바") == "가나다라마바"
    assert name("가나다라마바사") == "가나다라마바사"  # 화면 폭 14칸이어도 줄이지 않음
    assert name("가나다라마바사아자차카타파하") == "가나다라마바사아자차카타파하"
    assert name("Alexander Hamilton-Smith") == "Alexander Hamilton-Smith"
    assert name("Alexander H.") == "Alexander H."
    assert name("가나다 Alexander 김") == "가나다 Alexander 김"  # 한글·영문 혼합
    assert name("a```b") == "ab"
    assert name("``````") == "-"
    assert name("``") == "-"
    assert name("````") == "-"
    assert name("` `") == "-"  # 지운 뒤 공백뿐
    assert name("a`b``c") == "abc"
    assert name("") == "-"
    assert rp_text._name("가나다라마바사아자차카타파하") == "가나다라마바사아자차카타파하"  # 표 밖 이름도 줄이지 않음
    assert rp_text._name("R&D<팀>") == "R&amp;D&lt;팀&gt;"  # Slack 제어 문자만 바꿈


def test_member_table_keeps_long_mixed_names_and_aligns(rp_run, ja):
    """긴 한글, 영문, 한글·영문 혼합 이름을 줄이지 않고, 칸 사이는 항상 두 칸이며, 칸 시작 위치가 모든 줄에서 같음.

    표 행은 50칸 상한에서 뺀다. 월간 표와 분기 표 모두 이름 전체가 나오고 칸이 한글 2칸 기준으로 맞는다.
    """
    korean = {"accountId": "acc-ko", "displayName": "가나다라마바사아자차카타", "accountType": "atlassian"}
    latin = {"accountId": "acc-en", "displayName": "Alexander Hamilton-Smith", "accountType": "atlassian"}
    mixed = {"accountId": "acc-mx", "displayName": "김Alex 박Hamilton 이", "accountType": "atlassian"}
    rvs = [review(ja, "2026-12-03T10:00", "pass", checks(T1="pass", R4="pass"))]
    specs = {f"INNO-{i}": ticket(who=who, comments=rvs) for i, who in enumerate([korean, latin, mixed] * 4, 1)}
    monthly, quarterly, _ = rp_run.run_report(FakeJira(specs), "2026-12", LEAD_ID, Summ())
    assert code_rows(monthly) == [
        "담당자                    첫 검수 통과  최대 반복  업데이트 없음",
        "Alexander Hamilton-Smith  100.0%(4/4)   -          0개",
        "가나다라마바사아자차카타  100.0%(4/4)   -          0개",
        "김Alex 박Hamilton 이      100.0%(4/4)   -          0개",
    ]
    assert code_rows(quarterly) == [
        "담당자                    첫 검수 통과  최대 반복  stop 사유",
        "Alexander Hamilton-Smith  100.0%(4/4)   -          100.0%(4/4)",
        "가나다라마바사아자차카타  100.0%(4/4)   -          100.0%(4/4)",
        "김Alex 박Hamilton 이      100.0%(4/4)   -          100.0%(4/4)",
    ]
    for rows in (code_rows(monthly), code_rows(quarterly)):
        assert max(disp_width(x) for x in rows) > 50  # 표 행은 50칸을 넘어도 줄이지 않음
        starts = {disp_width(x[: x.index(c)]) for x, c in zip(rows, ("첫", "100.0%", "100.0%", "100.0%"))}
        assert len(starts) == 1  # 둘째 칸이 모든 줄에서 같은 화면 폭에서 시작함


def test_member_table_never_shrinks_gap_or_name(rp_text):
    """줄이 50칸을 넘어도(세 자리 수, 매우 넓은 칸) 칸 사이는 두 칸이고 이름도 그대로임. 칸은 한글 2칸 기준으로 맞음."""
    rows = [
        ["Alexander Hamilton-Smith", "100.0%(100/100)", "99회", "100.0%(100/100)"],
        ["가나다라마바사아자", "-", "-", "-"],
    ]
    table = rp_text.member_table(["담당자", "첫 검수 통과", "최대 반복", "stop 사유"], rows)
    assert table[1:-1] == [
        "담당자                    첫 검수 통과     최대 반복  stop 사유",
        "Alexander Hamilton-Smith  100.0%(100/100)  99회       100.0%(100/100)",
        "가나다라마바사아자        -                -          -",
    ]
    assert max(disp_width(x) for x in table[1:-1]) > 50
    wide = "9" * 40  # 칸 값이 매우 넓은 경우
    table = rp_text.member_table(["담당자", "첫 검수 통과", "최대 반복"], [["가나다라마바", wide, "-"]])
    assert table[1:-1] == [
        "담당자" + " " * 8 + "첫 검수 통과" + " " * 30 + "최대 반복",
        "가나다라마바  " + wide + "  -",
    ]
    assert [disp_width(x) for x in table[1:-1]] == [65, 57]


def test_long_member_name_is_not_cut(rp_run, ja):
    """표 안 이름은 줄이지 않고 &, <, >를 바꿈. 이름이 백틱뿐이면 "-"를 적음."""
    long = {"accountId": "acc-long", "displayName": "가나다라마바사아자차카타파하", "accountType": "atlassian"}
    amp = {"accountId": "acc-amp", "displayName": "R&D<팀>", "accountType": "atlassian"}
    tick = {"accountId": "acc-tick", "displayName": "``````", "accountType": "atlassian"}
    review_ = [review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]
    specs = {f"INNO-{i}": ticket(who=w, comments=review_) for i, w in enumerate([long, amp, tick], 1)}
    for msg in rp_run.run_report(FakeJira(specs), "2026-12", LEAD_ID, Summ()):
        rows = code_rows(msg)
        assert [x.split("  ")[0].split(" ")[0] for x in rows[1:]] == [
            "-",
            "R&amp;D&lt;팀&gt;",
            "가나다라마바사아자차카타파하",
        ]
        assert "…" not in "\n".join(rows) and "```" not in "\n".join(rows)


def test_description_edit_outside_deliverables_only(rp_parse):
    """결과 산출물 구역만 바뀐 description 수정(jira-doc의 set_section)은 업데이트로 세지 않음."""
    base = "h2. 진행 배경\n배경\n\nh2. 결과 산출물\n이전 결과\n\nh2. 참고\n링크"

    def edit(when: str, old: str, new: str) -> dict:
        return {
            "created": ts(when),
            "author": LEAD,
            "items": [{"field": "description", "fromString": old, "toString": new}],
        }

    log = [
        edit("2026-12-01T10:00", base, base.replace("이전 결과", "새 결과")),  # 구역 안만 바뀜
        edit("2026-12-02T10:00", "h2. 진행 배경\n배경", "h2. 진행 배경\n배경\n\nh2. 결과 산출물\n결과"),  # 구역 추가
        edit("2026-12-03T10:00", base, base.replace("링크", "새 링크")),  # 구역 밖이 바뀜
        edit("2026-12-04T10:00", None, "h2. 진행 배경\n처음 작성"),  # 처음 작성
    ]
    assert [t.day for t in rp_parse.description_edits(log)] == [3, 4]


def test_new_ticket_statuses_and_worst_case_lines(rp_run):
    """새 ticket은 done, 진행 중(상태별 수), Backlog 줄로 나눠 적고 줄마다 50자 이내이며 진행 중 줄은 두 줄 이내."""
    statuses = ["To Do", "In Progress", "ready-to-done", "done", "Backlog"]
    five = {f"INNO-{i}": ticket(created="2026-12-10T10:00", status=st) for i, st in enumerate(statuses, 1)}
    monthly = rp_run.run_report(FakeJira(five), "2026-11", LEAD_ID, Summ())[0]  # 12월 생성: 11월 보고에는 안 나옴
    assert "    • 이번 달에 만들어진 ticket 0개" in monthly
    monthly = rp_run.run_report(FakeJira(five), "2026-12", LEAD_ID, Summ())[0]
    assert block(monthly, "    • 이번 달에 만들어진 ticket 5개", 5) == [
        "        ◦ 이번 달 done 1",
        "        ◦ 진행 중 3: To Do 1, In Progress 1, ready-to-done 1",
        "        ◦ Backlog 1",
        "    • 다음 달로 넘어갈 ticket 3개(넘어온 0, 만들어진 3)",
        "",
    ]
    assert_line_length(monthly)


def test_worst_case_lines_stay_within_50_chars(rp_fetch, rp_run, ja, monkeypatch):
    """선택 줄이 모두 나와도 월간 묶음은 줄마다 50자 이내이고, 팀원 20명이 전원 표에 나옴.

    선택 줄: 업데이트 없음 ticket 목록 줄(50자 상한에서 뺌), PR 상한, 새 ticket 하위 두 줄, 검색 상한,
    비용 기록 없음, 비용 상위 세 ticket. 담당자 이름은 한글 13자이고 표 행은 50자 상한에서 뺀다.
    """
    monkeypatch.setattr(rp_fetch, "SEARCH_LIMIT", 1)
    people = [
        {"accountId": f"acc-{i:02d}", "displayName": f"가나다라마바사아자차카{i:02d}", "accountType": "atlassian"}
        for i in range(20)
    ]
    first = [review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]
    specs = {
        f"INNO-{i + 1}": ticket(who=who, comments=first, runs=[run("2026-11-05T10:00", 1, 0.01)])
        for i, who in enumerate(people)
    }
    runs = [
        run("2026-12-02T10:00", 1, 1.0),
        run("2026-12-03T10:00", 2, 1.0),
        run("2026-12-04T10:00", 3, 1.0, verdict="failed"),
        run("2026-12-05T10:00", None, 1.0, mode="digest", verdict="digest"),
        run("2026-12-06T10:00", 4, None),
    ]
    specs |= {f"INNO-{90 + i}": ticket(who=people[i], title="가" * 30, runs=runs) for i in range(3)}
    names = ["To Do", "In Progress", "ready-to-done", "done", "Backlog", "Deleted", "QA", "Review", "Hold"]
    names += ["Blocked", "Design", "Testing"]
    specs |= {f"INNO-{100 + i}": ticket(created="2026-12-10T10:00", status=n) for i, n in enumerate(names)}
    # 업데이트 없는 기존 ticket: 진행 상태 9종
    idle = [n for n in names if n not in ("done", "Backlog", "Deleted")]
    specs |= {f"INNO-{200 + i}": ticket(created="2026-10-01T09:00", status=n) for i, n in enumerate(idle)}
    prs = [{"title": "x", "createdAt": "2026-12-01T00:00:00Z"}] * 1000
    msgs = rp_run.run_report(FakeJira(specs), "2026-12", LEAD_ID, Summ(), pr_search=lambda *a: prs)
    monthly = msgs[0]
    assert "    • PR 검색이 상한 1000건에 닿음" in monthly
    assert "    • 검색 결과 상한 1개에 닿음: 빠진 ticket 있을 수 있음" in monthly
    assert block(monthly, "    • 지난달에서 넘어온 ticket 9개", 14) == [
        "        ◦ 완료 0",
        "        ◦ 업데이트 있음 0",
        "        ◦ 업데이트 없음 9",
        *[f"            ‣ <{SITE}/browse/INNO-{200 + i}|INNO-{200 + i}> -" for i in range(9)],
        "    • PR 검색이 상한 1000건에 닿음",
        "    • 이번 달에 만들어진 ticket 12개",
    ]
    new = block(monthly, "    • 이번 달에 만들어진 ticket 12개", 6)
    assert new[0] == "        ◦ 이번 달 done 1"
    assert new[1].startswith("        ◦ 진행 중 9: ")
    assert re.search(r", 외 \d+종$", new[2]) and new[2].startswith("            ‣ ")  # 진행 중 줄은 두 줄 이내
    assert new[3] == "        ◦ Backlog 1, Deleted 1"
    assert new[4].startswith("    • 다음 달로 넘어갈 ticket 18개(넘어온 9, 만들어진 9)")
    assert "        ◦ 비용 기록 없는 실행 3건은 0 USD로 셈" in monthly
    # 비용 상위 ticket: 갈래는 아래 하위 줄에 적고 50자를 넘지 않으면 한 줄
    top = [x for x in monthly.splitlines() if x.startswith("        ◦ <") and "USD" in x]
    assert len(top) == 3
    assert block(monthly, top[0], 1) == ["            ‣ 첫 검수 1, 반려 cycle 재검수 2, 재실행·실패 1, 정리 모드 1"]
    # 팀원 20명 전원이 표에 나옴
    lines = monthly.splitlines()
    table = lines[lines.index("```") + 1 : lines.index("```", lines.index("```") + 1)]
    assert len(table) == 21
    # 표 행은 50칸 상한에서 뺌: 이름 전체(한글 13자)가 나오고 모든 행의 둘째 칸이 같은 화면 폭에서 시작함
    assert [x.split(" ")[0] for x in table[1:]] == sorted(f"가나다라마바사아자차카{i:02d}" for i in range(20))
    assert len({disp_width(x[: x.index("100.0%")]) for x in table[1:]}) == 1
    for msg in msgs:
        assert_line_length(msg)
    assert_shape(monthly, "[2026-12 jira-doc 월간 보고]", "2026-12-01–2026-12-31")


def link(key: str) -> str:
    """Slack 링크 문법의 ticket 링크."""
    return f"<{SITE}/browse/{key}|{key}>"


def test_monthly_message(rp_run, sample):
    msgs = report(rp_run, sample)
    assert len(msgs) == 3
    monthly = msgs[0]
    assert_shape(monthly, "[2026-12 jira-doc 월간 보고]", "2026-12-01–2026-12-31")
    assert monthly.splitlines()[1:] == [
        "",
        "*1. Kai 할 일*",
        "    • ready-to-done 전환 대기 1건",
        f"        ◦ {link('INNO-109')} 김담당, 대기 29영업일",  # 11-20(금) 진입
        "    • 구두 피드백 대상 1명(김담당)",  # 후보가 1명이면 이름 줄 없이 바로 적음
        f"        ◦ {link('INNO-101')} 반려 2회",
        "        ◦ 진행 배경을 작성했는가: ❌ 2회",
        "    • 지난달 피드백 대상(이담당) 개선 여부",
        "        ◦ 개조식으로 작성했는가: ❌ 2회 → 이번 달 0회 ✅",
        "",
        "*2. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)",
        "    • 이번 달 100.0%(3/3건), 최근 20건 83.3%(5/6건)",
        # 60, 120, 180, 360분. INNO-101의 담당자 전환은 뺌
        "    • Kai 확인까지 걸린 시간: 중앙값 2.5시간(4건)",
        "",
        "*3. 팀 ticket 진행*",
        "    • 지난달에서 넘어온 ticket 10개",
        "        ◦ 완료 2",  # 끝 상태가 done인 기존 ticket: INNO-101, 102. 제목은 줄이지 않고 전체를 적음
        f"            ‣ {link('INNO-101')} 김담당: PoseNet-S 경량화로 엣지 기기 실시간 추론 달성",
        f"            ‣ {link('INNO-102')} 이담당: 검색 결과 &amp; 정렬 개선",
        "        ◦ 업데이트 있음 5",
        f"            ‣ {link('INNO-103')} 박담당: 로그인 실패 버그",
        f"            ‣ {link('INNO-110')} 이담당",
        f"            ‣ {link('INNO-111')} 김담당",
        f"            ‣ {link('INNO-112')} 박담당",
        f"            ‣ {link('INNO-113')} 이담당",
        "        ◦ 업데이트 없음 3",
        f"            ‣ {link('INNO-107')} 박담당",
        f"            ‣ {link('INNO-108')} 박담당",
        f"            ‣ {link('INNO-109')} 김담당",
        "    • 이번 달에 만들어진 ticket 2개",
        "        ◦ 이번 달 done 0",
        "        ◦ 진행 중 2: To Do 1, In Progress 1",
        "    • 다음 달로 넘어갈 ticket 10개(넘어온 8, 만들어진 2)",
        "",
        "*4. 팀 검수 결과*",
        "    • 첫 검수 통과율 33.3%(1/3건) (전월 0.0%)",  # 전월(11월)의 첫 검수 comment는 INNO-106의 보류 1건
        f"    • 최대 검수 반복 3회({link('INNO-101')})",
        "    • stop 사유 기록률 50.0%(2/4건)",
        "",
        "*5. 팀원별 검수 결과*",
        "```",
        "담당자  첫 검수 통과  최대 반복  업데이트 없음",
        "김담당  0.0%(0/1)     3회        1개",
        "박담당  0.0%(0/1)     1회        2개",
        "이담당  100.0%(1/1)   1회        0개",
        "```",
        "",
        "*6. Claude 사용량*",
        "    • API 환산 금액 5.80 USD (전월 3.20 USD, +81%, 사용량 많음)",  # 전월 3.20 USD
        "    • 자동 검수 소요 시간 평균 1740초(600–2700초, 5건)",  # 20, 30, 40, 10, 45분
        "    • 비용 상위 ticket",
        f"        ◦ {link('INNO-101')} 김담당 3.00 USD",
        "            ‣ 첫 검수 1, 반려 cycle 재검수 2",
        f"        ◦ {link('INNO-102')} 이담당 1.70 USD",
        "            ‣ 첫 검수 1, 재실행·실패 1, 정리 모드 1",
        f"        ◦ {link('INNO-103')} 박담당 1.10 USD",
        "            ‣ 재실행·실패 1",
        "",
        DEF_LINE,
    ]


def test_quarterly_and_yearly_messages(rp_run, sample):
    _, quarter, year = report(rp_run, sample)
    assert_shape(quarter, "[2026 Q4 jira-doc 분기 보고]", "2026-10-01–2026-12-31", QUARTERLY)
    # 상태 변경까지 시간(분): 60, 60, 60, 120, 180, 360, 1440. INNO-108 자동 보류는 뺌
    assert quarter.splitlines()[1:] == [
        "",
        "*1. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)",
        "    • 이번 분기 83.3%(5/6건), 최근 20건 83.3%(5/6건)",
        "    • 검토 요청 비율 11.1%(1/9건)",
        "    • Kai 확인까지 걸린 시간: 중앙값 2시간(7건)",
        "",
        "*2. KR 진행*",
        "    • KR별 하위 Task",
        f"        ◦ {link('INNO-23')}: done 2개, 달성률 80.0%(4/5개)",
        f"        ◦ {link('INNO-33')}: done 2개, 달성률 66.7%(4/6개)",
        "",
        "*3. 팀 검수 결과*",
        "    • ❌ 상위 5개 검사",  # ❌ 횟수가 같으면 검사 ID 순(T2, R3, R4, T4, B3)
        "        ◦ 진행 배경을 작성했는가: ❌ 3회",
        "        ◦ 개조식으로 작성했는가: ❌ 2회",
        "        ◦ stop 사유를 comment로 남겼는가: ❌ 2회",
        "        ◦ 진행 배경을 구체적으로 작성했는가: ❌ 2회",
        "        ◦ 원인과 해결에 근거가 있는가: ❌ 1회",
        "    • 첫 검수 통과율 16.7%(1/6건)",
        f"    • 최대 검수 반복 3회({link('INNO-101')})",
        "",
        "*4. 팀원별 검수 결과*",
        "```",
        "담당자  첫 검수 통과  최대 반복  stop 사유",
        "김담당  0.0%(0/1)     3회        66.7%(2/3)",
        "박담당  0.0%(0/3)     1회        0.0%(0/1)",
        "이담당  50.0%(1/2)    2회        -",
        "```",
        "",
        "*5. Claude 사용량*",
        "    • API 환산 금액 10.70 USD (직전 기록 없음)",  # 전 분기(Q3) 실행 없음. 사용량 많음은 월간에만
        "    • 자동 검수 소요 시간 평균 1473초(360–2700초, 9건)",
        "    • 비용 상위 ticket",
        f"        ◦ {link('INNO-101')} 김담당 3.00 USD",
        "            ‣ 첫 검수 1, 반려 cycle 재검수 2",
        f"        ◦ {link('INNO-106')} 이담당 2.00 USD",
        "            ‣ 첫 검수 1, 반려 cycle 재검수 1",
        f"        ◦ {link('INNO-102')} 이담당 1.70 USD",
        "            ‣ 첫 검수 1, 재실행·실패 1, 정리 모드 1",
        "",
        DEF_LINE,
    ]
    assert_shape(year, "[2026 jira-doc 연간 보고]", "2026-01-01–2026-12-31", YEARLY)
    assert year.splitlines()[1:] == [
        "",
        "*1. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)",
        "    • 연간 83.3%(5/6건)",
        "        ◦ 분기별: Q1 -, Q2 -, Q3 -, Q4 83.3%(5/6)",
        "",
        "*2. 팀 검수 결과*",
        "    • 첫 검수 통과율 16.7%(1/6건)",
        "        ◦ 분기별: Q1 -, Q2 -, Q3 -, Q4 16.7%(1/6)",
        "    • ❌ 상위 3개의 분기별 만족률",
        "        ◦ 진행 배경을 작성했는가",
        "            ‣ Q1 -, Q2 -, Q3 -, Q4 57.1%(4/7)",
        "        ◦ 개조식으로 작성했는가",
        "            ‣ Q1 -, Q2 -, Q3 -, Q4 0.0%(0/2)",
        "        ◦ stop 사유를 comment로 남겼는가",
        "            ‣ Q1 -, Q2 -, Q3 -, Q4 50.0%(2/4)",
        "",
        "*3. 팀원별 검수 결과*",
        "```",
        "담당자  첫 검수 통과  최대 반복",
        "김담당  0.0%(0/1)     3회",
        "박담당  0.0%(0/3)     1회",
        "이담당  50.0%(1/2)    2회",
        "```",
        "",
        "*4. Claude 사용량*",
        "    • API 환산 금액 10.70 USD (직전 기록 없음)",
        "        ◦ 분기별: Q1 -, Q2 -, Q3 -, Q4 10.70",
        "    • 자동 검수 소요 시간 평균 1473초(360–2700초, 9건)",
        "    • 비용 상위 ticket",
        f"        ◦ {link('INNO-101')} 김담당 3.00 USD",
        "            ‣ 첫 검수 1, 반려 cycle 재검수 2",
        f"        ◦ {link('INNO-106')} 이담당 2.00 USD",
        "            ‣ 첫 검수 1, 반려 cycle 재검수 1",
        f"        ◦ {link('INNO-102')} 이담당 1.70 USD",
        "            ‣ 첫 검수 1, 재실행·실패 1, 정리 모드 1",
        "",
        DEF_LINE,
    ]


def test_ratio_format_and_zero_denominator(rp_text):
    """비율은 "x%(a/b건)" 꼴이고 분모가 0이면 "-"(_ratio), "기록 없음"(_pct), 표 칸은 "-"(_cell)."""
    assert rp_text._ratio(20, 21) == "95.2%(20/21건)"
    assert rp_text._ratio(0, 0) == "-"
    assert rp_text._pct(0, 0) == "기록 없음"
    assert rp_text._pct(4, 5, "개") == "80.0%(4/5개)"
    assert rp_text._cell(5, 9) == "55.6%(5/9)"
    assert rp_text._cell(0, 0) == "-"


def test_review_section_prev_month_and_stop_no_target(rp_fetch, rp_message, ja):
    """첫 검수 통과율에 전월 값을 붙임. 전월 분모가 0이면 "(전월 기록 없음)", stop 사유 분모가 0이면 "대상 없음"."""
    specs = {
        "INNO-1": ticket(who=KIM, comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass", R4="n/a"))]),
        "INNO-2": ticket(who=KIM, comments=[review(ja, "2026-11-03T10:00", "fix", checks(T1="fail"))]),
        "INNO-3": ticket(who=LEE, comments=[review(ja, "2026-11-05T10:00", "pass", checks(T1="pass"))]),
        "INNO-4": ticket(who=LEE, comments=[review(ja, "2026-11-06T10:00", "pass", checks(T1="pass"))]),
    }
    r = rp_message.Report(load(rp_fetch, specs), "2026-12", LEAD_ID)
    assert r.review_section(r.cur, with_prev=True)[2] == [
        "• 첫 검수 통과율 100.0%(1/1건) (전월 66.7%)",  # 11월 첫 검수 3건 중 통과 2건
        "• 최대 검수 반복 -",
        "• stop 사유 기록률 대상 없음",
    ]
    r = rp_message.Report(load(rp_fetch, specs), "2026-10", LEAD_ID)
    assert r.review_section(r.cur, with_prev=True)[2][0] == "• 첫 검수 통과율 - (전월 기록 없음)"
    r = rp_message.Report(
        load(
            rp_fetch, {"INNO-1": ticket(who=KIM, comments=[review(ja, "2026-12-03T10:00", "fix", checks(R4="fail"))])}
        ),
        "2026-12",
        LEAD_ID,
    )
    assert r.review_section(r.cur)[2][2] == "• stop 사유 기록률 0.0%(0/1건)"


def test_todo_section_links_candidates_and_check_names(rp_fetch, rp_message, ja):
    """할 일 절: ready-to-done ticket(대기일 큰 순, site 있음/없음), 후보 줄(2명 이상), 검사 ID 이름, 지난달 개선 여부."""
    rtd, ip = "ready-to-done", "In Progress"

    def waiting(day: int) -> dict:
        return ticket(
            who=KIM,
            created="2026-11-01T09:00",
            status=rtd,
            changelog=[change(f"2026-12-{day:02d}T09:00", ip, rtd, KIM)],
        )

    def fail_ticket(who: dict, month_: str, **rows: str) -> dict:
        return ticket(who=who, comments=[review(ja, f"2026-{month_}-03T10:00", "fix", checks(**rows))])

    specs = {
        "INNO-5": waiting(24),  # 5영업일
        "INNO-6": waiting(14),  # 13영업일
        "INNO-30": waiting(24),  # INNO-5와 같은 대기일: 짧은 키가 앞섬
        "INNO-7": fail_ticket(LEE, "12", T6="fail", T8="fail", R4="fail"),
        "INNO-8": fail_ticket(LEE, "12", T6="fail", T8="fail", R4="fail"),
        "INNO-9": fail_ticket(PARK, "12", T2="fail"),
        "INNO-10": fail_ticket(PARK, "12", T2="fail"),
        "INNO-11": fail_ticket(KIM, "11", T2="fail"),
        "INNO-12": fail_ticket(KIM, "11", T2="fail"),
    }
    tickets = load(rp_fetch, specs)
    for site, head in ((SITE, lambda k: link(k)), ("", lambda k: k)):
        r = rp_message.Report(tickets, "2026-12", LEAD_ID, site=site, lead_name="Kai")
        lines = r.monthly_message().splitlines()
        todo = lines[
            lines.index("*1. Kai 할 일*") : lines.index("*2. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)") - 1
        ]
        assert todo == [
            "*1. Kai 할 일*",
            "    • ready-to-done 전환 대기 3건",
            f"        ◦ {head('INNO-6')} 김담당, 대기 13영업일",
            f"        ◦ {head('INNO-5')} 김담당, 대기 5영업일",
            f"        ◦ {head('INNO-30')} 김담당, 대기 5영업일",
            "    • 구두 피드백 대상 2명(박담당, 이담당)",
            "        ◦ 박담당",  # 조건 A가 없으면 이름만 적음
            "            ‣ 진행 배경을 작성했는가: ❌ 2회",
            "        ◦ 이담당",
            "            ‣ stop 사유를 comment로 남겼는가: ❌ 2회",
            "            ‣ 진행 중 결과와 판단을 comment로 남겼는가: ❌ 2회",
            "            ‣ 미달성·초과 달성 항목에 사유가 있는가: ❌ 2회",
            "    • 지난달 피드백 대상(김담당) 개선 여부",
            "        ◦ 진행 배경을 작성했는가: ❌ 2회 → -(이번 달 검수 없음)",  # 12월 검수 comment가 없음
        ]


def test_wrap_and_capped_wrap(rp_text):
    assert rp_text._wrap("갈래: ", ["a" * 20, "b" * 20, "c" * 20]) == ["갈래: " + "a" * 20 + ", " + "b" * 20, "c" * 20]
    assert rp_text._wrap("갈래: ", []) == []
    assert rp_text._capped_wrap(["a" * 20, "b" * 20, "c" * 20], 1, "앞: ") == ["앞: " + "a" * 20 + ", 외 2종"]
    assert rp_text._capped_wrap([], 2, "앞: ") == []
    assert rp_text._capped_wrap(["a" * 20, "b" * 20, "c" * 20], 1, "앞: ", unit="개") == [
        "앞: " + "a" * 20 + ", 외 2개"
    ]
    # 구분자를 바꿀 수 있고, Slack 링크 문법(`<url|`과 `>`)은 글자 수에 넣지 않음
    link_ = "<https://example.atlassian.net/browse/INNO-1|INNO-1> "
    assert rp_text._wrap(link_, ["a" * 20, "b" * 20], sep=" · ") == [link_ + "a" * 20 + " · " + "b" * 20]
    assert rp_text._vlen(link_) == len("INNO-1 ")


def test_seconds(rp_text):
    """자동 검수 소요 시간(평균, 최소, 최대 초, 건수)."""
    assert rp_text._seconds([2, 6.5, 15]) == "평균 470초(120–900초, 3건)"
    assert rp_text._seconds([0.25]) == "평균 15초(15–15초, 1건)"
    assert rp_text._seconds([]) == "-"


def test_claude_cost_change_and_high_mark(rp_fetch, rp_message):
    """API 환산 금액의 전월 금액과 직전 기간 대비 %(+, -, 0), 직전 기록 없음. 사용량 많음 표시는 월간 묶음에만 붙음."""

    def rep(prev: float, cur: float):
        runs = [run("2026-11-10T10:00", 1, prev)] if prev else []
        return rp_message.Report(
            load(rp_fetch, {"INNO-1": ticket(runs=[*runs, run("2026-12-10T10:00", 2, cur)])}), "2026-12", ""
        )

    def cost_lines(r, monthly: bool = True) -> list[str]:
        return r.claude_section(r.cur, r.prev, "전월", monthly=monthly)[2][:2]

    assert cost_lines(rep(2.0, 3.62))[0] == "• API 환산 금액 3.62 USD (전월 2.00 USD, +81%)"
    assert cost_lines(rep(2.0, 1.76))[0] == "• API 환산 금액 1.76 USD (전월 2.00 USD, -12%)"
    assert cost_lines(rep(2.0, 2.0))[0] == "• API 환산 금액 2.00 USD (전월 2.00 USD, +0%)"
    assert cost_lines(rep(0.0, 1.0))[0] == "• API 환산 금액 1.00 USD (직전 기록 없음)"
    r = rep(2.0, 3.62)
    r.high = (True, "해당함", [])
    assert cost_lines(r)[0] == "• API 환산 금액 3.62 USD (전월 2.00 USD, +81%, 사용량 많음)"
    assert cost_lines(r, monthly=False)[0] == "• API 환산 금액 3.62 USD (전월 2.00 USD, +81%)"
    r.high = (None, "판정 불가", [])
    assert cost_lines(r)[0] == "• API 환산 금액 3.62 USD (전월 2.00 USD, +81%)"
    # 한 줄이 50자를 넘으면 사용량 많음을 하위 줄로 나눔
    big = rep(1000.0, 2000.0)
    big.high = (True, "해당함", [])
    assert cost_lines(big) == ["• API 환산 금액 2000.00 USD (전월 1000.00 USD, +100%)", "    ◦ 사용량 많음"]


def test_quarterly_and_yearly_compare_previous_period(rp_fetch, rp_message):
    """분기 묶음은 전 분기, 연간 묶음은 전년과 비교하고 연간 묶음은 분기별 줄을 둠."""
    runs = [run("2025-06-01T10:00", 1, 1.0), run("2026-09-01T10:00", 2, 2.0), run("2026-12-01T10:00", 3, 3.0)]
    r = rp_message.Report(load(rp_fetch, {"INNO-1": ticket(runs=runs)}), "2026-12", LEAD_ID)
    quarter, year = r.quarterly_message(), r.yearly_message()
    assert "    • API 환산 금액 3.00 USD (전 분기 2.00 USD, +50%)" in quarter.splitlines()
    assert block(year, "*4. Claude 사용량*", 2) == [
        "    • API 환산 금액 5.00 USD (전년 1.00 USD, +400%)",
        "        ◦ 분기별: Q1 -, Q2 -, Q3 2.00, Q4 3.00",
    ]


def test_top_ticket_lines(rp_period, rp_fetch, rp_text):
    """비용 상위 ticket: 비용 합 순, 같은 비용이면 키 순, 0회 갈래 뺌, 링크(site 있음/없음), 갈래는 하위 줄에 적고 50자를 넘으면 감쌈."""
    sp = month(rp_period, "2026-12")
    tickets = load(
        rp_fetch,
        {
            "INNO-10": ticket(  # 1.00 USD(비용 없는 실행은 0)
                who=KIM, title="가" * 25, runs=[run("2026-12-01T10:00", 1, 1.0), run("2026-12-02T10:00", 2, None)]
            ),
            "INNO-9": ticket(  # 담당자 없음. 11월 실행은 뺌
                itype="Bug", title="짧은 제목", runs=[run("2026-11-30T10:00", 2, 9.0), run("2026-12-01T10:00", 1, 0.5)]
            ),
            "INNO-11": ticket(who=LEE, title="나" * 20, runs=[run("2026-12-03T10:00", 1, 0.5)]),  # 같은 비용: 키 순
            "INNO-2": ticket(who=PARK, title="x", runs=[run("2026-12-03T10:00", 1, 0.1)]),  # 4위: 빠짐
            "INNO-3": ticket(who=PARK, runs=[run("2026-11-03T10:00", 1, 5.0)]),  # 기간 안 실행 없음
        },
    )
    assert rp_text.top_ticket_lines(tickets, sp, SITE) == [
        "• 비용 상위 ticket",
        f"    ◦ {link('INNO-10')} 김담당 1.00 USD",
        "        ‣ 첫 검수 1, 반려 cycle 재검수 1",
        f"    ◦ {link('INNO-9')} - 0.50 USD",
        "        ‣ 첫 검수 1",
        f"    ◦ {link('INNO-11')} 이담당 0.50 USD",
        "        ‣ 첫 검수 1",
    ]
    assert rp_text.top_ticket_lines(tickets, sp)[1:2] == [
        "    ◦ INNO-10 김담당 1.00 USD"
    ]  # site가 없으면 링크 없이 키만
    # 갈래 줄이 50자를 넘으면 "외 n종"으로 줄이지 않고 다음 하위 줄로 감쌈(갈래마다 1000회)
    many = [run(f"2026-12-01T09:{i % 60:02d}", None, 0.001) for i in range(1000)]  # 첫 검수(requestNo 없음)
    many += [run(f"2026-12-01T10:{i % 60:02d}", 2 + i, 0.001) for i in range(1000)]  # 반려 cycle 재검수
    many += [run(f"2026-12-02T10:{i % 60:02d}", 1, 0.001, verdict="failed") for i in range(1000)]  # 재실행·실패
    many += [run(f"2026-12-03T10:{i % 60:02d}", None, 0.001, mode="digest", verdict="digest") for i in range(1000)]
    lines = rp_text.top_ticket_lines(load(rp_fetch, {"INNO-1": ticket(runs=many)}), sp, SITE)
    assert lines[1:] == [
        f"    ◦ {link('INNO-1')} - 4.00 USD",
        "        ‣ 첫 검수 1000, 반려 cycle 재검수 1000, 재실행·실패 1000",
        "        ‣ 정리 모드 1000",
    ]
    assert_line_length("\n".join(lines))
    assert rp_text.top_ticket_lines(tickets, month(rp_period, "2026-10"), SITE) == ["• 비용 상위 ticket: -"]


def test_summary_extra_has_team_totals_only(rp_run, sample):
    summ = Summ()
    body = "\n".join(report(rp_run, sample, summ=summ))
    extra = "\n".join(summ.extra)
    assert "김담당" in body and "이담당" in body
    for person in (KIM, LEE, PARK):
        assert person["displayName"] not in extra
        assert person["accountId"] not in extra
    assert "후보(" not in extra
    assert "구두 피드백 대상 후보는 팀장 채널 메시지에만 적음" in extra
    assert "- Claude 사용량: 실행 7건, API 환산 비용 5.80 USD" in extra
    assert "- 기존 ticket: 10개(업데이트 7개, 그중 done 전환 2개)" in extra
    assert "- 업데이트 없는 기존 ticket: 3개(In Progress 2, ready-to-done 1)" in extra
    assert "- 자동 검수 소요 시간: 평균 1740초(600–2700초, 5건)" in extra
    assert "- 사용량 많음 판정: 해당함(이번 달 5.80 USD ≥ 전월 × 1.5(4.80 USD); 전월 검수 실행 10건 ≥ 10건)" in extra
    # 비용 상위 ticket(ticket 키, 담당자)은 Slack 본문에만 적음
    assert "비용 상위 ticket" in body and "비용 상위 ticket" not in extra
    assert "INNO-102" not in extra
    assert "- 최대 검수 반복 횟수: 3회(INNO-101)" in extra
    assert "- Claude 토큰: input 700, output 350, cache 쓰기 70, cache 읽기 7,000" in extra
    assert "- 분기 판정 일치율: 83.3%(5/6건)" in extra


def test_search_fields_replace_issue_calls(rp_run, sample):
    """ticket 필드는 검색 결과로 받고 ticket마다 Jira.issue를 부르지 않음(FakeJira에 issue 없음)."""
    fake = FakeJira(sample)
    rp_run.run_report(fake, "2026-12", LEAD_ID, Summ())
    want = {"assignee", "parent", "issuetype", "description", "status", "summary", "created"}
    assert set(fake.searches[0][1]) >= want


def test_sample_body(rp_run, sample):
    """샘플 메시지(월 2026-12). `pytest -s`로 실행하면 출력됨."""
    msgs = report(rp_run, sample)
    body = "\n\n".join(msgs)
    print(body)
    assert "~" not in body
    assert "<@" not in body  # Slack 멘션 없음
    for msg in msgs:
        assert_line_length(msg)


def test_lead_name_in_section_titles_from_env(rp_run, sample, monkeypatch):
    """팀장 이름은 환경 변수 JIRA_LEAD_NAME을 쓰고, 이름이 없거나 공백뿐이면 "팀장"이다.

    월간 묶음은 "1. {이름} 할 일" 절 제목과 판정 일치율 절의 설명에, 분기, 연간 묶음은 판정 일치율 절의 설명에 이름이 나온다.
    """
    named = report(rp_run, sample)
    assert len(named) == 3
    assert "*1. Kai 할 일*" in named[0].splitlines()
    for msg in named:
        assert "*{n}. 판정 일치율* (CI agent 검수 결과와 Kai 전환 비교)".format(n=2 if msg is named[0] else 1) in msg
    monkeypatch.setenv("JIRA_LEAD_NAME", " Liam ")
    liam = rp_run.run_report(FakeJira(sample, SUBTASKS), "2026-12", LEAD_ID, Summ())
    assert "*1. Liam 할 일*" in liam[0].splitlines()
    for msg in liam:
        assert "Liam 전환 비교" in msg
        assert "Kai" not in msg
    monkeypatch.setenv("JIRA_LEAD_NAME", "   ")
    blank = rp_run.run_report(FakeJira(sample, SUBTASKS), "2026-12", LEAD_ID, Summ())
    monkeypatch.delenv("JIRA_LEAD_NAME")
    unset = rp_run.run_report(FakeJira(sample, SUBTASKS), "2026-12", LEAD_ID, Summ())
    assert blank == unset
    assert "*1. 팀장 할 일*" in unset[0].splitlines()
    assert "    • 팀장 확인까지 걸린 시간: 중앙값 2.5시간(4건)" in unset[0].splitlines()
    assert_shape(
        blank[0],
        "[2026-12 jira-doc 월간 보고]",
        "2026-12-01–2026-12-31",
        ["팀장 할 일", *MONTHLY[1:]],
    )


def test_report_messages_have_no_removed_wording(rp_run, sample):
    """바꾸기 전 절 이름, 비율 꼴, 토큰 줄이 메시지에 남지 않는다. 토큰 줄은 Summary 탭에만 남는다."""
    summ = Summ()
    messages = "\n".join(report(rp_run, sample, summ=summ))
    for old in ("검토 항목", "팀 전체", "팀원별 *", "Top3", "토큰:", "외 4명", "순서:", "건, "):
        assert old not in messages
    assert not re.search(r"\d+/\d+건, \d", messages)
    assert "- Claude 토큰:" in "\n".join(summ.extra)
    summary = "\n".join(summ.extra)
    for old in ("(지시·기록 저장)", "(저장분 재사용)", "(API 환산 금액 순)"):
        assert old not in messages + summary
    for new in ("ready-to-done 전환 대기", "Kai 확인까지 걸린 시간"):
        assert new in messages
    for new in ("ready-to-done ticket", "request 전환 뒤 상태 변경까지"):
        assert new in summary


def test_cont_and_item_cont(rp_text):
    """감싼 줄: _cont는 첫 줄을 depth 단계, 이어지는 줄을 한 단계 더 들여 쓰고, _item_cont는 "• "와 ◦로 적는다."""
    assert rp_text._cont(["a", "b", "c"]) == ["    ◦ a", "        ‣ b", "        ‣ c"]
    assert rp_text._cont(["a", "b"], 2) == ["        ‣ a", "            ‣ b"]
    assert rp_text._cont([]) == []
    assert rp_text._item_cont(["a", "b", "c"]) == ["• a", "    ◦ b", "    ◦ c"]


def test_assemble_note_moves_below_title_when_long(rp_fetch, rp_message):
    """절 제목 뒤 설명이 붙어 50자를 넘으면 설명을 제목 아래 첫 단계 줄로 옮김."""
    r = rp_message.Report([], "2026-12", LEAD_ID)
    sp = r.cur
    short = r.assemble("[t]", sp, [("판정 일치율", "(설명)", ["• x"])]).splitlines()
    assert short[2:4] == ["*1. 판정 일치율* (설명)", "    • x"]
    note = "(" + "가" * 40 + ")"
    long = r.assemble("[t]", sp, [("판정 일치율", note, ["• x"])]).splitlines()
    assert long[2:5] == ["*1. 판정 일치율*", f"    • {note}", "    • x"]


def test_agreement_lines_split_when_long(rp_fetch, rp_message):
    """기간 값과 최근 20건 값이 한 줄에 50자를 넘으면 두 줄로 나눔."""
    r = rp_message.Report([], "2026-12", LEAD_ID)
    small = {"match": 20, "judged": 21, "recent_match": 19, "recent_n": 20}
    assert r.agreement_lines("이번 달", small) == ["• 이번 달 95.2%(20/21건), 최근 20건 95.0%(19/20건)"]
    big = {"match": 10000, "judged": 10000, "recent_match": 10000, "recent_n": 10000}
    assert r.agreement_lines("이번 달", big) == [
        "• 이번 달 100.0%(10000/10000건)",
        "• 최근 20건 100.0%(10000/10000건)",
    ]


def test_progress_section_wraps_long_counts(rp_model, rp_message, monkeypatch):
    """큰 수여도 묶음 머리 줄은 "완료 n" 꼴로 수만 적고, "다음 달로 넘어갈 ticket" 줄은 50자를 넘으면 값을 ", "로
    이어 감싸 이어지는 줄을 한 단계 더 들여 쓴다. 닫는 괄호도 50자 안에 넣는다. ticket 목록은 Overview에 없으면 적지 않는다."""
    ov = rp_model.Overview(
        existing=2000000,
        existing_done=1000,
        existing_closed=rp_model.Counter({"Backlog": 5, "Deleted": 1}),
        updated_open=10000000,
        idle=rp_model.Counter({"To Do": 999000000}),
        new=rp_model.Counter({"To Do": 4}),
        new_done=0,
        new_open=rp_model.Counter({"To Do": 4}),
        reopened=3,
    )
    monkeypatch.setattr(rp_message, "ticket_overview", lambda *a: ov)
    r = rp_message.Report([], "2026-12", LEAD_ID)
    assert r.progress_section(r.cur)[2] == [
        "• 지난달에서 넘어온 ticket 2000000개",
        "    ◦ 완료 1000",
        "    ◦ 업데이트 있음 10000000",
        "    ◦ 업데이트 없음 999000000",
        "    ◦ Backlog·Deleted 6",
        "• 이번 달에 만들어진 ticket 4개",
        "    ◦ 이번 달 done 0",
        "    ◦ 진행 중 4: To Do 4",
        "• 다음 달로 넘어갈 ticket 1009000007개(넘어온 1009000000",
        "    ◦ 만들어진 4, 다시 열린 3)",
    ]


def test_todo_section_wraps_rejections_cuts_check_names_and_wraps_follow(
    rp_fetch, rp_message, rp_text, ja, monkeypatch
):
    """구두 피드백 후보: 조건 A ticket이 여러 개이면 "외 n개"로 줄임, 검사 이름은 50자를 넘어도 전체를 적음.

    머리 줄 이름 목록이 50자를 넘으면 뒤 이름을 "외 n명"으로 줄이고 사람별 줄은 모두 적음. 지난달 개선 여부 항목이
    50자를 넘으면 감쌈. 후보가 0명이면 "구두 피드백 대상 0명"만 적음.
    """
    log = [
        change("2026-12-01T10:00", "ready-to-done", "In Progress"),
        change("2026-12-02T10:00", "ready-to-done", "In Progress"),
    ]
    specs = {f"INNO-{i}": ticket(who=KIM, changelog=log) for i in (101, 102, 103, 104)}
    r = rp_message.Report(load(rp_fetch, specs), "2026-12", LEAD_ID)
    follow = [
        (
            "담당자00",
            [
                ("진행 배경을 작성했는가: ❌ 2회", "이번 달 0회 ✅", True),
                ("INNO-120 반려 2회, INNO-121 반려 3회", "이번 달 반려 2회 이상 ticket 없음 ✅", False),
                ("가" * 60 + ": ❌ 2회", "이번 달 1회 ❌", True),  # 검사 이름이 길어도 감싸지 않음
            ],
        )
    ]
    todo = r.todo_section(r.cur, follow)[2]
    assert todo == [
        "• ready-to-done 전환 대기 0건",
        "• 구두 피드백 대상 1명(김담당)",
        "    ◦ INNO-101 반려 2회, INNO-102 반려 2회, 외 2개",  # 반려 ticket 줄은 한 줄이고 50자를 넘으면 "외 n개"
        "• 지난달 피드백 대상(담당자00) 개선 여부",
        "    ◦ 진행 배경을 작성했는가: ❌ 2회 → 이번 달 0회 ✅",
        "    ◦ INNO-120 반려 2회, INNO-121 반려 3회",  # 항목이 50자를 넘으면 감싸고 이어지는 줄은 한 단계 더 들여 씀
        "        ‣ → 이번 달 반려 2회 이상 ticket 없음 ✅",
        "    ◦ " + "가" * 60 + ": ❌ 2회 → 이번 달 1회 ❌",
    ]
    assert_line_length("\n".join(todo))  # 검사 이름 줄은 50자 상한에서 뺌
    # 이름 목록이 50자를 넘으면 한 줄에 적고 뒤 이름을 "외 n명"으로 줄임. 닫는 괄호까지 50자 이내
    names = [f"담당자{i:02d}" for i in range(9)]
    people = [{"accountId": f"acc-{i}", "displayName": n, "accountType": "atlassian"} for i, n in enumerate(names)]
    many = {f"INNO-{i}": ticket(who=who, changelog=log) for i, who in enumerate(people, 1)}
    r = rp_message.Report(load(rp_fetch, many), "2026-12", LEAD_ID)
    lines = r.todo_section(r.cur, [])[2]
    assert (
        lines[1:4]
        == [
            "• 구두 피드백 대상 9명(담당자00, 담당자01, 담당자02, 담당자03, 외 5명)",  # 닫는 괄호까지 46자(담당자04까지 적으면 53자)
            "    ◦ 담당자00: INNO-1 반려 2회",
            "    ◦ 담당자01: INNO-2 반려 2회",
        ]
    )
    assert [x for x in lines if x.startswith("    ◦ 담당자")] == [
        f"    ◦ {n}: INNO-{i} 반려 2회" for i, n in enumerate(names, 1)
    ]
    assert_line_length("\n".join(lines))
    # 검사 이름이 50자를 넘어도 줄이거나 감싸지 않고 전체를 적음(50자 상한에서 뺀 줄)
    monkeypatch.setitem(rp_text.CHECK_NAMES, "T2", "가" * 60)
    monkeypatch.setitem(rp_text.CHECK_NAMES, "T4", "")  # 이름이 없으면 검사 ID를 그대로 적음
    fails = {
        f"INNO-{i}": ticket(who=LEE, comments=[review(ja, "2026-12-03T10:00", "fix", checks(T2="fail", T4="fail"))])
        for i in (1, 2)
    }
    r = rp_message.Report(load(rp_fetch, fails), "2026-12", LEAD_ID)
    assert r.todo_section(r.cur, [])[2][1:] == [
        "• 구두 피드백 대상 1명(이담당)",
        "    ◦ " + "가" * 60 + ": ❌ 2회",
        "    ◦ T4: ❌ 2회",
        "• 지난달 피드백 대상 없음",
    ]
    empty = rp_message.Report([], "2026-12", LEAD_ID)
    assert empty.todo_section(empty.cur, [])[2][1:] == [
        "• 구두 피드백 대상 0명",
        "• 지난달 피드백 대상 없음",
    ]


def progress_specs() -> dict[str, dict]:
    """2026-12 팀 ticket 진행의 경계 경우 모음. 기대 값은 test_progress_end_state_and_carry에 있다."""
    old = "2026-11-01T09:00"
    return {
        "E1": ticket(created=old, status="Done", changelog=[change("2026-12-05T10:00", "In Progress", "Done")]),
        "E2": ticket(created=old, status="In Progress", comments=[human("2026-12-03T10:00")]),
        "E3": ticket(created=old, status="To Do"),
        "E4": ticket(created=old, status="Backlog", changelog=[change("2026-12-10T10:00", "In Progress", "Backlog")]),
        "E5": ticket(  # 12월에 done 뒤 다시 진행: 전환 이력으로는 done 전환이고 끝 상태는 In Progress
            created=old,
            status="In Progress",
            changelog=[
                change("2026-12-05T10:00", "In Progress", "Done"),
                change("2026-12-20T10:00", "Done", "In Progress"),
            ],
        ),
        "E6": ticket(  # 월초에 진행 상태였다가 12월에 Deleted: 기존 ticket이고 끝 상태는 Deleted
            created=old, status="Deleted", changelog=[change("2026-12-12T10:00", "In Progress", "Deleted")]
        ),
        "E7": ticket(status="In Progress"),  # 만든 시각이 없는 진행 상태 ticket: 기존 ticket으로 센다
        "N1": ticket(
            created="2026-12-03T09:00",
            status="Done",
            changelog=[change("2026-12-04T10:00", "In Progress", "Done")],
        ),
        "N2": ticket(created="2026-12-04T09:00", status="In Progress"),
        "N3": ticket(
            created="2026-12-05T09:00",
            status="Backlog",
            changelog=[change("2026-12-06T10:00", "To Do", "Backlog")],
        ),
        "N4": ticket(  # 지금 상태는 done이지만 done 전환은 2027-01(대상 기간 뒤)
            created="2026-12-06T09:00",
            status="Done",
            changelog=[change("2027-01-05T10:00", "In Progress", "Done")],
        ),
        "R1": ticket(  # 월초에 Backlog였다가 12월에 다시 진행: 기존 ticket이 아니고 새 ticket도 아님
            created="2026-10-01T09:00",
            status="In Progress",
            changelog=[
                change("2026-10-20T10:00", "In Progress", "Backlog"),
                change("2026-12-15T10:00", "Backlog", "In Progress"),
            ],
        ),
        "D1": ticket(
            created="2026-10-01T09:00", status="Done", changelog=[change("2026-10-20T10:00", "In Progress", "Done")]
        ),
        "F1": ticket(created="2027-01-02T09:00", status="To Do"),  # 대상 기간 뒤에 만듦
    }


def test_progress_end_state_and_carry(rp_period, rp_fetch, rp_metrics, rp_message, rp_time):
    """팀 ticket 진행의 상태는 대상 기간 끝 기준이고, 다음 달로 넘어갈 ticket 수는 다음 달 기존 ticket 수와 같음."""
    tickets = load(rp_fetch, progress_specs())
    sp = month(rp_period, "2026-12")
    ov = rp_metrics.ticket_overview(tickets, sp, sp[0])
    # E5는 done 전환이 있지만 끝 상태는 done이 아님
    assert (ov.existing, ov.existing_done, ov.updated_done) == (7, 1, 2)
    # 업데이트 없는 ticket: E3(To Do), E7(만든 시각 없음). 끝 상태가 Backlog, Deleted인 ticket: E4, E6
    assert (ov.updated_open, ov.idle_total, dict(ov.existing_closed)) == (2, 2, {"Backlog": 1, "Deleted": 1})
    assert (ov.new_total, ov.new_done, dict(ov.new_open), dict(ov.new_closed)) == (
        4,
        1,
        {"In Progress": 2},
        {"Backlog": 1},
    )
    assert dict(ov.new) == {"done": 1, "In Progress": 2, "Backlog": 1}  # N4는 끝 상태 In Progress(지금 상태는 done)
    assert ov.reopened == 1
    # 넘어온 + 만들어진 + 다시 열린 - done - Backlog/Deleted = 다음 달로 넘어갈 ticket
    done, closed = ov.existing_done + ov.new_done, sum(ov.existing_closed.values()) + sum(ov.new_closed.values())
    assert ov.existing + ov.new_total + ov.reopened - done - closed == ov.carry == 7
    # 다음 달 보고의 기존 ticket과 같음
    nxt = month(rp_period, "2027-01")
    assert rp_metrics.ticket_overview(tickets, nxt, nxt[0]).existing == ov.carry
    r = rp_message.Report(tickets, "2026-12", LEAD_ID)
    assert r.progress_section(r.cur)[2] == [
        "• 지난달에서 넘어온 ticket 7개",
        "    ◦ 완료 1",
        "        ‣ E1 -",
        "    ◦ 업데이트 있음 2",
        "        ‣ E2 -",
        "        ‣ E5 -",
        "    ◦ 업데이트 없음 2",
        "        ‣ E3 -",
        "        ‣ E7 -",
        "    ◦ Backlog·Deleted 2",
        "        ‣ E4 -",
        "        ‣ E6 -",
        "• 이번 달에 만들어진 ticket 4개",
        "    ◦ 이번 달 done 1",
        "    ◦ 진행 중 2: In Progress 2",
        "    ◦ Backlog 1",
        "• 다음 달로 넘어갈 ticket 7개(넘어온 4, 만들어진 2, 다시 열린 1)",
    ]
    # 다시 열린 ticket이 없으면 값은 "넘어온 + 만들어진 - done - Backlog" 그대로
    plain = load(rp_fetch, {k: v for k, v in progress_specs().items() if k != "R1"})
    r = rp_message.Report(plain, "2026-12", LEAD_ID)
    assert r.progress_section(r.cur)[2][-1] == "• 다음 달로 넘어갈 ticket 6개(넘어온 4, 만들어진 2)"
    assert rp_metrics.ticket_overview(plain, nxt, nxt[0]).existing == 6


def test_progress_section_does_not_depend_on_run_time(rp_fetch, rp_message, rp_time):
    """실행 시각(now)이 달라도 팀 ticket 진행의 값은 같음(상태는 대상 기간 끝 기준)."""
    tickets = load(rp_fetch, progress_specs())
    dt = rp_message.dt
    early = rp_message.Report(tickets, "2026-12", LEAD_ID, now=dt.datetime(2026, 12, 10, 12, tzinfo=rp_time.KST))
    late = rp_message.Report(tickets, "2026-12", LEAD_ID, now=dt.datetime(2027, 3, 1, 9, tzinfo=rp_time.KST))
    assert early.progress_section(early.cur) == late.progress_section(late.cur)


def test_indentation_and_separators(rp_run, sample):
    """절 제목 아래 줄은 SLACK_INDENT 한 단계 더 들여 쓰고, code block과 빈 줄, 제목 줄, 끝 줄은 들여 쓰지 않음.

    메시지에 " · " 구분자가 없음.
    """
    for msg in report(rp_run, sample):
        lines = msg.splitlines()
        in_code = False
        for line in lines:
            if line == "```":
                in_code = not in_code
            elif in_code or not line or line.startswith(("*", "지표 정의")):
                assert not line.startswith(" "), line
            else:
                assert line.startswith("    ") and line[4] in "•◦‣ ", line
        assert " · " not in msg


def test_capped_paren(rp_text):
    """한 줄에 다 들어가면 그대로, 50자를 넘으면 뒤 값부터 "외 n명"으로 줄이고 닫는 괄호까지 50자 이내."""
    assert rp_text._capped_paren("대상 3명(", ["가", "나", "다"]) == "대상 3명(가, 나, 다)"
    names = [f"담당자{i:02d}" for i in range(9)]
    line = rp_text._capped_paren("구두 피드백 대상 9명(", names)
    assert line == "구두 피드백 대상 9명(담당자00, 담당자01, 담당자02, 담당자03, 외 5명)"
    assert len(line) == 46
    # 값 하나만 들어가는 경우
    assert rp_text._capped_paren("가" * 30 + "(", ["나" * 10, "다" * 10]) == "가" * 30 + "(" + "나" * 10 + ", 외 1명)"
    # 첫 값만 적어도 50자를 넘으면 첫 값은 줄이지 않고 적고 나머지만 "외 n명"으로 줄임(이름이 사라지지 않게)
    assert rp_text._capped_paren("가" * 40 + "(", ["나" * 10, "다" * 10]) == "가" * 40 + "(" + "나" * 10 + ", 외 1명)"
    assert rp_text._capped_paren("가" * 40 + "(", ["나" * 30]) == "가" * 40 + "(" + "나" * 30 + ")"


def test_ticket_list_lines(rp_fetch, rp_text):
    """넘어온 ticket 목록: 키 순(짧은 키 먼저), 담당자 없으면 "-", 긴 제목은 자르지 않고 한 줄, 제목의 &, <, > 바꿈."""
    long = "가" * 80
    specs = {
        "INNO-10": ticket(who=KIM, title=long),
        "INNO-9": ticket(title="제목 & <b> 확인"),  # 담당자 없음
        "INNO-100": ticket(who=LEE),  # 제목 없음
    }
    tickets = load(rp_fetch, specs)
    lines = rp_text.ticket_list_lines(tickets, SITE)
    assert lines == [
        f"        ‣ {link('INNO-9')} -: 제목 &amp; &lt;b&gt; 확인",
        f"        ‣ {link('INNO-10')} 김담당: {long}",
        f"        ‣ {link('INNO-100')} 이담당",
    ]
    assert len(visible(lines[1])) > 50 and is_free_line(lines[1])  # 50자를 넘어도 줄이거나 감싸지 않음
    assert rp_text.ticket_list_lines(tickets, "") == [  # site가 비면 키만 적음
        "        ‣ INNO-9 -: 제목 &amp; &lt;b&gt; 확인",
        f"        ‣ INNO-10 김담당: {long}",
        "        ‣ INNO-100 이담당",
    ]
    assert rp_text.ticket_list_lines([], SITE) == []


def test_progress_section_omits_empty_closed_group_only(rp_period, rp_fetch, rp_message):
    """Backlog·Deleted 묶음은 0개이면 묶음째 생략하고, 완료·업데이트 있음·업데이트 없음은 0개여도 머리 줄을 적음."""
    tickets = load(rp_fetch, {"INNO-1": ticket(created="2026-10-01T09:00", status="To Do", title="할 일")})
    lines = rp_message.Report(tickets, "2026-12", LEAD_ID).progress_section(month(rp_period, "2026-12"))[2]
    assert lines[:6] == [
        "• 지난달에서 넘어온 ticket 1개",
        "    ◦ 완료 0",
        "    ◦ 업데이트 있음 0",
        "    ◦ 업데이트 없음 1",
        "        ‣ INNO-1 -: 할 일",
        "• 이번 달에 만들어진 ticket 0개",
    ]
    assert not any("Backlog·Deleted" in x for x in lines)


def test_all_ticket_keys_in_messages_are_links(rp_run, sample):
    """site가 있으면 월간, 분기, 연간 메시지에 링크가 아닌 ticket 키(INNO-숫자)가 없음."""
    for msg in report(rp_run, sample):
        assert re.findall(r"INNO-\d+", re.sub(r"<[^>]*>", "", msg)) == []
        assert "<" + SITE + "/browse/INNO-" in msg


def test_no_check_ids_in_messages(rp_run, sample):
    """월간, 분기, 연간 메시지에 검사 ID(T2, R3 같은 약어)가 없고 검사 이름이 나옴. ticket 키(INNO-숫자)는 뺀다."""
    monthly, quarter, year = report(rp_run, sample)
    for msg in (monthly, quarter, year):
        text = re.sub(r"INNO-\d+", "", re.sub(r"<[^>]*>", "", msg))
        assert re.findall(r"\b[TRBIA]\d+\b", text) == []
    assert "진행 배경을 작성했는가: ❌ 2회" in monthly  # 구두 피드백 대상
    assert "개조식으로 작성했는가: ❌ 2회 → 이번 달 0회 ✅" in monthly  # 지난달 피드백 대상 개선 여부
    assert "진행 배경을 작성했는가: ❌ 3회" in quarter  # 분기 ❌ 상위
    assert "        ◦ 진행 배경을 작성했는가\n            ‣ Q1 -, Q2 -, Q3 -, Q4 57.1%(4/7)" in year  # 연간 만족률


def test_quarter_top_checks_empty(rp_run):
    """검수 기록이 없으면 분기 묶음의 ❌ 상위 줄은 "❌ 상위 5개 검사: -" 한 줄."""
    quarter = rp_run.run_report(FakeJira({"INNO-1": ticket(who=KIM)}), "2026-12", LEAD_ID, Summ())[1]
    assert "    • ❌ 상위 5개 검사: -" in quarter.splitlines()


def test_followup_links_ticket_keys(rp_period, rp_fetch, rp_metrics, ja):
    """지난달 반려 ticket과 "이번 달 {키} 반려 n회"의 키가 링크이고, 줄이기("외 n개")는 링크 문법을 뺀 길이로 판단함."""
    e = {**KIM, "accountId": "acc-e", "displayName": "담당e"}
    nov = [change(f"2026-11-0{n}T10:00", "ready-to-done", "In Progress") for n in (2, 3)]
    dec = [change(f"2026-12-{n:02d}T10:00", "ready-to-done", "In Progress") for n in (9, 10, 11)]
    specs = {
        "INNO-1": ticket(who=e, changelog=nov),
        "INNO-2": ticket(who=e, comments=[review(ja, "2026-12-03T10:00", "pass", checks(T1="pass"))]),
        "INNO-3": ticket(who=e, changelog=dec),
    }
    tickets = load(rp_fetch, specs)
    cur, prev = month(rp_period, "2026-12"), month(rp_period, "2026-11")
    cands = rp_metrics.candidates(tickets, prev)
    assert rp_metrics.followup(cands, tickets, cur, SITE) == [
        ("담당e", [(f"{link('INNO-1')} 반려 2회", f"이번 달 {link('INNO-3')} 반려 3회 ❌", False)])
    ]
    assert rp_metrics.followup(cands, tickets, cur) == [
        ("담당e", [("INNO-1 반려 2회", "이번 달 INNO-3 반려 3회 ❌", False)])
    ]
    many = {f"INNO-{i}": ticket(who=e, changelog=nov) for i in (101, 102, 103, 104)}
    many |= {"INNO-2": specs["INNO-2"]}
    tickets = load(rp_fetch, many)
    left = rp_metrics.followup(rp_metrics.candidates(tickets, prev), tickets, cur, SITE)[0][1][0][0]
    assert left == f"{link('INNO-101')} 반려 2회, {link('INNO-102')} 반려 2회, 외 2개"
    assert len(visible(left)) <= 50


def test_long_names_outside_table_are_not_cut(rp_period, rp_fetch, rp_message, rp_text):
    """표 밖 담당자 이름(공백 포함 41자)도 줄이지 않음. 대기 줄, 비용 상위 줄, 후보 줄, 넘어온 ticket 목록 줄에 전체를 적음.

    이름 때문에 50자를 넘는 줄은 assert_line_length에 names를 넘길 때만 상한에서 빠지고, 안 넘기면 걸림.
    """
    name = "Alexander Hamilton Smith the Third Esquire"
    who = {"accountId": "acc-long", "displayName": name, "accountType": "atlassian"}
    rtd, ip = "ready-to-done", "In Progress"
    log = [change(f"2026-12-0{d}T10:00", a, b) for d, (a, b) in enumerate([(ip, rtd), (rtd, ip)] * 2 + [(ip, rtd)], 1)]
    tickets = load(rp_fetch, {"INNO-1": ticket(who=who, status=rtd, changelog=log, runs=[run("2026-12-03T10:00")])})
    sp = month(rp_period, "2026-12")
    report_ = rp_message.Report(tickets, "2026-12", LEAD_ID, site=SITE)
    todo = report_.todo_section(sp, [])[2]
    cost = rp_text.top_ticket_lines(tickets, sp, SITE)
    progress = report_.progress_section(sp)[2]
    lines = [*todo, *cost, *progress]
    assert re.search(re.escape(f"{link('INNO-1')} {name}, 대기 ") + r"\d+영업일", "\n".join(todo))
    assert f"    ◦ {link('INNO-1')} {name} 1.00 USD" in cost
    assert f"        ‣ {link('INNO-1')} {name}" in progress  # 공백이 있는 긴 이름의 목록 줄
    assert any(x == f"• 구두 피드백 대상 1명({name})" for x in todo)
    assert "…" not in "\n".join(lines)
    assert is_free_line(f"            ‣ {link('INNO-1')} {name}: 제목")
    with pytest.raises(AssertionError):
        assert_line_length("\n".join([*todo, *cost]))  # 이름을 빼지 않으면 50자 초과 줄이 걸림
    assert_line_length("\n".join(lines), names=[name])
