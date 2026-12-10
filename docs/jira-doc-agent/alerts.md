# jira-doc 알림 체계

jira-doc의 알림은 즉시, 주간, 월간, 분기, 연간의 다섯 주기로 나간다.
담당자도 받는 알림은 Jira comment와 연동 채널로 간다.
팀장만 받는 알림은 팀장 채널로 간다.

- 알림은 스크립트가 만든다.
  - 예외: 검수 뒤 Slack 알림의 요점은 CI agent가 작성한다.
    - 요점과 작성 주체: "Slack 알림 메시지 구조" 절
  - 만드는 곳: `scripts/src/jira/`, `scripts/src/jira/report/`
  - F2 stop 사유 요청 comment만 Jira Automation이 만든다.
- 이 문서의 동작 흐름과 실행 모드는 `docs/jira-doc-agent/README.md`에 있다.

## 용어

이 문서는 아래 용어를 한 이름으로만 사용한다.

- 연동 채널: secret `SLACK_WEBHOOK_URL`의 Slack 채널
  - 담당자와 팀장이 함께 받는 Slack 알림이 간다.
- 팀장 채널: secret `SLACK_LEAD_WEBHOOK_URL`의 Slack 채널
  - 팀장만 받는 알림이 간다.
  - secret이 없으면 팀장 채널 알림을 보내지 않는다.
    - Summary 탭에는 전송 결과 행만 남긴다.
    - 예외: 보고 모드의 실패 알림은 Summary 탭에 본문도 남긴다(`scripts/apply.py`의 `failure_notice`).
    - 알림 본문은 남기지 않는다(`scripts/apply.py`의 `main`, `scripts/src/jira/issue.py`의 `slack_token_expiry`).
- 반려: ticket이 ready-to-done에서 In Progress로 전환된 일
- 반려 cycle: 반려 뒤 다시 request 전환되어 검수를 받는 한 번의 순환
- Claude 사용량: CI agent 실행의 토큰 수와 API 환산 비용
  - API 환산 비용: claude CLI가 계산한 `total_cost_usd` 값
  - Team plan에서는 이 비용이 청구되지 않는다.
    - 대신 토큰(인증 키)을 발급한 사람의 좌석 사용량 한도를 소모한다(`docs/jira-doc-agent/README.md`의 "설치" 절 표).
- 토큰(인증 키): Jira, GitHub, Claude에 접근하는 인증 키
  - Claude 사용량의 토큰과 구분하려고 늘 "(인증 키)"를 붙인다.
- 정기 보고 메시지: 보고 모드가 매월 팀장 채널로 보내는 Slack 메시지
  - 월간 묶음: 매달 붙는 항목 묶음
  - 분기 묶음: 1·4·7·10월 메시지에 붙는 지난 분기 항목 묶음
  - 연간 묶음: 1월 메시지에 붙는 지난해 항목 묶음
- ❌: 검사 표 결과 칸의 "❌ 보완 필요"(`scripts/src/constant/check.py`의 `RESULT_KO`)

## 주기별 알림

| 주기 | 알림 | 게시 위치 | 받는 사람 | 만드는 곳 |
|---|---|---|---|---|
| 즉시 | F2 stop 사유 요청 comment | Jira comment | 담당자 | Jira Automation F2 |
| 즉시 | 검수 comment | Jira comment | 통과와 보류는 담당자, 검토 요청은 팀장 | `review_comment` |
| 즉시 | 문서화 리뷰 comment(관찰 모드) | Jira comment | 팀장 | `doc_review_comment` |
| 즉시 | 검수 뒤 Slack 알림 | 연동 채널 | 팀장 | `review_slack_text` |
| 즉시 | 팀장 확인 결과 알림 | 연동 채널 | 담당자 | `apply_decision`, `decision_slack_text` |
| 즉시 | 실패 알림 | 연동 채널(보고 모드의 실패는 팀장 채널) | 팀장 | `failure_slack_text`, `run_failure_slack_text` |
| 주간 | 주간 점검 메시지(R4, A1, A3) | 연동 채널 | R4, A1은 담당자, A3는 팀장 | `slack_weekly`, `weekly_lines` |
| 주간 | 토큰(인증 키) 만료 알림 | 팀장 채널 | 팀장 | `slack_token_expiry`, `token_expiry_text` |
| 월간 | 정기 보고 메시지의 월간 묶음 | 팀장 채널 | 팀장 | `scripts/src/jira/report/run.py`의 `run_report` |
| 분기 | 정기 보고 메시지의 분기 묶음 | 팀장 채널 | 팀장 | 같음 |
| 연간 | 정기 보고 메시지의 연간 묶음 | 팀장 채널 | 팀장 | 같음 |

- 만드는 곳 칸의 함수는 따로 적지 않으면 `scripts/src/jira/` 아래 모듈에 있다.
- 팀장 확인 결과 알림은 팀장의 전환 때 나간다.
  - F4가 확인 결과 알림 모드를 실행하고, 그 실행에서 apply.py가 보낸다.
  - 대상 전환: Done(통과), In Progress(보류)
  - 본문은 상태 변경 결과만 담는다.
    - 팀장 확인 결과(통과, 보류)
    - 상태 변경(`ready-to-done → Done` 또는 `ready-to-done → In Progress`)
    - ticket 링크
  - 팀장 계정이 한 전환이 아니면 보내지 않는다(`scripts/src/jira/issue.py`의 `apply_decision`).
  - variable `JIRA_LEAD_ACCOUNT_ID`가 비면 보내지 않고 Summary 탭에 경고를 남긴다.
  - 같은 전환은 한 번만 알린다.
    - 알린 전환 시각을 jira-doc 기록의 `lastDecisionAt`에 남긴다.
- 주간 알림은 매주 수요일 09:00 KST cron으로 나간다(`.github/workflows/jira-doc.yml:14`).
- 정기 보고 메시지는 매월 1일 09:00 KST cron으로 나간다(`.github/workflows/jira-doc.yml:15`).
  - 추정: 실제 발송은 4–5시간 늦을 수 있다.
    - 근거: 주간 점검 cron 3회의 시작 시각(`gh run list --workflow jira-doc.yml`)
      - 2026-09-23–2026-10-07 실행의 시작 시각: 04:06Z–05:13Z
- 누락 알림 comment는 2026-10 알림 체계 재구성 때 없앴다.
  - ticket 키 없이 실행한 정리 모드가 게시하던 comment다.
  - 근거: commit `b9a7e28`의 `scripts/apply.py`의 `apply_alerts`
  - 같은 누락 항목은 주간 점검 메시지로 알린다.

## 받는 사람별 알림과 할 일

- 담당자가 받는 알림과 할 일은 아래와 같다.
  - F2 stop 사유 요청 comment: 중단 이유와 재시작 시점을 남긴다.
  - 팀장 확인 결과 알림(보류): 검수 comment의 요청대로 기록한다.
    - 그 뒤 다시 request 전환한다.
  - 팀장 확인 결과 알림(통과): 할 일이 없다.
  - 주간 점검 메시지(R4, A1): 사유나 진행 상황을 남긴다.
    - 멈춘 ticket이면 stop 전환으로 Backlog에 보낸다.
