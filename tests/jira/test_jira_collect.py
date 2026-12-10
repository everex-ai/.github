"""scripts/collect.py의 실행 조건. Jira와 GitHub를 부르지 않고 확인한다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def jc():
    """scripts/collect.py (모듈 이름 jira_collect_main). tests/review/가 불러오는 scripts/review/collect.py와 섞이지 않게 한다."""
    name = "jira_collect_main"
    if name not in sys.modules:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "collect.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(ROOT / "scripts"))
    return sys.modules[name]


@pytest.fixture
def no_jira(jc, monkeypatch):
    """Jira를 만들려고 하면 실패하게 해서, 그 전에 끝났는지 확인할 수 있게 한다."""

    def forbidden():
        raise AssertionError("Jira를 부르면 안 됨")

    monkeypatch.setattr(jc, "Jira", forbidden)


@pytest.mark.parametrize("issue", [[], ["--issue", ""], ["--issue", "  "]], ids=["인자 없음", "빈 값", "공백"])
def test_digest_without_issue_exits_with_code_1(jc, no_jira, monkeypatch, issue):
    monkeypatch.setattr(sys, "argv", ["collect.py", "--mode", "digest", *issue])
    with pytest.raises(SystemExit) as e:
        jc.main()
    assert e.value.code == "digest 모드에는 --issue가 필요하다"


def test_review_without_issue_exits(jc, no_jira, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["collect.py", "--mode", "review"])
    with pytest.raises(SystemExit) as e:
        jc.main()
    assert e.value.code == "review 모드에는 --issue가 필요하다"


def test_digest_without_issue_exit_status_is_1(tmp_path):
    import subprocess

    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "collect.py"), "--mode", "digest"],
        capture_output=True, text=True, cwd=tmp_path,
    )  # fmt: skip
    assert res.returncode == 1 and "digest 모드에는 --issue가 필요하다" in res.stderr
    assert not (tmp_path / "ctx").exists()


def test_jira_error_leaves_run_error_and_reraises(jc, monkeypatch, tmp_path):
    """Jira 호출이 예외를 내면 out/_run_error.json(step "1. 입력 수집")을 남기고 예외를 다시 올린다."""

    def broken():
        raise RuntimeError("Jira 연결 실패")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jc, "Jira", broken)
    monkeypatch.setattr(sys, "argv", ["collect.py", "--mode", "review", "--issue", "INNO-17"])
    with pytest.raises(RuntimeError, match="Jira 연결 실패"):
        jc.main()
    error = json.loads((tmp_path / "out" / "_run_error.json").read_text(encoding="utf-8"))
    assert error == {
        "step": "1. 입력 수집",
        "error": "RuntimeError: Jira 연결 실패",
    }


def test_argument_check_exit_leaves_no_run_error(jc, no_jira, monkeypatch, tmp_path):
    """인자 검사의 SystemExit은 실패 기록을 남기지 않는다."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["collect.py", "--mode", "digest"])
    with pytest.raises(SystemExit):
        jc.main()
    assert not (tmp_path / "out").exists()


