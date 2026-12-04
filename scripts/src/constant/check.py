"""검사 항목 이름과 표시 순서, 검사 결과와 판정의 표시 문구."""

from __future__ import annotations

VERDICT_KO = {"pass": "통과", "fix": "보류", "escalate": "검토 요청", None: "정리"}
# 검수 결과를 다시 정하는 규칙(recheck_verdict). 검사 이름은 CHECK_NAMES, prompts/review.md와 prompts/types/<work type>/review.md의 검사 항목 표와 같다
OWNER_FIXABLE_CHECKS = (
    "T1",
    "T2",
    "R2",
    "R4",
    # R5: 설명 기준 실패가 있으면 보류다. 설명 기준 실패 없이 내용 기준만 실패하면 CI agent가 검토 요청으로 정하고,
    # recheck_verdict는 검토 요청을 바꾸지 않는다
    "R5",
    "B1",
    "B2",
    "B3",
    "B4",
    "I1",
    "I2",
    "I3",
)  # 담당자가 고칠 수 있는 검사. 실패하면 보류
NOT_A_REASON = "근거 부족으로 확인 불가"  # CI agent가 why에 넣는 문구. 담당자가 남긴 사유로 세지 않는다
DECISION_KO = {
    "done": "통과",
    "in progress": "보류",
}  # 팀장 확인 결과: ready-to-done에서 전환한 도착 상태(소문자) -> 결과 이름
SECTION_NOTE = {
    "Task": 'agent가 comment, sub-task, PR 기록을 근거로 작성함. 고칠 내용은 직접 수정하지 않고 "정정:"으로 시작하는 comment로 요청 필요.'
}
SOURCE_KO = {
    "review": "검수",
    "digest": "F3 정리: Jira ticket 화면의 문서 정리 버튼",
}  # 결과 산출물 구역의 안내 줄 끝에 붙여 출처를 보인다
# 검사 항목의 표시 순서와 이름. Jira comment의 검사 표는 항상 이 순서로, 이 이름으로 나간다 (ID는 괄호로 덧붙인다).
# 정의는 prompts/review.md와 prompts/types/<work type>/review.md의 검사 항목 표와 같다(A1, A3는 docs/jira-doc-agent/README.md의 "스크립트가 계산하는 값" 절).
CHECK_NAMES = {
    "T1": "예상 산출물을 작성했는가",
    "T2": "진행 배경을 작성했는가",
    "T3": "예상 산출물마다 결과가 대응하는가",
    "T4": "진행 배경을 구체적으로 작성했는가",
    "T5": "예상 산출물 항목마다 결과가 하나인가",
    "T6": "진행 중 결과와 판단을 comment로 남겼는가",
    "T7": "sub-task마다 목적과 결과를 기록했는가",
    "T8": "미달성·초과 달성 항목에 사유가 있는가",
    "T9": "진행 배경의 목적이 예상 산출물과 결과로 이어지는가",
    "B1": "기본 정보와 문제(As-Is)를 작성하고 파일을 첨부했는가",
    "B2": "개선(To-Be)을 작성했는가",
    "B3": "원인과 해결에 근거가 있는가",
    "B4": "To-Be 동작을 확인한 comment가 있는가",
    "B5": "다른 사람이 재현할 수 있게 문제를 작성했는가",
    "B6": "원인을 찾은 과정을 기록했는가",
    "B7": "해결을 확인한 방법을 기록했는가",
    "I1": "이슈 유형을 선택했는가",
    "I2": "이슈 내용을 작성했는가",
    "I3": "대응 결과에 근거가 있는가",
    "I4": "이슈를 제기한 이유와 결정할 것을 작성했는가",
    "I5": "검토한 대안과 결정 이유를 기록했는가",
    "R2": "1년 뒤에도 이해할 수 있게 기록했는가",
    "R3": "개조식으로 작성했는가",
    "R4": "stop 사유를 comment로 남겼는가",
    "R5": "첨부 파일마다 설명을 적었는가",
    "A1": "영업일 기준 5일 이상 활동 없음",
    "A2": "request 전환 뒤 완료 기준을 바꾸지 않았는가",
    "A3": "ready-to-done 영업일 기준 3일 이상 대기",
}
CHECK_ORDER = {cid: i for i, cid in enumerate(CHECK_NAMES)}
# CI agent가 판단하는 검사의 하위 기준: 검사 ID -> ((하위 기준 키, 하위 기준 이름), ...). 순서가 검사 표 내용 칸의 줄 순서다.
# 정의는 prompts/review.md와 prompts/types/<work type>/review.md의 하위 기준표와 같다(tests/jira/test_check_criteria.py가 확인).
# R5는 첨부별 줄(ATTACHMENT_LINE)을 쓰므로 여기에 없다. 스크립트가 계산하는 검사(T1, T2, T3, T8, R4, A2, B1, B2, I1, I2)의
# 하위 기준은 SCRIPT_CRITERIA에 있다
CHECK_CRITERIA: dict[str, tuple[tuple[str, str], ...]] = {
    "T4": (
        ("why", "이 일을 하는 이유"),
        ("target", "작업 대상"),
        ("context", "관련 문서나 선행 ticket 링크"),
    ),
    "T5": (
        ("single", "항목마다 결과 하나"),
        ("done", "끝났다고 판단할 기준"),
    ),
    "T6": (
        ("interim", "작업 중 결과나 판단을 적은 사람 comment"),
        ("timing", "작업 기간 중 나눠 남긴 사람 comment"),
        ("change", "방향을 바꾼 이유"),
    ),
    "T7": (
        ("purpose", "무엇을 왜 하는지"),
        ("result", "끝난 sub-task의 결과 기록"),
    ),
    "T9": (
        ("plan", "예상 산출물이 배경의 목적에 맞음"),
        ("trail", "작업 중 사람 comment가 어느 예상 산출물의 작업인지 보임"),
        ("answer", "결과가 배경의 목적을 이룸"),
    ),
    "B3": (
        ("cause", "원인의 근거 링크"),
        ("fix", "해결의 근거 링크나 배포 정보"),
    ),
    "B4": (("confirm", "해결 뒤 사람이 남긴 확인 comment"),),
    "B5": (
        ("steps", "재현 절차"),
        ("condition", "발생 조건"),
        ("frequency", "발생 빈도"),
    ),
    "B6": (("process", "원인을 찾은 과정(로그, 재현 결과)"),),
    "B7": (
        ("env", "반영 버전과 환경"),
        ("method", "To-Be 동작 확인 방법"),
    ),
    "I3": (
        ("result", "대응 결과(수용, 반려, 이관)와 이유"),
        ("evidence", "결정을 적은 comment 링크"),
    ),
    "I4": (
        ("why", "이슈를 제기한 이유"),
        ("decide", "결정이 필요한 것"),
    ),
    "I5": (
        ("options", "검토한 대안이나 의견"),
        ("reason", "결정 이유"),
    ),
    "R2": (
        ("why", "배경에 적힌 이유"),
        ("link", "결과마다 확인 링크"),
        ("decision", "결정 이유 comment"),
    ),
    "R3": (("human", "담당자가 작성한 description과 comment"),),
}
# 스크립트가 계산하는 검사의 하위 기준. 꼴은 CHECK_CRITERIA와 같다. 각 검사의 criteria(항목마다 key, met, note)는 검사 함수가 만들고
# (src/jira/precheck/template.py, src/jira/precheck/history.py, src/jira/verdict.py의 check_t8, src/jira/issue.py의 apply_issue),
# result는 계산하던 그대로이고 하위 기준의 met와 어긋나지 않는다. 검사 전체가 n/a이거나 I1이 unknown이면 criteria를 넣지 않는다.
# CI agent 출력의 검증과 result 재계산(verdict.py의 validate_verdict, apply_criteria_results)은 CHECK_CRITERIA의 검사만 대상으로 한다
SCRIPT_CRITERIA: dict[str, tuple[tuple[str, str], ...]] = {
    "T1": (("items", "예상 산출물 항목"),),
    "T2": (("lines", "진행 배경 내용"),),
    "T3": (("match", "예상 산출물과 결과의 번호 대응"),),
    "T8": (
        ("miss", "미달성 항목의 사유"),
        ("extra", "초과 달성 항목의 사유"),
    ),
    "B1": (
        ("info", "기본 정보 항목"),
        ("problem", "문제(As-Is) 내용"),
        ("attachment", "첨부 파일"),
    ),
    "B2": (("tobe", "개선(To-Be) 내용"),),
    "I1": (("kind", "이슈 유형 선택"),),
    "I2": (("body", "이슈 내용"),),
    "R4": (("reason", "stop 사유 comment"),),
    "A2": (("unchanged", "완료 기준 유지"),),
}
CRITERIA_MARK = {"pass": "✅", "fail": "❌", "n/a": "➖"}  # 하위 기준 판정(met)의 표시
CRITERIA_LINE = "{mark} {name}: {note}"  # 검사 표 내용 칸의 하위 기준 한 줄
RESULT_KO = {
    "pass": "✅ 만족",
    "fail": "❌ 보완 필요",
    "n/a": "➖ 해당 없음",
}  # 검사 표 결과 칸. 모든 검사 항목에 같은 표시
# 검사 표 R5 칸의 첨부별 줄(scripts/src/jira/comment.py의 attachment_lines). verdict.json attachments 항목 하나가 한 줄이다
ATTACHMENT_DESCRIPTION_KO = {"pass": "✅", "fail": "❌"}  # 설명 기준 결과
ATTACHMENT_CONTENT_KO = {"pass": "✅", "fail": "❌", "n/a": "➖"}  # 내용 기준 결과
ATTACHMENT_LINE = "{file}: 설명 존재 {description}, 내용 일치 {content}"
# Jira가 같은 이름의 첨부를 다시 올릴 때 파일 이름 끝(확장자 앞)에 붙이는 media id. R5 칸에서는 지운다
ATTACHMENT_MEDIA_ID_RE = r" \([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\)(?=\.[^.]*$|$)"
ATTACHMENT_NOTE = " – {note}"  # note가 있을 때 줄 끝에 붙인다
# 문서화 리뷰(검수 모드)의 work type별 항목. 관찰 모드에서는 검수 결과를 바꾸지 않고 팀장용 comment로, 게이트 모드에서는 보류로 이어진다
DOC_CHECKS = {"Task": ("T4", "T5", "T6", "T7", "T8", "T9"), "Bug": ("B5", "B6", "B7"), "Issue": ("I4", "I5")}
ALL_DOC_CHECKS = tuple(cid for ids in DOC_CHECKS.values() for cid in ids)  # 세 work type의 문서화 리뷰 항목 전체
FEEDBACK_DOC_CHECKS = tuple(
    cid for cid in ALL_DOC_CHECKS if cid != "T8"
)  # CI agent가 feedback에 적는 항목. T8은 이 스크립트가 계산(check_t8)
NO_REASON = "사유 미기재"
VERDICT_KEY_KO = {
    "issueKey": "ticket 키",
    "mode": "실행 모드",
    "verdict": "판정",
    "checks": "검사 결과 목록",
    "items": "예상 산출물별 결과 목록",
    "extra": "초과 달성 목록",
    "requests": "담당자 요청 목록",
}
VERDICT_FILE_KO = (
    "CI agent(GitHub Actions에서 실행되는 문서화 Agent)의 판정을 저장한 파일(verdict.json)"  # 실패 알림에 나가는 이름
)
REVIEW_OUTPUT_FILES_KO = {
    "tldr.wiki": "TL;DR 본문",
    "comment.wiki": "검수 comment의 결과 요약",
}  # 검수 모드에서 save_output.py가 verdict.json과 함께 쓰는 출력 파일과 실패 알림에 나가는 뜻
NO_VERDICT_KO = "CI agent 판정 없음"  # save_output.py의 판정 없음 기본값(verdict "no_verdict", items의 done null)이 그대로 남았을 때의 실패 이유
STATE_NOTE = "상태를 바꾸지 않고 팀장 확인을 요청함"  # 어떤 검수 결과에서도 Jira 상태를 바꾸지 않는다. (검수 comment와 Actions 요약 문구)