- 팀장이 받는 알림과 할 일은 아래와 같다.
  - 검수 뒤 Slack 알림과 검수 comment: ticket을 확인하고 직접 전환한다.
    - 전환하면 F4가 담당자에게 팀장 확인 결과 알림을 보낸다.
    - 통과: Done으로 전환한다.
    - 보류: In Progress로 전환한다.
    - 검토 요청: In Progress나 Done으로 전환한다.
  - 문서화 리뷰 comment: 담당자의 기록 습관을 확인한다.
  - 실패 알림: `docs/jira-doc-agent/README.md`의 "실패 처리" 절에 따라 원인을 찾고 다시 실행한다.
    - 실패 알림은 ticket 실패 알림과 실행 실패 알림 두 가지다.
      - 두 알림의 정의는 README의 "실행 실패 알림(5단계)" 절에 있다.
  - 주간 점검 메시지(A3): 머문 ticket을 확인하고 `end` 전환한다.
    - 보완이 필요하면 In Progress로 전환한다.
  - 토큰(인증 키) 만료 알림: "토큰(인증 키) 만료 알림" 절대로 갱신한다.
  - 정기 보고 메시지: 구두 피드백 대상 후보에게 구두 피드백을 한다.
    - 후보의 정의는 "구두 피드백 대상 후보와 개선 여부" 절에 있다.

## Slack 알림 메시지 구조

검수 뒤 Slack 알림, 팀장 확인 결과 알림, 주간 점검 메시지는 정해진 틀로 나간다.
스크립트가 틀을 채우고, CI agent는 검수 뒤 Slack 알림의 요점만 작성한다.

- 정기 보고 메시지의 틀은 "정기 보고 메시지" 절에 있다.
- 실패 알림과 토큰(인증 키) 만료 알림은 이 절에서 다루지 않는다.
- 스크립트는 위 세 메시지와 정기 보고 메시지에 아래 세 가지를 넣지 않는다.
  - 용어 풀이
  - 계산 방법
  - 받는 사람이 이미 아는 할 일 안내
- 용어의 뜻과 계산 방법은 이 문서에 둔다.
- 팀장 이름: variable `JIRA_LEAD_NAME`의 값
  - 스크립트가 실행할 때 환경 변수로 읽는다.
  - Jira에서 사용자 이름을 읽으면 2026-10-20 시험에서 실패했다.
    - 추정: `JIRA_API_TOKEN` 범위에 `read:jira-user`가 없기 때문이다.
    - 토큰 범위: `docs/jira-doc-agent/README.md`의 secret 표
  - 값이 비면 스크립트가 "팀장"으로 적는다.
    - 근거: `scripts/src/constant/slack.py`의 `LEAD_NAME_DEFAULT`
  - 스크립트는 팀장 이름 자리에 Slack 멘션을 넣지 않는다.
    - 멘션하면 팀장에게 알림이 가기 때문이다.
    - 근거: `scripts/src/jira/slack.py`의 `decision_slack_text`, `scripts/src/jira/report/message.py`의 `Report.todo_section`, `Report.agreement_section`

### 검수 뒤 Slack 알림

```text
{팀장 멘션} [{검수 결과}] <{ticket URL}|{키} {제목}>
• {요점}
<{검수 comment URL}|검수 comment>
```

- 요점: 검수 결과의 이유를 적는 글머리표 줄
- 스크립트가 요점을 아래 순서로 4줄까지 적는다.
  - 근거: `scripts/src/jira/slack.py`의 `review_slack_reasons`
  1. 스크립트가 검수 결과를 바꾼 이유의 짧은 꼴
     - 문구: `scripts/src/constant/slack.py`의 `SLACK_*` 상수
  2. Task의 달성 요약 줄(예: "예상 산출물 2개 중 2개 달성")
  3. CI agent가 작성한 `verdict.slack`(3개까지)
     - `verdict.slack`: CI agent 구조화 출력(`schemas/agent-output.json`)의 요점 필드
  4. R4 결과가 "늦게 기록"이면 "stop 사유 뒤늦게 작성"
     - 늦게 기록: stop 뒤 다음 상태 변경 전까지 사람 comment가 없고, 그 뒤에 "stop 사유:"로 시작하는 comment를 남긴 경우
     - 근거: `scripts/src/jira/precheck/history.py`의 `stop_events`
- 스크립트는 요점을 아래처럼 다룬다(`review_slack_reasons`).
  - `verdict.slack`이 비어 있고 검수 결과가 보류일 때만 보완이 필요한 검사 이름을 적는다.
    - 꼴: "보완 필요: {검사 이름}"(`scripts/src/constant/slack.py`의 `SLACK_CHECK_FIX`)
    - 예: "보완 필요: 진행 배경을 작성했는가"
  - 같은 문구는 한 번만 적는다.
- 스크립트는 요청 목록을 적지 않는다(`scripts/src/jira/slack.py`의 `review_slack_text`).
  - 요청 목록: 담당자에게 보내는 보완 요청(CI agent의 `requests`)
  - 요청 목록은 검수 comment에 있다.
- CI agent의 요점 작성 지시는 `prompts/review.md`에 있다.
  - 절 제목: "Slack 요점(verdict.slack) 작성"

### 팀장 확인 결과 알림

```text
{담당자 멘션} [{팀장 이름} 확인: {통과|보류}] <{ticket URL}|{키} {제목}>
• {Done|In Progress}로 이동
```

- 만드는 곳: `scripts/src/jira/slack.py`의 `decision_slack_text`

### 주간 점검 메시지

```text
[{날짜} 전달사항] {멘션 목록}

*{검사별 목록 제목}* {n}건 — {조치}
    • <{ticket URL}|{키} {제목}> {담당자} · {경과}
```

- 만드는 곳: `scripts/src/jira/slack.py`의 `weekly_lines`
- 검사별 목록: 같은 검사 ID의 알림을 모은 줄들
- 검사별 목록의 제목, 조치, 경과는 아래와 같다.
  - 근거: `scripts/src/constant/slack.py`의 `ALERT_SECTIONS`

| 검사 ID | 검사별 목록 제목 | 조치 | 경과 |
|---|---|---|---|
| R4 | stop 사유 미기재 | 없음 | `stop 뒤 n일` |
| A1 | 영업일 기준 5일 이상 활동 없음 | `업데이트 요망` | `활동 없이 n영업일` |
| A3 | ready-to-done 영업일 기준 3일 이상 대기 | `팀장: done 또는 In Progress 전환` | `대기 n영업일` |

- 스크립트는 검사별 목록을 아래처럼 적는다(`weekly_lines`).
  - 조치가 없으면 검사별 목록 제목 뒤 " — "도 적지 않는다.
  - A3의 담당자 자리에는 담당자 이름과 팀장 멘션을 함께 적는다.
- 경과는 아래처럼 센다(`scripts/src/jira/precheck/run.py`의 `run_scan`).
  - 영업일: 토요일과 일요일을 뺀 날(`scripts/src/jira/precheck/history.py`의 `business_days_since`)
  - stop 뒤 n일: stop 전환부터 지난 시간을 24시간 단위로 세고 나머지는 버린다.
  - 활동 없이 n영업일: 마지막 활동 다음 날부터 주간 점검 실행일까지의 영업일 수
    - 마지막 활동: 아래 네 기록 중 가장 늦은 시각
      - 사람 comment(jira-doc이 남긴 comment 제외), In Progress 전환, ticket 생성, sub-task 갱신
    - sub-task 갱신: 상위 ticket에 딸린 sub-task마다의 Jira `updated` 값
      - `scripts/src/jira/collect.py`의 `collect_scan`이 이 값을 모두 `ctx/_scan/<ticket 키>.json`의 `subtaskUpdated` 목록에 저장한다.

