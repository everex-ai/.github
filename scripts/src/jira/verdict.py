"""CI agent 판정(verdict.json)의 형식 검증과 검수 결과 재결정."""

from __future__ import annotations

from src.constant.check import (
    CHECK_CRITERIA,
    CHECK_NAMES,
    CRITERIA_MARK,
    FEEDBACK_DOC_CHECKS,
    NO_VERDICT_KO,
    NOT_A_REASON,
    OWNER_FIXABLE_CHECKS,
    VERDICT_KEY_KO,
    VERDICT_KO,
)
from src.jira.wiki import short_name


def check_label(cid: str) -> str:
    """검사 ID를 검사 표와 같은 꼴 "검사 이름 (검사 ID)"로 적는다. 검사 표보다 먼저 나오는 문장에서 ID만 쓰지 않기 위함."""
    return f"{CHECK_NAMES.get(cid, cid)} ({cid})"


def check_ref(cid: str) -> str:
    """검사 ID를 문장 안에 넣는 꼴 "검사 ID(검사 이름)"로 적는다. 질문형 검사 이름이 문장 중간에서 별도 물음처럼 읽히지 않게 하기 위함."""
    return f"{cid}({CHECK_NAMES.get(cid, cid)})"


def criterion(key: str, ok: bool, note: str) -> dict:
    """스크립트가 계산하는 검사의 하위 기준 판정 한 항목을 만든다(SCRIPT_CRITERIA의 key).

    Args:
        key: 하위 기준 키.
        ok: 하위 기준을 만족하면 True. met를 "pass"(True) 또는 "fail"(False)로 정한다.
        note: 검사 표 내용 칸에 적는 문구.

    Returns:
        key, met, note를 담은 dict.
    """
    return {"key": key, "met": "pass" if ok else "fail", "note": note}


def criteria_result(criteria: list[dict]) -> str:
    """하위 기준 판정(met)에서 검사 결과를 계산한다.

    Args:
        criteria: 검사 하나의 criteria(항목마다 key, met, note). 비어 있지 않아야 한다.

    Returns:
        fail이 하나라도 있으면 "fail", 모두 "n/a"이면 "n/a", 그 밖에는 "pass".
    """
    mets = [c.get("met") for c in criteria]
    if "fail" in mets:
        return "fail"
    if all(m == "n/a" for m in mets):
        return "n/a"
    return "pass"


def apply_criteria_results(checks: list[dict]) -> None:
    """CI agent가 판단하는 검사의 result를 하위 기준 판정(criteria_result)으로 덮어쓴다.

    criteria가 비어 있지 않은 검사만 바꾼다. 비었거나 없으면 CI agent의 result와 detail을 그대로 둔다.

    Args:
        checks: verdict.json의 checks. 항목을 직접 바꾼다.
    """
    for c in checks:
        if c.get("id") in CHECK_CRITERIA and c.get("criteria"):
            c["result"] = criteria_result(c["criteria"])


def _criteria_problem(c: dict) -> str | None:
    """CI agent가 판단하는 검사 하나의 criteria 형식 오류. 없으면 None."""
    cid = c["id"]
    if cid not in CHECK_CRITERIA:
        return None
    criteria = c.get("criteria")
    if not criteria:
        if criteria is not None and not isinstance(criteria, list):
            return f"checks(검사 결과 목록)의 {cid} criteria(하위 기준 판정 목록) 형식 오류"
        if c["result"] != "n/a":
            return (
                f"checks(검사 결과 목록)의 {cid}({CHECK_NAMES[cid]})에 criteria(하위 기준 판정 목록)가 없음. "
                "criteria가 비면 result(검사 결과)는 n/a만 가능"
            )
        return None
    if not isinstance(criteria, list) or not all(
        isinstance(a, dict) and isinstance(a.get("key"), str) and isinstance(a.get("note"), str) for a in criteria
    ):
        return f"checks(검사 결과 목록)의 {cid} criteria(하위 기준 판정 목록) 형식 오류 (항목마다 key, met, note 필요)"
    if any(a.get("met") not in CRITERIA_MARK for a in criteria):
        return f"checks(검사 결과 목록)의 {cid} criteria의 met(하위 기준 판정) 값 오류 (pass, fail, n/a 중 하나)"
    keys = [a["key"] for a in criteria]
    want = [k for k, _ in CHECK_CRITERIA[cid]]
    if len(set(keys)) != len(keys):
        dup = sorted({k for k in keys if keys.count(k) > 1})
        return (
            f"checks(검사 결과 목록)의 {cid} criteria(하위 기준 판정 목록)에 중복 key(하위 기준 키): {', '.join(dup)}"
        )
    if set(keys) != set(want):
        missing = [k for k in want if k not in keys]
        unknown = [k for k in keys if k not in want]
        detail = "; ".join(
            part
            for part in (
                f"빠진 key(하위 기준 키): {', '.join(missing)}" if missing else "",
                f"정의에 없는 key: {', '.join(unknown)}" if unknown else "",
            )
            if part
        )
        return f"checks(검사 결과 목록)의 {cid} criteria(하위 기준 판정 목록)가 정의와 다름. {detail}"
    return None


