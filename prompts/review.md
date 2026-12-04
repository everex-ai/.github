# 검수 모드 절차

검수 모드는 request 전환(담당자가 완료를 요청해 ticket을 ready-to-done 상태로 보내는 Jira 전환)된 ticket 하나를 검수한다.
CI agent는 그 ticket의 TL;DR, 판정 객체, 검수 comment의 결과 요약을 작성하고 검수 결과(통과, 보류, 검토 요청 중 하나. 아래 "검수 결과 코드값의 공통 기준" 절)를 정한다.

---

## 검수 순서

1. `prompts/rules.md`의 "공통 처리 순서"를 수행한다.
2. 공통 처리 순서의 마지막 단계에서 work type 검수 파일(`prompts/types/<work type>/review.md`)의 단계를 수행할 때, 그 단계가 가리키는 이 파일의 아래 절을 함께 적용한다.
3. `prompts/rules.md`의 "출력" 절 형식으로 결과를 낸다. 검수 모드에서는 tasks[].comment도 낸다.

---

## 결과 요약(comment) 작성

- tasks[].comment에는 검수 comment의 "결과 요약" 부분만 작성한다.
  - 이 ticket에서 무엇이 어떻게 되었고 왜 이 검수 결과인지를 적는다.
  - 줄 수는 work type 검수 파일의 "comment (결과 요약 부분만)" 절을 따른다.
  - 줄마다 근거 wiki 링크를 붙인다.
- 아래는 apply.py가 붙이므로 넣지 않는다(`scripts/src/jira/comment.py`의 `review_comment`).
  - 검수 결과 줄("검수 결과: ...")
  - Task의 달성 요약 줄("예상 산출물 n개 중 m개 달성")
  - 검사 표, requests 목록, 담당자 멘션
- ticket에서 나온 결과와, 그 결과로 정한 검수 결과의 이유만 작성한다. 문서화 리뷰 항목에 대한 지적은 넣지 않고 feedback에만 작성한다.

---

## Slack 요점(verdict.slack) 작성

- 판정 객체(verdict)의 `slack`에 Slack 검수 결과 메시지의 요점을 적는다.
  - 읽는 사람은 팀장이다.
  - 목적은 팀장이 검수 결과의 이유를 몇 초 안에 파악하는 것이다.
- 항목 수와 길이는 아래와 같다.
  - 항목은 0–3개다.
  - 항목마다 40자 이내로 적는다.
  - 한 항목에는 사실 하나만 적는다.
  - "없음", "함"으로 끝나는 짧은 말로 적는다.
- 검수 결과별로 담는 것은 아래와 같다.
  - 통과: done 전에 팀장이 알아야 할 특이점을 적는다.
    - 특이점이 없으면 빈 목록으로 둔다.
  - 보류: 기록에서 빠진 것을 적는다. 예: "첨부 로그 파일 없음"
  - 검토 요청: 팀장이 판단할 쟁점을 적는다. 예: "재현 불가로 종료하려 함"
- 아래 일곱 가지는 넣지 않는다.
  - 용어의 괄호 풀이
  - 수치의 계산 방법
  - 날짜, 시각, 링크
  - 검사 ID(예: R4, A2)
  - 검수 결과를 정한 과정(예: "통과로 정함")
  - 스크립트가 적는 Task 달성 요약 줄과, stop 사유를 늦게 남긴 사실
  - requests 목록의 내용
- Issue의 대응 결과는 쉬운 말로 적는다.
  - 수용: "반영하기로 함"
  - 반려: "반영하지 않기로 함"
  - 이관: 이관한 ticket 키를 적는다. 예: "INNO-24로 이관"
- 예시
  - 검토 요청: "원인(필터 없음)과 해결(검색 한도 확대)이 맞지 않음"
  - 검토 요청: "재현 불가로 종료하려 함"
  - 보류: "첨부 로그 파일 없음"

---

## 공통 검사 항목 (R2, R3, R4, R5)

"계산 주체"가 precheck.py인 항목은 precheck.json에 결과가 이미 들어 있다. 다시 계산하지 말고 그대로 인용한다.
CI agent가 계산하는 항목만 직접 판단한다. "검수 모드 영향"은 검수에서 실패(검사 결과 fail)했을 때 검수 결과가 어떻게 되는지다.
"이름"은 검수 comment의 검사 표에 나가는 검사 열 항목(표시 이름)이며 apply.py가 붙인다(`scripts/src/constant/check.py`의 `CHECK_NAMES`).
CI agent는 판정 객체(verdict)의 checks에 ID와 result를 적고, R2와 R3은 고정된 하위 기준(template)별 판정(criteria)도 적는다.