## 정기 보고 메시지

정기 보고 메시지는 월간, 분기, 연간 묶음을 묶음마다 따로 보낸다.
메시지 안의 묶음(이하 "메시지 절")은 굵은 제목 줄로 나누고, 제목 앞에 1부터 차례로 번호를 붙인다.
- 메시지 절 이름은 그 메시지 절의 값이 센 대상으로 짓는다(예: 팀 ticket 진행, 팀 검수 결과).
  - 근거: `scripts/src/jira/report/message.py`의 `Report.assemble`

- 보고 대상 달은 실행한 날의 전월이다.
  - 이 절과 메시지의 "이번 달"은 대상 달, "지난달"은 대상 달의 전월, "다음 달"은 대상 달의 다음 달이다.
  - Actions 수동 실행(mode `report`)에 `month`(`YYYY-MM`)를 넣으면 그 달로 만든다.
- 시험 ticket은 집계에서 뺀다(`scripts/src/jira/report/fetch.py`의 `collect`).
  - 시험 ticket: 제목이 아래 머리말로 시작하는 ticket
    - `[jira-doc 테스트]`, `[jira-doc 시험]`, `[automation 테스트]`
    - 머리말 목록: `scripts/src/constant/jira.py`의 `TEST_TITLE_PREFIXES`
  - 주간 점검 메시지에서는 빼지 않는다.
- 묶음마다 Slack 메시지 하나를 보낸다(`scripts/src/jira/report/message.py`의 `Report.messages`).
  - 월간 묶음: 매달
  - 분기 묶음: 대상 달이 3, 6, 9, 12월
  - 연간 묶음: 대상 달이 12월
- 줄마다 50자 이내로 적는다(`scripts/src/jira/report/text.py`의 `LINE_MAX`).
  - 목록 기호, 들여쓰기, Slack 링크 문법(`<url|`, `>`)은 세지 않는다.
  - 아래 세 가지 줄은 제목, 검사 이름, 담당자 이름을 자르지 않으려고 상한에서 뺀다.
    - 넘어온 ticket 목록 줄
    - 구두 피드백 대상과 지난달 피드백 대상 개선 여부의 검사 줄
    - 팀원별 검수 결과 표의 행
  - 상태별 수처럼 ", "로 잇는 값이 50자를 넘으면 다음 줄로 넘긴다(`text.py`의 `_wrap`).
  - 새 ticket의 진행 중 상태별 수 줄은 2줄까지 적고, 넘으면 뒤 상태를 "외 n종"으로 줄인다(`message.py`의 `NEW_STATUS_LINES`).
- 메시지 줄 수에는 상한이 없다(`Report.assemble`).
  - 팀원별 검수 결과 표에 대상 담당자를 모두 적기 위해서다.
    - 대상 담당자: "팀원별 검수 결과 표" 항목("표기" 절)
  - 대상 달 2026-11 보고까지는 40줄 상한 때문에 담당자 일부를 "외 n명"으로 줄였다.
    - 근거: 2026-12-01에 팀장 채널로 받은 2026-11 월간 보고("외 4명")
- 메시지에는 값 위주로 적고, 지표의 뜻은 이 문서에 둔다.
  - 메시지 끝 줄은 이 문서의 링크다(`message.py`의 `DEF_LINE`).

### 묶음별 절

| 묶음 | 메시지 절(순서대로) |
|---|---|
| 월간 | {팀장 이름} 할 일, 판정 일치율, 팀 ticket 진행, 팀 검수 결과, 팀원별 검수 결과, Claude 사용량 |
| 분기 | 판정 일치율, KR 진행, 팀 검수 결과, 팀원별 검수 결과, Claude 사용량 |
| 연간 | 판정 일치율, 팀 검수 결과, 팀원별 검수 결과, Claude 사용량 |

- 메시지 절마다 적는 값은 아래와 같다.
  - 근거: `message.py`의 `Report.monthly_message`, `quarterly_message`, `yearly_message`

| 메시지 절 | 월간 | 분기 | 연간 |
|---|---|---|---|
| {팀장 이름} 할 일 | ready-to-done ticket 목록, 구두 피드백 대상 후보, 지난달 피드백 대상 개선 여부(지적 항목별) | 없음 | 없음 |
| 판정 일치율 | 이번 달 값과 최근 20건 값, request 전환 뒤 상태 변경까지 | 이번 분기 값과 최근 20건 값, 검토 요청 비율, request 전환 뒤 상태 변경까지 | 연간 값과 분기별 값 |
| 팀 ticket 진행 | 지난달에서 넘어온 ticket, 이번 달에 만들어진 ticket, 다음 달로 넘어갈 ticket | 없음 | 없음 |
| KR 진행 | 없음 | KR별 하위 Task의 done 수와 결과 산출물 달성률 | 없음 |
| 팀 검수 결과 | 첫 검수 통과율(전월 값 함께), 최대 검수 반복 횟수, stop 사유 기록률 | 검사 ID별 ❌ 상위 5개, 첫 검수 통과율, 최대 검수 반복 횟수 | 첫 검수 통과율(분기별 값), ❌ 상위 3개 검사 ID의 분기별 만족률 |
| 팀원별 검수 결과 | 담당자별 첫 검수 통과율, 최대 검수 반복 횟수, 업데이트 없는 기존 ticket 수 | 담당자별 첫 검수 통과율, 최대 검수 반복 횟수, stop 사유 기록률 | 담당자별 첫 검수 통과율, 최대 검수 반복 횟수 |
| Claude 사용량 | API 환산 비용(전월 비용과 증감, 사용량 많음 표시), 자동 검수 소요 시간, 비용 상위 ticket | 월간과 같음(전 분기 대비, 사용량 많음 표시 없음) | 월간과 같음(전년 대비, 분기별 비용 추가, 사용량 많음 표시 없음) |

- 판정 일치율 메시지 절의 제목 뒤에 "(CI agent 검수 결과와 {팀장 이름} 전환 비교)"를 붙인다.
- 토큰 종류별 수는 메시지에 적지 않고 Summary 탭에만 남긴다(`Report.summary_lines`).

### 월간 묶음의 틀

````text
*[{YYYY-MM} jira-doc 월간 보고]* {시작일}–{끝일}

*1. {팀장 이름} 할 일*
    • ready-to-done 전환 대기 {n}건
        ◦ <{ticket URL}|{키}> {담당자}, 대기 {n}영업일
    • 구두 피드백 대상 {n}명({담당자}, …)
        ◦ {키} 반려 {n}회
        ◦ {검사 이름}: ❌ {n}회
    • 지난달 피드백 대상({담당자}) 개선 여부
        ◦ {검사 이름}: ❌ {n}회 → 이번 달 {m}회 {✅|❌}
        ◦ {키} 반려 {n}회 → 이번 달 반려 2회 이상 ticket 없음 ✅

*2. 판정 일치율* (CI agent 검수 결과와 {팀장 이름} 전환 비교)
    • 이번 달 {x%(a/b건)}, 최근 20건 {x%(a/b건)}
    • {팀장 이름} 확인까지 걸린 시간: 중앙값 {n}시간({n}건)