def validate_verdict(v: object, mode: str, key: str) -> str | None:
    """schemas/verdict.json의 핵심 제약만 검사한다.

    feedback의 id는 CI agent가 적는 문서화 리뷰 항목(FEEDBACK_DOC_CHECKS: T4–T7, T9, B5–B7, I4–I5) 중 하나여야 한다.
    CI agent가 판단하는 검사(CHECK_CRITERIA에 있는 검사 ID)는 criteria의 key가 정의와 순서와 관계없이 정확히 같고
    met가 pass, fail, n/a 중 하나여야 한다. criteria가 비었거나 없으면 result가 n/a일 때만 허용한다.

    Args:
        v: verdict.json을 JSON으로 읽은 값.
        mode: 실행 모드(review: 검수, digest: F3 정리).
        key: task 키(ctx 폴더 이름).

    Returns:
        문제가 있으면 그 이유, 없으면 None. verdict가 "no_verdict"이거나 items에 done이 null인 항목이 있으면(save_output.py의
        판정 없음 기본값) NO_VERDICT_KO를 돌려준다.
    """
    if not isinstance(v, dict):
        return "verdict.json이 객체가 아님"
    for k in ("issueKey", "mode", "verdict", "checks", "items", "extra", "requests"):
        if k not in v:
            return f"필수 키 없음: {k}({VERDICT_KEY_KO[k]})"
    if v["issueKey"] != key:
        return f"issueKey(ticket 키) 불일치: {v['issueKey']}"
    if v["mode"] != mode:
        return f"mode(실행 모드) 불일치: {v['mode']}"
    items = v["items"]
    if v["verdict"] == "no_verdict" or (
        isinstance(items, list) and any(isinstance(a, dict) and "done" in a and a["done"] is None for a in items)
    ):
        return NO_VERDICT_KO
    if v["verdict"] not in ("pass", "fix", "escalate", None):
        return f"verdict(판정) 값 오류: {v['verdict']}"
    if mode == "review" and v["verdict"] is None:
        return "검수 모드인데 verdict(판정)가 비어 있음(null)"
    if not isinstance(v["checks"], list) or not all(
        isinstance(c, dict) and isinstance(c.get("id"), str) and c.get("result") in ("pass", "fail", "n/a")
        for c in v["checks"]
    ):
        return "checks(검사 결과 목록) 형식 오류"
    for c in v["checks"]:
        if problem := _criteria_problem(c):
            return problem
    if not isinstance(v["items"], list) or not all(
        isinstance(a, dict) and "id" in a and isinstance(a.get("done"), bool) and isinstance(a.get("result"), str)
        for a in v["items"]
    ):
        return "items(예상 산출물별 결과 목록) 형식 오류 (항목마다 id(예상 산출물 번호), done(달성 여부), result(결과) 필요)"
    if not isinstance(v["extra"], list) or not all(
        isinstance(a, dict) and isinstance(a.get("result"), str) for a in v["extra"]
    ):
        return "extra(초과 달성 목록) 형식 오류 (항목마다 result(결과) 필요)"
    if not isinstance(v["requests"], list) or not all(isinstance(r, str) for r in v["requests"]):
        return "requests(담당자 요청 목록) 형식 오류"
    fb = v.get("feedback", [])
    if not isinstance(fb, list) or not all(
        isinstance(f, dict) and f.get("id") in FEEDBACK_DOC_CHECKS and isinstance(f.get("request", ""), str) for f in fb
    ):
        return (
            f"feedback(문서화 리뷰 항목별 피드백) 형식 오류 (항목마다 id(검사 ID)는 {', '.join(check_label(c) for c in FEEDBACK_DOC_CHECKS)} "
            "중 하나, request(담당자에게 보낼 요청 문장)는 문자열)"
        )
    return None