@pytest.fixture(scope="module")
def jci():
    """scripts/src/jira/collect.py (모듈 이름 src.jira.collect). collect_issue를 가진다."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.append(str(ROOT / "scripts"))  # scripts/src 패키지를 불러오기 위함
    return importlib.import_module("src.jira.collect")


class TypeOnlyJira:
    """issue()만 있는 가짜 Jira. collect_issue가 건너뛰기 전에 다른 Jira 메서드를 부르면 AttributeError가 난다."""

    tldr_field = ""

    def __init__(self, issuetype: dict) -> None:
        self.issuetype = issuetype

    def issue(self, key: str, fields: list[str]) -> dict:
        """work type만 있는 issue 응답을 돌려준다."""
        return {"fields": {"issuetype": self.issuetype}}


@pytest.mark.parametrize(
    "issuetype",
    [{"name": "Story"}, {"name": "Task", "subtask": True}, {"name": "Sub-task", "subtask": True}],
    ids=["Story", "sub-task 표시가 있는 Task", "Sub-task"],
)
def test_collect_issue_skips_non_target_type_and_subtask(jci, monkeypatch, tmp_path, capsys, issuetype):
    """CM-7: 대상이 아닌 work type과 sub-task는 None을 돌려주고 ctx를 만들지 않는다."""
    monkeypatch.setattr(jci, "CTX", tmp_path / "ctx")
    assert jci.collect_issue(TypeOnlyJira(issuetype), "INNO-60", "https://example.atlassian.net", "", "review") is None
    assert not (tmp_path / "ctx").exists()
    assert "INNO-60: work type" in capsys.readouterr().out


class ScanJira:
    """search()와 changelog()만 있는 가짜 Jira. search 호출마다 (jql, fields)를 기록한다."""

    def __init__(self, parents: list[dict], subtasks: list[dict]) -> None:
        self.parents = parents
        self.subtasks = subtasks
        self.calls: list[tuple[str, list[str]]] = []
        self.limits: list[int | None] = []

    def search(self, jql: str, fields: list[str], limit: int | None = None) -> list[dict]:
        """첫 호출에는 상위 ticket, 둘째 호출에는 sub-task를 돌려준다. limit도 기록한다."""
        self.calls.append((jql, fields))
        self.limits.append(limit)
        return self.parents if len(self.calls) == 1 else self.subtasks

    def changelog(self, key: str) -> list[dict]:
        """빈 변경 이력을 돌려준다."""
        return []


def _parent(key: str) -> dict:
    return {
        "key": key,
        "fields": {
            "issuetype": {"name": "Task"},
            "status": {"name": "In Progress"},
            "created": "2026-09-01T10:00:00.000+0900",
        },
    }


def _subtask(key: str, parent: str, updated: str) -> dict:
    return {"key": key, "fields": {"parent": {"key": parent}, "updated": updated}}


def test_collect_scan_saves_subtask_updated_per_parent(jci, monkeypatch, tmp_path):
    """sub-task 검색 결과가 상위 ticket별 subtaskUpdated(정렬)로 저장되고, sub-task가 없으면 빈 목록이다."""
    monkeypatch.setattr(jci, "CTX", tmp_path / "ctx")
    j = ScanJira(
        [_parent("INNO-1"), _parent("INNO-2")],
        [
            _subtask("INNO-11", "INNO-1", "2026-09-20T10:00:00.000+0900"),
            _subtask("INNO-12", "INNO-1", "2026-09-10T10:00:00.000+0900"),
        ],
    )
    jci.collect_scan(j, "INNO", "https://example.atlassian.net")
    one = json.loads((tmp_path / "ctx" / "_scan" / "INNO-1.json").read_text(encoding="utf-8"))
    two = json.loads((tmp_path / "ctx" / "_scan" / "INNO-2.json").read_text(encoding="utf-8"))
    assert one["subtaskUpdated"] == ["2026-09-10T10:00:00.000+0900", "2026-09-20T10:00:00.000+0900"]
    assert two["subtaskUpdated"] == []


def test_collect_scan_subtask_query_uses_parent_keys(jci, monkeypatch, tmp_path):
    """두 번째 검색의 JQL은 `parent in (...)`이고 상위 키를 모두 담으며, 필드는 parent와 updated다."""
    monkeypatch.setattr(jci, "CTX", tmp_path / "ctx")
    j = ScanJira([_parent("INNO-1"), _parent("INNO-2")], [])
    jci.collect_scan(j, "INNO", "https://example.atlassian.net")
    assert len(j.calls) == 2
    jql, fields = j.calls[1]
    assert jql == "parent in (INNO-1, INNO-2) ORDER BY updated DESC"
    assert fields == ["parent", "updated"]
    assert j.limits[1] == jci.SUBTASK_SEARCH_LIMIT


def test_collect_scan_without_parents_skips_subtask_search(jci, monkeypatch, tmp_path):
    """상위 ticket이 0개이면 search는 한 번만 불리고 scan 파일을 만들지 않는다."""
    monkeypatch.setattr(jci, "CTX", tmp_path / "ctx")
    j = ScanJira([], [])
    jci.collect_scan(j, "INNO", "https://example.atlassian.net")
    assert len(j.calls) == 1
    assert not (tmp_path / "ctx").exists()


def test_collect_scan_warns_when_subtask_search_hits_limit(jci, monkeypatch, tmp_path, capsys):
    """sub-task 검색 결과가 상한 이상이면 stderr에 경고를 출력하고, 미만이면 경고가 없다."""
    monkeypatch.setattr(jci, "CTX", tmp_path / "ctx")
    monkeypatch.setattr(jci, "SUBTASK_SEARCH_LIMIT", 2)
    below = [_subtask("INNO-11", "INNO-1", "2026-09-20T10:00:00.000+0900")]
    jci.collect_scan(ScanJira([_parent("INNO-1")], below), "INNO", "https://example.atlassian.net")
    assert "sub-task 검색이 상한" not in capsys.readouterr().err
    at_limit = below + [_subtask("INNO-12", "INNO-1", "2026-09-10T10:00:00.000+0900")]
    jci.collect_scan(ScanJira([_parent("INNO-1")], at_limit), "INNO", "https://example.atlassian.net")
    assert "[collect] alerts: sub-task 검색이 상한 2개에 닿음" in capsys.readouterr().err