*3. 팀 ticket 진행*
    • 지난달에서 넘어온 ticket {n}개
        ◦ 완료 {n}
            ‣ <{ticket URL}|{키}> {담당자}: {제목}
        ◦ 업데이트 있음 {n}
            ‣ <{ticket URL}|{키}> {담당자}: {제목}
        ◦ 업데이트 없음 {n}
            ‣ <{ticket URL}|{키}> {담당자}: {제목}
        ◦ Backlog·Deleted {n}
            ‣ <{ticket URL}|{키}> {담당자}: {제목}
    • 이번 달에 만들어진 ticket {n}개
        ◦ 이번 달 done {n}
        ◦ 진행 중 {n}: {상태} {n}, …
        ◦ Backlog {n}, Deleted {n}
    • 다음 달로 넘어갈 ticket {n}개(넘어온 {n}, 만들어진 {n})

*4. 팀 검수 결과*
    • 첫 검수 통과율 {x%(a/b건)} (전월 {x%})
    • 최대 검수 반복 {n}회({키})
    • stop 사유 기록률 {x%(a/b건)}

*5. 팀원별 검수 결과*
```
담당자  첫 검수 통과  최대 반복  업데이트 없음
{이름}  {x%(a/b)}     {n}회      {n}개
```

*6. Claude 사용량*
    • API 환산 금액 {n} USD (전월 {n} USD, {±n%})
    • 자동 검수 소요 시간 평균 {n}초({최소}–{최대}초, {n}건)
    • 비용 상위 ticket
        ◦ <{ticket URL}|{키}> {담당자} {n} USD
            ‣ {갈래} {n}, {갈래} {n}, …

지표 정의: <{이 문서 URL}|alerts.md>
````

- 만드는 곳: `scripts/src/jira/report/message.py`의 `Report.monthly_message`
  - 메시지 절을 만드는 메서드는 아래와 같다.
    - {팀장 이름} 할 일: `todo_section`
    - 판정 일치율: `agreement_section`
    - 팀 ticket 진행: `progress_section`
    - 팀 검수 결과: `review_section`
    - 팀원별 검수 결과: `member_section`
    - Claude 사용량: `claude_section`
    - KR 진행(분기): `kr_section`
- 메시지 제목은 묶음마다 아래와 같다. 스크립트가 굵게 적고 뒤에 대상 기간을 붙인다(`Report.assemble`).
  - 월간: `*[YYYY-MM jira-doc 월간 보고]*`
  - 분기: `*[YYYY Qn jira-doc 분기 보고]*`
  - 연간: `*[YYYY jira-doc 연간 보고]*`
- 메시지 절 사이와 끝 줄 앞에 빈 줄을 하나 둔다(`Report.assemble`).
- 메시지 절 안의 줄은 들여쓰기 한 단계(공백 4칸)의 "•", 그 하위 줄은 두 단계의 "◦", 그 아래 줄은 세 단계의 "‣"로 적는다(`Report.indent`).
  - code block 표, 빈 줄, 메시지 제목 줄, 끝 줄은 들여 쓰지 않는다.
  - 값 목록(상태별 수, 갈래별 횟수 등)을 이을 때 구분자는 ", "다.
    - 비용 상위 ticket 줄의 키, 담당자, 금액은 공백으로 잇는다.
  - "▪"는 Slack이 이모지로 바꿔 보여 주어 사용하지 않는다(commit `f6db52c`에서 "‣"로 바꿈).
  - 근거: `scripts/src/jira/report/text.py`의 `_item`, `_sub`, `scripts/src/constant/slack.py`의 `SLACK_INDENT`
- 메시지의 ticket 키는 모두 Jira ticket 링크로 적는다.
  - 대상: ready-to-done 목록, 넘어온 ticket 목록, 구두 피드백과 개선 여부의 반려 ticket, 최대 검수 반복, 비용 상위 ticket, KR 줄
  - Jira 주소(`JIRA_SITE_URL` 또는 Jira 서버 정보)가 없으면 키만 적는다(`text.py`의 `_link`).

### 표기

- 비율: `x%(a/b건)`
  - 예: `95.2%(20/21건)`. 21건 중 20건이라는 뜻이다.
  - 표 칸과 분기별 값은 단위 "건"을 뺀다(예: `55.6%(5/9)`, `text.py`의 `_cell`).
  - 분모가 0이면 `-`로 적는다.
    - 팀 검수 결과의 stop 사유 기록률은 분모가 0이면 "대상 없음"으로 적는다(`message.py`의 `review_section`).
- `-`: 대상 기간에 기록이 없음
- 괄호 안의 "(n건)": 그 값을 구한 표본 수
  - 예: {팀장 이름} 확인까지 걸린 시간의 "(5건)"은 팀장의 전환 5건
- `평균 390초(120–900초, 24건)`: 자동 검수 소요 시간의 평균
  - 괄호 안은 최소–최대와 request 전환 수다.
- `(전월 3.20 USD, +81%)`: 직전 기간 API 환산 비용과 그 대비 증감
  - 증감: (대상 기간 − 직전 기간) / 직전 기간 × 100을 정수로 반올림한 값
  - 직전 기간 기록이 없으면 "직전 기록 없음"으로 적는다.
- `(전월 33.3%)`: 전월 첫 검수 통과율
  - 전월 첫 검수가 없으면 "(전월 기록 없음)"으로 적는다(`review_section`).
- ready-to-done ticket 목록은 대기 영업일이 긴 순이다(`metrics.py`의 `lead_wait_tickets`).
  - 대기 영업일이 같으면 ticket 키가 짧은 것, 그다음 문자열 오름차순이다.
- 팀 ticket 진행(`message.py`의 `progress_section`, `metrics.py`의 `ticket_overview`)
  - 메시지의 "지난달에서 넘어온 ticket"은 기존 ticket, "이번 달에 만들어진 ticket"은 새 ticket이다.
    - 두 정의는 "ticket 현황과 팀장 확인 지표" 절에 있다. 아래에서는 기존 ticket, 새 ticket으로 부른다.
  - 기존 ticket인지는 대상 달 1일 0시의 상태로 정한다.
  - done, 진행 중, Backlog·Deleted 수는 대상 기간 끝(마지막 날 24시)의 상태로 센다.
    - 그래서 팀 ticket 진행 메시지 절의 값은 같은 달 보고를 언제 실행해도 같다.
  - 진행 중: 상태가 done, Backlog, Deleted가 아님
  - 기존 ticket은 아래 네 묶음으로 나누고, 묶음마다 수와 ticket 목록을 적는다.
    - 완료: 대상 기간 끝 상태가 done인 기존 ticket
    - 업데이트 있음: 대상 기간 끝 상태가 진행 중이고 업데이트가 있는 기존 ticket
    - 업데이트 없음: 대상 기간 끝 상태가 진행 중이고 업데이트가 없는 기존 ticket
    - Backlog·Deleted: 대상 기간 끝 상태가 Backlog나 Deleted인 기존 ticket. 0개면 묶음째 적지 않는다.
    - 업데이트는 "ticket 현황과 팀장 확인 지표" 절의 정의다.
  - ticket 목록은 한 줄에 ticket 하나를 `{키} {담당자}: {제목}`으로 적는다.
    - 순서는 ticket 키가 짧은 것, 그다음 문자열 오름차순이다.
    - 담당자가 없으면 "-"로 적는다.
    - 제목은 자르지 않고 모두 적는다. 그래서 이 줄은 50자 상한에서 뺀다.
    - 목록의 줄 수에는 상한이 없다.
  - 새 ticket 아래 줄: 이번 달 done, 진행 중(상태별 수), Backlog·Deleted의 수. ticket 목록은 적지 않는다.
  - 다음 달로 넘어갈 ticket: 다음 달 1일 0시에 기존 ticket 조건을 만족하는 ticket 수
    - 다음 달 보고의 "지난달에서 넘어온 ticket"과 같은 수다.
    - 괄호 안은 기존 ticket의 진행 중 수와 새 ticket의 진행 중 수다.
    - 대상 달 1일 0시에 done이나 Backlog였다가 대상 기간 끝에 진행 중인 ticket은 괄호에 "다시 열린 n"으로 덧붙인다(0이면 생략).
  - 상태별 수는 0개인 상태를 적지 않는다.