def check_t8(expected: list[dict], items: list[dict], extra: list[dict]) -> dict:
    """초과 달성마다 추가 사유, 미달성 항목마다 담당자가 남긴 사유가 있는지 계산한다 (Task 검수만).

    미달성 항목의 why가 비었거나 CI agent가 넣는 NOT_A_REASON이면 담당자의 사유가 없는 것으로 센다(owner_reason).

    Args:
        expected: precheck.json의 예상 산출물 목록.
        items: verdict.json의 items.
        extra: verdict.json의 extra.

    Returns:
        T8 검사 결과(id, result, detail, criteria, 보완 필요이면 request). 예상 산출물이 없어 n/a이면 criteria는 넣지 않는다.
        criteria의 miss(미달성 항목의 사유)와 extra(초과 달성 항목의 사유)는 대상이 없어도 pass다.
    """
    if not expected:
        return {"id": "T8", "result": "n/a", "detail": "예상 산출물이 없어 대응할 수 없음"}
    missed = [str(it["id"]) for it in items if not it.get("done")]
    no_why_miss = [str(it["id"]) for it in items if not it.get("done") and not owner_reason(it)]
    no_why_extra = [short_name(x["result"]) for x in extra if not (x.get("why") or "").strip()]
    miss_note = f"미달성 항목 {', '.join(missed)}번 사유 있음" if missed else "미달성 항목 없음"
    extra_note = f"초과 달성 {len(extra)}건 사유 있음" if extra else "초과 달성 없음"
    if not no_why_miss and not no_why_extra:
        return {
            "id": "T8",
            "result": "pass",
            "detail": "미달성·초과 달성 항목 모두 사유 있음",
            "criteria": [criterion("miss", True, miss_note), criterion("extra", True, extra_note)],
        }
    parts, asks = [], []
    if no_why_miss:
        miss_note = f"사유 없는 미달성 항목 {', '.join(no_why_miss)}번"
        parts.append(miss_note)
        asks.append(f"미달성 항목 {', '.join(no_why_miss)}번의 달성 근거 또는 미달성 사유")
    if no_why_extra:
        names = ", ".join(f"'{r}'" for r in no_why_extra)
        extra_note = f"사유 없는 초과 달성 {len(no_why_extra)}건({names})"
        parts.append(extra_note)
        asks.append(f"초과 달성 {names}의 추가 사유")
    return {
        "id": "T8",
        "result": "fail",
        "detail": ", ".join(parts),
        "criteria": [criterion("miss", not no_why_miss, miss_note), criterion("extra", not no_why_extra, extra_note)],
        "request": f"{', '.join(asks)} comment 필요",
    }


def doc_requests(doc_checks: list[dict], feedback: list[dict]) -> list[str]:
    """fail인 문서화 리뷰 항목의 요청 문장."""
    by_id = {f["id"]: f for f in feedback}
    out = []
    for c in doc_checks:
        if c["result"] != "fail":
            continue
        req = c.get("request") if c["id"] == "T8" else (by_id.get(c["id"], {}).get("request") or "").strip()
        if req:
            out.append(req)
    return out


def owner_reason(item: dict) -> str:
    """미달성 항목에 담당자가 남긴 사유. why가 비었거나 CI agent가 넣는 NOT_A_REASON이면 빈 문자열.

    Args:
        item: verdict.json items의 항목 하나.

    Returns:
        사유 문장(wiki markup) 또는 빈 문자열.
    """
    why = (item.get("why") or "").strip()
    return "" if why == NOT_A_REASON else why