| ID | 이름 | 검사 내용 | 계산 주체 | 검수 모드 영향 |
|---|---|---|---|---|
| R2 | 1년 뒤에도 이해할 수 있게 기록했는가 | 배경(Bug는 문제(As-Is), Issue는 이슈 내용), agent 구역의 결과, 결정 사항의 comment를 하위 기준 3개(why, link, decision)로 판단함. Task의 진행 배경은 T4에서 확인함 | CI agent | link 하위 기준 fail은 보류, 나머지는 검수 comment로 권고 |
| R3 | 개조식으로 작성했는가 | 담당자가 작성한 description과 comment를 하위 기준 1개(human)로 판단함. 서술형이면 검수 comment로 권고만 함. agent 구역은 CI agent 자신의 출력이라 판단하지 않음 | CI agent | 검수 comment로 권고 |
| R4 | stop 사유를 comment로 남겼는가 | `stop`으로 Backlog에 들어간 뒤 사람이 작성한 사유 comment가 있음(rules.md의 팀 문서화 규칙 3). Jira Automation의 안내 comment는 제외 | precheck.py | stop 이력이 있는데 실패면 보류 |
| R5 | 첨부 파일마다 설명을 적었는가 | attachments.json의 첨부마다 설명이 있고(설명 기준), status가 saved나 frames인 첨부는 CI agent가 읽은 내용과 설명이 맞음(내용 기준). 두 기준은 표 아래에 있음. 첨부가 없으면 n/a | CI agent | 설명 기준 실패는 보류, 설명 기준 실패 없이 내용 기준만 실패하면 검토 요청 |

- R5의 두 기준은 아래와 같다.
  - 설명 기준: 첨부마다 설명이 있다.
    - 설명의 뜻과 위치는 rules.md의 "입력 파일" 절에 있다.
    - status가 skipped인 첨부는 설명 기준만 확인한다.
  - 내용 기준: CI agent가 읽은 첨부 내용과 설명이 맞는다.
    - 대상은 status가 saved나 frames인 첨부다.
    - 다른지 판단하는 기준은 rules.md의 "입력 파일" 절에 있다.
- R5의 result는 fail인 첨부가 하나라도 있으면 fail이다.
  - 설명 기준과 내용 기준 중 어느 쪽이 fail이어도 같다.
- 첨부가 있으면 판정 객체(verdict)의 `attachments`에 첨부별 결과를 적는다.
  - attachments.json의 첨부마다 한 항목이다.
  - `attachments[].file`: 첨부 파일 이름
  - `attachments[].comment`: 설명이 있는 위치
    - 짝지은 comment에 있으면 그 comment 날짜
    - ticket description에 있으면 "description"
    - 짝지은 comment가 없으면 빈 문자열
  - `attachments[].description`: 설명 기준 결과(pass, fail)
  - `attachments[].content`: 내용 기준 결과(pass, fail, n/a)
    - status가 skipped인 첨부와 설명이 없는 첨부는 n/a
  - `attachments[].note`: fail일 때 무엇이 없거나 다른지 150자 이내로 적는다.
  - 첨부가 없으면 R5는 n/a이고 `attachments`는 빈 배열로 둔다.
- apply.py가 `attachments`로 검수 comment 검사 표의 R5 칸을 만든다.
  - 첨부마다 한 줄이다(`scripts/src/jira/comment.py`의 `check_table`).
  - 그래서 R5의 detail에는 첨부별 내용을 반복하지 않고 한 줄 요약만 적는다. 예: "첨부 3건 중 설명 없음 1건, 내용 다름 1건"
  - detail은 `attachments`가 비었을 때만 R5 칸에 나간다.

work type별 검사 항목은 work type 검수 파일의 "검사 항목" 절에 있다.
R2, R3의 하위 기준표(하위 기준을 한 줄에 하나씩 적은 표)는 아래 "공통 검사의 하위 기준" 절에 있다.

---

## 공통 검사의 하위 기준

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| R2 | why | 배경에 적힌 이유 | 배경(Bug는 문제(As-Is), Issue는 이슈 내용)에 "왜"가 있음. Task는 진행 배경을 T4가 확인하므로 n/a | 배경에 이유가 없음 |
| R2 | link | 결과마다 확인 링크 | agent 구역의 결과마다 확인 가능한 링크가 있음 | 링크 없는 결과가 있음 |
| R2 | decision | 결정 이유 comment | 결정 사항의 이유가 comment에 남아 있음. 결정 사항이 없으면 n/a | 결정만 있고 이유가 없음 |
| R3 | human | 담당자가 작성한 description과 comment | 담당자가 작성한 description과 comment가 개조식임 | "~합니다"처럼 서술형 문장이 있음 |

---

## 하위 기준 판정(criteria) 작성