- 구두 피드백 대상 후보 줄(`todo_section`)
  - 조건 A, B의 정의는 "구두 피드백 대상 후보와 개선 여부" 절에 있다.
  - 머리 줄 `구두 피드백 대상 {n}명({담당자}, …)`: 후보 이름을 괄호에 적는다. 0명이면 괄호를 적지 않는다.
    - 이름 목록은 한 줄에 적고, 50자를 넘으면 뒤 이름을 "외 n명"으로 줄인다. 사람별 줄은 모두 적는다.
  - 후보가 1명이면 머리 줄 바로 아래에 아래 두 종류의 줄을 적는다.
    - `{키} 반려 {n}회, …`: 조건 A. ticket마다 대상 기간에 반려된 횟수. 조건 A가 없으면 이 줄은 없다.
      - 반려 ticket은 한 줄에 적고, 50자를 넘으면 뒤 ticket을 "외 n개"로 줄인다.
    - `{검사 이름}: ❌ {n}회`: 조건 B. 검사마다 한 줄이다.
      - ❌ 횟수: 그 검사가 대상 기간에 ❌인 횟수
      - 검사 이름: `scripts/src/constant/check.py`의 `CHECK_NAMES`
      - 검사 이름은 자르지 않고 모두 적는다. 그래서 이 줄은 50자 상한에서 뺀다.
  - 후보가 2명 이상이면 사람마다 `{담당자}: {키} 반려 {n}회` 줄(조건 A가 없으면 이름만)을 두고, 그 아래에 검사 줄을 둔다.
- 지난달 피드백 대상 개선 여부 줄(`todo_section`, `metrics.py`의 `followup`)
  - 지난달 후보마다 머리 줄 `지난달 피드백 대상({담당자}) 개선 여부`를 두고, 지난달 지적 항목마다 줄을 적는다.
    - 항목 줄이 50자를 넘으면 다음 줄(‣)로 넘긴다.
  - 항목의 판정은 "구두 피드백 대상 후보와 개선 여부" 절에 있다.
  - 지난달 후보가 없으면 "지난달 피드백 대상 없음"으로 적는다.
- 팀원별 검수 결과 표
  - Slack code block으로 적어 칸을 맞춘다(`text.py`의 `member_table`).
  - 칸 너비는 한글을 2칸으로 센다(`text.py`의 `_width`).
  - 대상 담당자: 대상 기간에 아래 기록이 하나 이상 있는 담당자(`metrics.py`의 `member_rows`)
    - 담당 ticket이 기존 ticket이나 새 ticket임
    - 첫 검수 comment, request 전환, 판정된 R4 행 중 하나가 있음
    - 월간 묶음은 기록이 없는 지난달 후보도 적는다.
  - 대상 담당자를 모두 이름 오름차순(대소문자 무시)으로 적는다.
  - 칸의 값은 담당자 ticket만으로 센 첫 검수 통과율, 최대 검수 반복 횟수, 업데이트 없는 기존 ticket 수(월간), stop 사유 기록률(분기)이다.
  - 표의 담당자 이름은 자르지 않고 모두 적는다(`text.py`의 `table_name`).
  - 칸 사이는 공백 두 칸이다(`text.py`의 `member_table`). 표 행은 50자 상한에서 뺀다.
  - 표 밖의 담당자 이름도 자르지 않는다(`text.py`의 `_name`). 그래서 이름이 긴 줄은 50자를 넘을 수 있다.
- 비용 상위 ticket 줄: `{키} {담당자} {API 환산 비용}`(`text.py`의 `top_ticket_lines`)
  - 그 아래 하위 줄에 갈래별 횟수를 `{갈래} {횟수}, …`로 적는다.
  - 갈래는 "Claude 사용량 네 갈래" 절의 이름이고, 0회인 갈래는 적지 않는다.
  - 갈래 줄이 50자를 넘으면 다음 줄로 넘긴다. 갈래를 줄이지 않는다.
- 분기 묶음의 KR 줄: `{KR 키}: done {n}개, 달성률 {x%(m/n개)}`(`message.py`의 `kr_section`)
  - KR(Key Result): Jira work type이 KR인 ticket. 팀 목표의 핵심 결과를 담고, 그 아래 Task의 상위 ticket이다.
  - 결과 산출물 달성률: 달성한 예상 산출물 m개 / 예상 산출물 n개
  - KR 줄은 5개까지 적고, 나머지는 "외 n개"로 적는다(`message.py`의 `KR_MAX`).
- 메시지에는 검사 ID(예: T6)를 적지 않고 검사 이름을 적는다(`scripts/src/constant/check.py`의 `CHECK_NAMES`).
  - 검사 ID만 보고는 무엇을 검사했는지 바로 알 수 없다는 팀장 요청(2026-12-07)을 따랐다.
  - 분기 묶음의 ❌ 상위 검사와 연간 묶음의 분기별 만족률도 검사마다 한 줄에 검사 이름을 적는다.
  - 검사 이름이 없는 검사 ID는 ID를 그대로 적는다.

### 지표의 뜻

- 첫 검수 통과율: ticket별 첫 검수 comment 중 통과인 비율
  - 대상: 대상 기간에 작성된 첫 검수 comment
- stop 사유 기록률: 검수 comment의 R4 행 중 만족 비율
  - 대상: 대상 기간 검수 comment. 해당 없음은 뺀다.
- 검토 요청 비율: 검수 comment 중 검수 결과가 검토 요청인 비율
- 만족률: 검사 ID별로 해당 없음을 뺀 검사 표 행 중 만족인 비율
- KR: "표기" 절의 KR 줄 항목에 있다.
- 결과 산출물 달성률: 결과 산출물 구역의 달성 요약 줄을 합산한 값
  - 줄 꼴: `예상 산출물 n개 중 m개 달성`(`scripts/src/jira/comment.py`의 `deliverables_wiki`가 만듦)
- 아래 넷은 "ticket 현황과 팀장 확인 지표" 절에 있다.
  - ticket 현황, 최대 검수 반복 횟수
  - ready-to-done ticket, request 전환 뒤 상태 변경까지
    - 메시지에는 request 전환 뒤 상태 변경까지를 "{팀장 이름} 확인까지 걸린 시간"으로 적는다.