def r2_link_failed(check: dict) -> bool:
    """R2 검사에서 link 하위 기준(결과마다 확인 링크)이 fail인지 확인한다.

    Args:
        check: R2 검사 결과(criteria가 있으면 key가 link인 항목을 본다).

    Returns:
        link 하위 기준이 fail이면 True. criteria가 없거나 link가 fail이 아니면 False.
    """
    return any(a.get("key") == "link" and a.get("met") == "fail" for a in check.get("criteria") or [])


def owner_fails(checks: list[dict]) -> list[dict]:
    """실패한 검사 중 담당자가 고칠 수 있는 검사(OWNER_FIXABLE_CHECKS).

    R2는 criteria가 있으면 link 하위 기준이 fail일 때만 센다(나머지 하위 기준 fail은 검수 comment 권고). criteria가 없으면
    result를 따른다.

    Args:
        checks: 검사 결과 목록.

    Returns:
        실패한 담당자 검사 목록. checks의 순서를 따른다.
    """
    return [
        c
        for c in checks
        if c["result"] == "fail"
        and c["id"] in OWNER_FIXABLE_CHECKS
        and (c["id"] != "R2" or not c.get("criteria") or r2_link_failed(c))
    ]


def last_check(checks: list[dict], cid: str) -> dict:
    """검사 결과 목록에서 ID가 cid인 검사를 찾는다. 검사 표(check_table)처럼 같은 ID가 여러 번 있으면 마지막 것을 쓴다.

    Args:
        checks: 검사 결과 목록.
        cid: 검사 ID.

    Returns:
        찾은 검사 결과. 없으면 빈 dict.
    """
    return next((c for c in reversed(checks) if c["id"] == cid), {})


def recheck_verdict(
    v: str, itype: str, items: list[dict], checks: list[dict], gate: bool, doc_fails: list[str]
) -> tuple[str, str | None]:
    """Task의 미달성 항목과 사유로 검수 결과를 다시 정한다.

    미달성 항목마다 담당자가 남긴 사유가 있고, 담당자가 고칠 수 있는 검사가 실패하지 않았고, 게이트 모드에서
    문서화 리뷰에 보완 필요가 없으면 검토 요청으로 바꾼다. 그렇지 않은데 통과이면 보류로 바꾼다.
    Task가 아니거나, 이미 검토 요청이거나, 미달성 항목이 없으면 바꾸지 않는다.

    Args:
        v: 지금의 검수 결과 코드값(pass, fix, escalate).
        itype: work type(Task, Bug, Issue).
        items: verdict.json의 items.
        checks: 검수 comment의 검사 표에 들어가는 검사 결과 목록.
        gate: 게이트 모드 여부.
        doc_fails: 보완 필요인 문서화 리뷰 항목 ID 목록.

    Returns:
        (새 검수 결과 코드값, 바꾼 이유). 바꾸지 않았으면 이유는 None.
    """
    if itype != "Task" or v == "escalate":
        return v, None
    missed = [it for it in items if not it.get("done")]
    if not missed:
        return v, None
    unreasoned = [it for it in missed if not owner_reason(it)]
    if not unreasoned and not owner_fails(checks) and not (gate and doc_fails):
        return "escalate", f"미달성 항목마다 담당자가 남긴 사유가 있어 {VERDICT_KO[v]}에서 검토 요청으로 바꿈"
    if v == "pass":
        return "fix", "미달성 항목이 있어 통과에서 보류로 바꿈"
    return v, None


def doc_review_result(doc_checks: list[dict]) -> str:
    """문서화 리뷰 결과 값. 문서화 리뷰 항목에 보완 필요가 하나라도 있으면 "보완 필요", 없으면 "통과".

    Args:
        doc_checks: 문서화 리뷰 항목(Task T4–T9, Bug B5–B7, Issue I4–I5)의 검사 결과 목록.

    Returns:
        "보완 필요" 또는 "통과".
    """
    return "보완 필요" if any(c["result"] == "fail" for c in doc_checks) else "통과"