대상 검사(아래 목록)는 하위 기준마다 판정을 낸다.
- apply.py가 이 판정으로 검사 결과(`scripts/src/jira/verdict.py`의 `apply_criteria_results`)를 계산한다.
- apply.py가 검수 comment의 검사 표와 문서화 리뷰 결과표의 내용 칸도 이 판정으로 만든다(`scripts/src/jira/comment.py`의 `criteria_lines`).
- 대상 검사: T4–T7, T9, B3–B7, I3–I5, R2, R3
  - 문서화 리뷰 항목: T4–T7, T9, B5–B7, I4, I5
- 하위 기준표의 위치
  - R2, R3: 이 파일의 "공통 검사의 하위 기준" 절
  - B3, B4, I3: work type 검수 파일의 "검사 항목" 절
  - 문서화 리뷰 항목: work type 검수 파일의 "문서화 리뷰" 절
- 하위 기준표에 없는 검사는 criteria를 적지 않는다.
  - precheck.py와 apply.py가 계산하는 검사: T1–T3, T8, B1, B2, I1, I2, R4, A2
  - R5: 첨부별 결과(`attachments`)로 적는다.

판정 객체(verdict)의 checks[] 항목은 아래 값을 적는다.
- `id`: 검사 ID
- `result`: pass, fail, n/a 중 하나다.
  - criteria에 fail이 하나라도 있으면 fail이다.
  - criteria가 모두 n/a이면 n/a다.
  - 그 밖에는 pass다.
  - apply.py가 criteria로 result를 다시 계산하므로(`scripts/src/jira/verdict.py`의 `apply_criteria_results`) criteria와 result가 다르면 criteria를 따른다.
- `criteria[]`: 하위 기준마다 한 항목이다.
  - `key`: 하위 기준표의 "하위 기준 키"를 글자 그대로 적는다.
  - `met`: pass, fail, n/a 중 하나다. pass 조건을 충족하면 pass, 충족하지 못하면 fail이다. pass 조건에 n/a 조건이 적혀 있고 그 조건에 해당하면 n/a다.
  - `note`: 판정의 근거 한 구절이다. 길이와 내용은 아래 "note 작성"에 있다.
- 하위 기준표의 모든 키를 한 번씩 넣는다.
  - 빠뜨리거나, 표에 없는 키를 넣거나, 같은 키를 두 번 넣으면 apply.py가 형식 오류로 처리한다(`scripts/src/jira/verdict.py`의 `validate_verdict`).
- 검사 전체가 해당 없으면 criteria를 빈 배열로 두고 result는 "n/a", detail에 이유를 적는다.
  - T7: sub-task가 없음
  - I5: 결정이 필요한 안건이 없음
  - 위 두 경우 밖에서는 criteria를 비우지 않는다.
- criteria가 있으면 내용 칸은 criteria 줄로 만들어지므로(`scripts/src/jira/comment.py`의 `criteria_lines`) detail을 적지 않는다.

note 작성은 아래 규칙을 따른다.
- pass: 찾은 근거의 요지를 40자 이내로 적는다.
- fail: 빠진 것을 60자 이내로 적는다. 어디가(예상 산출물 번호, sub-task 키, comment 날짜) 빠졌는지 알면 함께 적는다.
- n/a: 해당 없는 이유를 60자 이내로 적는다.
- 괄호 안의 풀이는 글자 수에 세지 않는다.
- 설명 없이 뜻을 알 수 없는 말(약어, 원문의 영어 표현)은 그대로 넣지 않고, 필요하면 처음 나올 때 괄호로 풀어 적는다(`prompts/rules.md`의 "풀어 적기" 절).
  - 예: "필수 상호 리뷰" 대신 "ICLR'27 제출 저자는 다른 논문 리뷰가 의무임"
- 수치(영업일 수, comment 수, 줄 수)를 적을 때는 무엇을 셌는지 길이 제한 안에서 함께 적는다.
  - 영업일 수는 "영업일 기준 N일"로 적는다("N영업일"로 적지 않는다).
  - docFacts의 키 이름은 적지 않는다.
- 개조식으로 적고 문장 끝은 "있음", "없음", "했음", "임"처럼 맺는다(`prompts/rules.md`의 팀 문서화 규칙 2).

```json
"checks": [
  { "id": "T4", "result": "fail", "criteria": [
      { "key": "why", "met": "pass", "note": "ICLR'27 제출 저자는 다른 논문 리뷰가 의무임" },
      { "key": "target", "met": "pass", "note": "ICLR'27 제출 논문 FlashRender의 리뷰가 의무임" },
      { "key": "context", "met": "fail", "note": "진행 배경에 링크가 없음" } ] },
  { "id": "T7", "result": "n/a", "detail": "sub-task 없음", "criteria": [] }
]
```

---

## 문서화 리뷰 feedback 작성