- 구두 피드백 대상 후보와 개선 여부는 "구두 피드백 대상 후보와 개선 여부" 절에 있다.
- Claude 사용량 메시지 절의 지표는 이 문서의 "Claude 사용량 지표" 절에 있다.
- 아래 상한은 메시지 길이를 줄이려는 값이다.
  - 비용 상위 ticket 3개(`text.py`의 `TOP_TICKETS`)
  - 분기 묶음의 ❌ 상위 검사 ID 5개(`message.py`의 `TOP_QUARTER`)
  - 연간 묶음의 ❌ 상위 검사 ID 3개(`message.py`의 `TOP_YEAR`)
- Summary 탭에는 팀 합계만 남긴다.
  - 담당자 이름과 담당자별 수치, 구두 피드백 대상 후보는 남기지 않는다.
  - 이유는 "중복 방지와 멘션 규칙" 절의 Summary 탭 항목과 같다.

## 지표 정의

정기 보고 메시지의 지표는 아래 절의 정의를 따른다. `scripts/src/jira/report/`가 Jira 기록과 jira-doc 기록으로 계산한다.

### ticket 현황과 팀장 확인 지표

- 기존 ticket: 아래 두 조건을 모두 만족하는 ticket
  - 대상 달 1일 0시(한국 시간) 전에 만들어짐
  - 그 시각의 상태가 done, Backlog, Deleted가 아님
- 1일 0시의 상태는 Jira 변경 이력으로 되돌려 구한다.
  - 그 시각 전 마지막 상태 변경이 있으면 그 도착 상태
  - 없으면 그 시각 뒤 첫 상태 변경의 출발 상태
  - 상태 변경이 없으면 지금 상태
- 업데이트: 대상 기간 안에 아래 기록이 하나 이상 있음
  - 사람 comment(jira-doc이 남긴 comment 제외)
  - description 수정(결과 산출물 구역 밖이 바뀐 경우만)
    - jira-doc이 고치는 결과 산출물 구역은 사람의 업데이트로 세지 않는다.
    - jira-doc 계정이 팀장 계정이라 수정한 사람으로는 구분할 수 없다.
  - 상태 변경
  - sub-task 기록: sub-task 생성, 사람 comment, 상태 변경, description 수정
    - 사람 comment와 description 수정은 위 두 항목과 같은 기준으로 센다.
    - 근거: `scripts/src/jira/report/fetch.py`의 `fetch_subtasks`
  - PR 추가(제목에 ticket 키가 있는 PR 생성)
    - PR 검색이 실패하면 PR 추가는 업데이트에서 빼고 메시지에 한 줄로 알린다.
- 업데이트 없는 기존 ticket은 대상 기간 끝의 상태 이름별로 센다.
  - 예: ready-to-done이면 팀장 확인을 기다리는 ticket이다.
  - 예: In Progress이면 담당자가 진행하지 않은 ticket이다.
- 새 ticket: 대상 기간에 만들어진 ticket. 대상 기간 끝의 상태별 수를 적는다.
  - 2026-12-07 전에는 실행할 때의 상태로 셌다(commit `b33fdff`의 `metrics.py` `ticket_overview`가 `t.status`를 읽음).
    - 그래서 같은 2026-11 보고의 새 ticket done 수가 2026-12-01 실행에서 13, 2026-12-07 실행(Actions 47768920709)에서 14였다.
- 최대 검수 반복 횟수: ticket 하나의 대상 기간 request 전환 횟수 중 최댓값
  - 그 ticket 키를 함께 적는다.
  - 팀원별 값은 그 담당자 ticket 중 최댓값이다.
- ready-to-done ticket: ready-to-done 상태인 ticket 수
  - 대상 기간 끝의 상태로 센다.
  - 진입 뒤 가장 오래 머문 영업일 수를 함께 적는다.
  - 셈하는 끝은 대상 기간 끝과 실행 시각 중 이른 시각이다.
    - 달 중간에 수동 실행해도 아직 오지 않은 날을 세지 않는다.
- request 전환 뒤 상태 변경까지: 머문 시간의 중앙값
  - 대상: 팀장 계정이 ready-to-done에서 전환한 경우
  - 머문 시간: 마지막 ready-to-done 진입부터 그 전환까지
  - 자동 보류 전환은 뺀다.
    - 자동 보류 전환: 보류 검수 뒤 apply.py가 In Progress로 되돌린 전환
    - 기준: 전환 직전 검수 comment에 "상태를 in-progress로 되돌림"이 있음
    - 판정 일치율과 같은 기준이다(`scripts/src/jira/report/fetch.py`의 `AUTO_HOLD_NOTE`).
- 담당자는 지금 담당자로 센다. 담당자 변경 이력은 반영하지 않는다.

### Claude 사용량 네 갈래

- 한 달 Claude 사용량을 실행 종류별 네 갈래로 나눈다.

| 갈래 | 실행 | 원인 |
|---|---|---|
| 첫 검수 | ticket의 첫 request 전환에 따른 검수 | done 전환 ticket 수 |
| 반려 cycle 재검수 | 두 번째 이후 request 전환에 따른 검수 | 담당자의 문서화 |
| 재실행·실패 | 3-R 재실행이 있었던 실행, 반영에 실패한 실행, 같은 request 전환을 다시 검수한 실행 | CI agent 쪽 문제, 수동 재실행 |
| 정리 모드 | F3 정리 | 팀장·담당자의 F3 버튼 요청 |

- 같은 request 전환의 재검수는 조건이 있을 때만 재실행·실패로 센다.
  - 조건: 앞서 반영에 성공한 실행이 있음(`scripts/src/jira/report/parse.py`의 `mark_reruns`)
  - 앞선 실행이 모두 반영 실패이면 첫 성공 실행은 원래 갈래로 센다.

- 월 합계는 실행 날짜(한국 시간) 기준으로 센다.
- 사용량 많음은 아래 두 조건을 모두 만족할 때다.
  - 이번 달 API 환산 비용이 전월의 1.5배 이상
  - 전월 검수 실행이 10건 이상
    - 전월 실행이 적으면 조금만 늘어도 1.5배를 넘기 때문이다.
- 판정 기준은 토큰 수가 아니라 API 환산 비용이다.
  - 토큰 종류마다 단가가 달라 토큰 수 합계로는 비교하기 어렵다.
  - 토큰 수는 Summary 탭에 종류별로 적는다.
- 사용량 많음 판정은 월간 묶음의 API 환산 비용 줄에 "사용량 많음"으로 표시한다.
  - 판정 근거는 Summary 탭에 남긴다.
- 사용량 기록은 2026-10-15 10:49(한국 시간)부터 있다.
  - 근거: `runs`를 남기는 `add_run`이 PR #23으로 main에 들어간 시각
  - 그래서 사용량 많음의 첫 판정은 2027년 1월 메시지(12월 대 11월)다.

### Claude 사용량 지표

- 자동 검수 소요 시간: request 전환부터 첫 검수 comment까지 걸린 시간
  - request 전환마다 재고, 평균과 최소–최대를 초로 적는다.
  - 다음 request 전환 전에 검수 comment가 없으면 뺀다.
  - CI agent의 처리 시간이라 Claude 사용량 메시지 절에 둔다.
  - `metrics.md`의 J4(피드백 대기 시간)와 같은 계산이다.
- API 환산 비용 줄: 대상 기간 실행의 API 환산 비용 합
  - 메시지에는 줄 이름을 `API 환산 금액`으로 적는다.
  - 직전 기간 대비 증감을 함께 적는다.
  - 직전 기간: 월간은 전월, 분기는 전 분기, 연간은 전년
- 토큰: 대상 기간 실행의 토큰 수를 종류별로 합한 값
  - Team plan 사용 한도는 토큰 수로 공개되지 않아 비율을 적지 않는다.
    - 근거: https://support.claude.com/en/articles/9266767-what-is-the-team-plan

| 종류 | 메시지 표기 | 뜻 |
|---|---|---|
| input | input | cache에 저장하지도, cache에서 읽지도 않은 입력 토큰 |
| output | output | CI agent가 만든 출력 토큰 |
| cacheWrite | cache 쓰기 | 이번 요청에서 cache에 새로 저장한 입력 토큰 |
| cacheRead | cache 읽기 | 앞 요청이 저장한 cache에서 다시 읽은 입력 토큰 |

- 표의 뜻은 API 응답 사용량 필드의 정의를 옮긴 것이다.
  - 근거: https://platform.claude.com/docs/en/build-with-claude/prompt-caching.md "Tracking cache performance"
  - 원문: `cache_creation_input_tokens: Number of tokens written to the cache when creating a new entry.`
  - 원문: `cache_read_input_tokens: Number of tokens retrieved from the cache for this request.`
- 추정: CI agent는 턴마다 지시 파일과 읽은 ticket 기록을 다시 보낸다.
  - 처음 보낸 부분은 cache 쓰기로 잡힌다.
  - 다음 턴에 다시 보낸 같은 부분은 cache 읽기로 잡힌다.
- 단가는 종류마다 다르다(`claude-sonnet-5-5`, USD/100만 토큰).
  - input 2, output 10, cache 쓰기 2.5–4, cache 읽기 0.1
  - 근거: `~/.claude/scripts/prices.json`(2026-10-12 가격 페이지에서 옮긴 값)
- 비용 상위 ticket: API 환산 비용 합이 큰 ticket 3개(`scripts/src/jira/report/text.py`의 `top_ticket_lines`)
  - 대상 기간 실행만 합한다.
  - 같은 비용이면 ticket 키 순이다.
  - 갈래별 횟수: 비용 상위 ticket마다 대상 기간 실행을 "Claude 사용량 네 갈래"로 센 횟수
    - 0회인 갈래는 적지 않는다.

### 구두 피드백 대상 후보와 개선 여부

- 구두 피드백 대상 후보는 담당자 단위로 매달 고른다.
  - 조건 A: 한 ticket이 그 달에 반려 2회 이상
  - 조건 B: 같은 검사 ID가 그 달에 ❌ 2회 이상
    - 그 담당자 ticket의 검수 comment와 문서화 리뷰 comment를 센다.
  - A 또는 B를 만족하면 후보다.
- 후보마다 근거로 ticket 키와 반려 횟수, 검사 ID와 ❌ 횟수를 적는다.
- 지난달 피드백 대상 개선 여부는 지난달 후보의 지적 항목마다 이번 달 기록으로 정한다(`metrics.py`의 `followup`).
  - 그래서 팀장이 피드백 기록을 따로 남기지 않는다.
  - 조건 B 항목: 지난달 지적 검사 ID마다 한 항목이다.
    - 꼴: `{검사 이름}: ❌ {지난달 n}회 → 이번 달 {m}회 ✅|❌`
    - m은 지난달 후보의 ticket에서 이번 달 검수 comment와 문서화 리뷰 comment에 그 검사 ID가 ❌인 횟수다.
    - m이 0이면 ✅, 1 이상이면 ❌다.
  - 조건 A 항목: 지난달 반려 ticket을 한 항목에 모은다.
    - 지난달 반려 ticket이 50자를 넘으면 뒤 ticket을 "외 n개"로 줄인다.
    - 지난달 후보의 ticket 중 이번 달 반려 2회 이상인 ticket이 없으면 ✅다. 뒤 문구는 "이번 달 반려 2회 이상 ticket 없음"이다.
    - 있으면 ❌다. 뒤 문구는 반려가 가장 많은 ticket 하나의 "이번 달 {키} 반려 n회"다.
  - 지난달 후보의 ticket에 이번 달 검수 comment와 문서화 리뷰 comment가 둘 다 없으면, 항목마다 ✅·❌ 대신 "-(이번 달 검수 없음)"으로 적는다.
  - 2026-12-07 전에는 지난달 후보마다 아래 네 값 중 하나를 적었다(commit `b33fdff`의 `metrics.py` `followup`).
    - 재발: 지적 검사 ID 중 하나가 이번 달에 다시 ❌
    - 개선: 재발이 없고 첫 검수 통과율이 지난달보다 높음
    - 유지: 재발과 개선이 아닌 경우
    - 판단 불가: 이번 달 검수가 없음
  - 실제 구두 피드백 여부는 반영되지 않는다.
    - 결과는 "후보로 알린 뒤의 변화"로 해석한다.

### 판정 일치율

- 판정 일치율은 CI agent의 검수 결과와 팀장 전환을 비교해 구한다.

| CI agent의 검수 결과 | 팀장이 Done 전환 | 팀장이 In Progress 전환 |
|---|---|---|
| 통과 | 일치 | 불일치 |
| 보류 | 불일치 | 일치 |
| 검토 요청 | 일치율에서 뺌 | 일치율에서 뺌 |

- 팀장 계정이 한 전환만 센다.
  - 전환한 사람은 Jira 변경 이력(changelog)의 작성자로 확인한다.
  - 담당자가 직접 되돌린 경우는 뺀다.
- 보류 검수 comment에 "상태를 in-progress로 되돌림"이 있으면 뺀다.
  - 2026-10 알림 체계 재구성 전에는 apply.py가 보류 ticket을 되돌렸다.
    - 근거: commit `b9a7e28`의 `scripts/apply.py`의 `review_transition`
    - 그 전환도 팀장 계정으로 기록된다.
  - 그 전환은 팀장의 판단이 아니다.
  - 추정: 그래서 2026년 4분기의 일치율 표본이 적다.
- 검토 요청 비율은 따로 적는다.
- 분기값과 최근 20건 일치율을 함께 적는다.
  - 20건은 도입 기준 "20건 중 4건 이하 뒤집힘"과 같은 크기다(`docs/jira-doc-agent/metrics.md`의 J7).
- 추정: 팀장이 검수 comment를 읽고 판단하므로 일치율이 높게 나올 수 있다.

## Claude 사용량 기록

CI agent를 실행할 때마다 apply.py가 Claude 사용량을 기록한다.
기록 위치는 그 ticket의 jira-doc 기록 `runs`다(`scripts/src/jira/runs.py`의 `add_run`).

- 사용량은 CI agent가 아니라 `scripts/save_output.py`가 실행 결과 파일에서 읽는다.
  - 실행 결과 파일: CI agent 실행 결과 JSON
    - claude-code-action이 남긴다.
  - 값은 claude CLI가 API 응답의 사용량을 모아 남긴 값이다.
    - 근거: https://code.claude.com/docs/en/agent-sdk/python.md "ResultMessage"의 `usage`, `model_usage`
    - 같은 문서는 이 값을 청구서가 아닌 추정치로 다루라고 한다.
      - 원문: `Treat model_usage as an estimate, not a billing statement.`
  - 3-2, 3-R 단계가 실행마다 `out/_usage.json`에 저장하고, 4단계가 합산한다.
  - 3-1 단계 로그에도 토큰 수 줄이 남는다(`scripts/save_output.py --exec-summary`).