CI agent는 문서화 리뷰 항목을 판단하고, 항목마다 판정 객체(verdict)의 `feedback`에 id를 적는다.
- 문서화 리뷰는 팀장이 request 전환된 ticket을 리뷰할 때 확인하는 것 중 담당자의 기록 습관에 관한 항목이다.
- 항목과 하위 기준표는 work type 검수 파일의 "문서화 리뷰" 절에 있다.
- 판단에 사용하는 수치는 precheck.json의 `docFacts`에 있다.
- 항목의 판단은 checks의 criteria에 적는다(이 파일의 "하위 기준 판정(criteria) 작성" 절).

- `feedback`에는 `id`와 `request`만 적는다. `request`는 항목마다 있어야 한다(`schemas/agent-output.json`).
- `request`는 그 문서화 리뷰 항목의 criteria에 fail이 하나라도 있을 때 담당자에게 보낼 요청 한 문장으로 적는다.
  - 그 밖에는 빈 문자열(`""`)로 둔다.
  - 어떤 하위 기준이 fail인지 알 수 있게 빠진 것을 구체적으로 적는다.
- 문서화 리뷰의 요청 문장은 `requests`에 넣지 않는다(`feedback[].request`에만 적는다). 결과 요약(`tasks[].comment`)에도 넣지 않는다.

---

## 검수 결과 코드값의 공통 기준

검수 결과 코드값(`verdict.verdict`)에는 pass, fix, escalate 중 하나를 적는다. 괄호 안은 검수 comment와 TL;DR에 나가는 검수 결과 이름이다.
검수 결과 코드값은 문서화 리뷰 항목을 빼고 정한다. 문서화 리뷰 결과의 반영은 apply.py가 한다(`scripts/src/jira/verdict.py`의 `recheck_verdict`).
관찰 모드(`JIRA_DOC_GATE=false`)에서는 문서화 리뷰 항목을 검수 결과에 반영하지 않는다.
게이트 모드(`JIRA_DOC_GATE=true`)에서는 문서화 리뷰 항목에 fail이 있으면 통과를 보류로 바꾼다(`scripts/src/jira/issue.py`의 `apply_issue`).

- pass(통과): 아래 두 가지를 모두 만족한 경우다.
  - 완료 판단 기준(work type 검수 파일, Task는 `prompts/types/task/deliverables.md`)을 충족함
  - 필수 검사가 모두 pass 또는 n/a임
    - 필수 검사는 "공통 검사 항목" 표와 work type 검수 파일의 검사 항목 표에서 "보류" 또는 "검토 요청"으로 이어지는 항목이다.
- fix(보류): 담당자가 고칠 수 있는 경우다. 무엇을 어디에 남기면 되는지 requests에 적는다.
- escalate(검토 요청): 팀장 판단이 필요한 경우다. 근거가 서로 모순되면 work type과 관계없이 escalate로 정한다.
- 세 코드값의 work type별 조건은 work type 검수 파일의 "검수 결과" 절에 있다.
- R4 요청 문장은 requests에 적지 않는다.
  - R4가 fail이고 검수 결과가 보류이면 apply.py가 R4 요청 문장을 requests에 넣기 때문이다(`scripts/src/jira/issue.py`의 `apply_issue`).
  - R4 요청 문장은 stop의 사유를 "stop 사유:"로 시작하는 comment로 남긴 뒤 다시 request 전환을 하라는 문장이다.
- B3, B4, I3의 검사 결과나 R2의 link 하위 기준이 fail이면(apply.py가 criteria로 계산한 값) apply.py가 통과를 보류로 바꾼다(`scripts/src/jira/issue.py`의 `apply_issue`).
  - CI agent가 통과로 정했어도 같다.
- R5가 fail이면 아래 순서로 검수 결과를 정하고 적는다.
  - 설명 기준 fail인 첨부가 하나라도 있으면 보류로 정한다.
    - 내용 기준 fail이 함께 있어도 같다.
    - 담당자가 설명을 추가하면 고칠 수 있기 때문이다.
    - requests에 설명을 추가할 곳을 적는다.
      - 어느 comment(날짜)의 어느 첨부(파일 이름)인지 적는다.
    - 설명에 담을 것(무엇을 보여 주는지와 그 결과)도 함께 적는다.
    - 내용 기준 fail인 첨부가 있으면 설명과 첨부 내용의 차이도 적는다.
      - 적는 곳은 requests와 결과 요약(tasks[].comment)이다.
  - 설명 기준 fail이 없고 내용 기준 fail이 있으면 검토 요청으로 정한다.
    - R5 밖의 보류 조건이 있어도 같다.
    - 설명과 첨부 내용이 다른 것은 근거가 서로 모순되는 경우이기 때문이다.
    - 보류 조건의 요청은 requests에 함께 적는다.
    - 설명과 첨부 내용의 차이를 쟁점으로 적는다.
      - 결과 요약(tasks[].comment)에 적는다.
      - Slack 요점(verdict.slack)에도 적는다.