- `runs`의 항목은 아래 표와 같다.

| 키 | 값 |
|---|---|
| `at` | 실행 시각(ISO 8601, 한국 시간) |
| `mode` | review, digest |
| `verdict` | pass, fix, escalate, failed, digest |
| `requestNo` | 몇 번째 request 전환에 대한 검수인지. 정리 모드는 null |
| `retry` | 3-R 재실행 포함 여부 |
| `costUsd` | API 환산 비용 합(3단계와 3-R 단계) |
| `tokens` | `input`, `output`, `cacheWrite`, `cacheRead` |
| `models` | 사용한 모델 이름 목록 |

- `runs`는 최근 100건만 남긴다(`scripts/src/jira/runs.py`의 `add_run`).
  - 기록 크기가 30,000바이트를 넘으면 오래된 항목부터 더 지운다.
  - 추정: issue property 값의 크기 상한(32KB)을 넘지 않게 하려는 것이다.
- 정리 모드는 ticket 키가 필수라 실행 하나가 ticket 하나다.
  - 그래서 사용량을 ticket과 담당자에 나눌 수 있다.

## 토큰(인증 키) 만료 알림

주간 점검 모드에서 apply.py가 variable `TOKEN_EXPIRY`의 만료일을 확인한다.
30일 이하로 남은 항목을 팀장 채널로 알린다(`scripts/src/jira/issue.py`의 `slack_token_expiry`).

- 갱신해 `TOKEN_EXPIRY`를 고칠 때까지 매주 다시 알린다.
- `TOKEN_EXPIRY`가 없거나 JSON이 틀리면 알림을 보내지 않고 Summary 탭에 경고만 남긴다.
  - 날짜 형식이 틀린 항목은 그 항목만 경고하고, 나머지 항목은 알린다.
- 알림의 남은 날 표시는 아래 셋 중 하나다(`scripts/src/jira/slack.py`의 `token_expiry_text`).
  - 남은 날 n일, 오늘 만료, 만료됨
- 만료일은 공개돼도 문제없는 값이라 secret이 아니라 variable에 둔다.
- 이 알림은 주간 점검 모드의 1단계(Jira 수집)가 성공해야 나간다.
  - 1단계가 실패하면 4단계가 실행되지 않기 때문이다(`.github/workflows/jira-doc.yml:158`).
  - 그래서 `JIRA_API_TOKEN`이 이미 만료됐으면 이 알림 대신 실행 실패 알림이 나간다.
  - 팀장은 만료 30일 전 알림을 받으면 그 주 안에 갱신한다.
- 2026-10-14에 등록할 값은 아래 표와 같다.
  - 모든 토큰(인증 키)은 만료 1년으로 발급했다(팀장 확인, 2026-10-14).

| 토큰(인증 키) | 발급일 | 만료일 | 갱신할 곳 |
|---|---|---|---|
| `JIRA_API_TOKEN` | 2026-09-15 | 2027-09-15 | Atlassian 계정의 API 토큰 화면에서 발급, secret 교체 |
| `ORG_READ_TOKEN` | 2026-09-15 | 2027-09-15 | GitHub Settings의 Personal access tokens에서 발급, secret 교체 |
| `F1 PAT` | 2026-09-15 | 2027-09-15 | GitHub Settings의 Personal access tokens에서 발급, Jira Automation F1 설정 교체 |
| `CLAUDE_CODE_OAUTH_TOKEN` | 2026-10-12 | 2027-10-12 | `claude setup-token`으로 발급, secret 교체 |

- 등록 명령은 아래와 같다. 갱신할 때도 값만 바꿔 다시 실행한다.
  - 처음 등록할 때는 `POST`, 고칠 때는 `PATCH repos/everex-ai/.github/actions/variables/TOKEN_EXPIRY`를 사용한다.

```bash
gh api -X POST repos/everex-ai/.github/actions/variables -f name=TOKEN_EXPIRY \
  -f value='{"JIRA_API_TOKEN":"2027-09-15","ORG_READ_TOKEN":"2027-09-15","F1 PAT":"2027-09-15","CLAUDE_CODE_OAUTH_TOKEN":"2027-10-12"}'
```

- `CLAUDE_CODE_OAUTH_TOKEN`은 pr-review를 설치한 repo의 secret에도 있다.
  - 갱신하면 그 repo들의 secret도 교체한다(`docs/pr-review-agent/README.md`의 "대상 repo에 설치" 절 2번).

## 중복 방지와 멘션 규칙

- 주간 점검 메시지는 중복을 걸러 내지 않는다(`scripts/src/jira/slack.py`의 `weekly_lines`).
  - 사유나 활동을 남길 때까지 매주 같은 항목이 다시 올라온다.
  - A3 항목은 팀장이 ready-to-done에서 전환할 때까지 다시 올라온다.
    - 전환은 `end` 전환이나 In Progress 전환이다(`scripts/src/jira/precheck/run.py`의 `run_scan`).
- 주간 점검 메시지는 절마다 15건까지 적고, 나머지는 "외 n건"으로 줄인다.
  - 근거: `scripts/src/constant/slack.py`의 `ALERT_LIMIT`
- 주간 점검 메시지는 알림이 없는 주에도 "점검 결과 이상 없음"으로 전송된다(`scripts/src/jira/issue.py`의 `slack_weekly`).
- Jira comment의 멘션은 담당자와 팀장만 남긴다(`scripts/src/jira/comment.py`의 `sanitize_mentions`).
- Slack 멘션은 Jira accountId와 Slack 멤버 ID 대응표로 만든다.
  - 대응표 등록은 `docs/jira-doc-agent/README.md`의 "설치" 절 5번에 있다.
  - 대응표에 없는 사람은 멘션되지 않고 아래처럼 표시된다(`scripts/src/jira/slack.py`의 `slack_mention`, `lead_mention`).
    - 담당자: Jira 표시 이름. 담당자가 없으면 "담당자 미지정"
    - 팀장(검수 뒤 Slack 알림): "팀장"
    - 팀장(실패 알림): "팀장(Slack 멘션 없음)"
      - 팀장 accountId가 비면 "팀장 미지정"
- 정기 보고 메시지에는 Slack 멘션을 넣지 않는다.
  - 담당자는 Jira 표시 이름으로 적는다.
- Summary 탭의 Slack 메시지 사본에는 멘션 대신 이름을 적는다(`scripts/src/jira/issue.py`의 `slack_weekly`, `scripts/apply.py`의 `main`).
  - 이유: public repo의 Actions 실행 화면은 누구나 열람할 수 있다.
    - 조건: GitHub에 로그인한 사람
    - 멘션(`<@U…>`)을 그대로 남기면 Slack 멤버 ID가 드러난다.
    - 근거: https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs
      - 원문: `You must be logged in to a GitHub account to view workflow run information, including for public repositories.`
  - 같은 이유로 정기 보고 메시지의 사본에는 팀 합계만 남긴다.
