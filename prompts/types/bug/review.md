# Bug 검수 단계

work type이 Bug인 ticket을 검수 모드에서 처리하는 단계를 정한다. 각 단계가 가리키는 절과 파일을 함께 적용한다.

---

## 검수 단계

1. description.wiki에서 사람 구역(기본 정보, 문제(As-Is), 개선(To-Be), 첨부 자료(필수))을 읽는다.
2. 아래 "완료 판단 기준"으로 사람의 기록에서 원인, 해결, To-Be 동작 확인을 찾는다.
3. work type 공통 파일의 "tldr 형식"으로 TL;DR의 원인과 해결을 작성한다. 마지막 항목의 검수 결과는 7단계에서 정한 값으로 채운다.
4. 사람 구역에 없는 유용한 링크가 있으면 work type 공통 파일의 "링크 추가 요청 문장"으로 requests에 적는다.
5. 아래 "검사 항목" 표의 검사와 `prompts/review.md`의 "공통 검사 항목"을 모두 checks에 넣는다.
   - 계산 주체가 precheck.py인 검사(B1, B2, A2)는 precheck.json의 결과를 그대로 인용한다.
   - B3, B4는 CI agent가 판단한다. B3은 3단계에서 작성한 TL;DR로 판단한다.
   - B3, B4, R2, R3은 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 criteria를 적는다.
6. 아래 "문서화 리뷰" 하위 기준표로 B5, B6, B7을 판단해 checks에 넣는다.
   - checks는 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 적는다.
   - feedback은 같은 파일의 "문서화 리뷰 feedback 작성" 절에 따라 작성한다.
7. 아래 "검수 결과" 절과 `prompts/review.md`의 "검수 결과 코드값의 공통 기준"으로 검수 결과 코드값(verdict.verdict)을 정한다.
8. 아래 "comment (결과 요약 부분만)" 절과 `prompts/review.md`의 "결과 요약(comment) 작성" 절에 따라 tasks[].comment를 작성한다.

---

## 완료 판단 기준

1. 원인이 근거 링크(PR 또는 comment)와 함께 있음: B3의 cause 하위 기준
2. 해결이 근거 링크(PR 또는 comment)나 배포 정보(배포 버전 또는 배포 날짜)와 함께 있음: B3의 fix 하위 기준
3. To-Be 동작을 확인했다는 사람의 comment가 해결 이후에 있음: B4의 confirm 하위 기준
   - "확인함", "정상 동작 확인" 같은 문장이 담긴 comment 중 comments.json의 kind가 "human"인 것(사람이 작성한 comment)을 찾는다.
   - 없으면 fix(보류)로 가고 requests(검수 comment의 요청 절에 들어가는 요청 문장 목록)에 확인 comment를 요청한다.

---

## 검사 항목

| ID | 이름 | 검사 내용 | 계산 주체 | 검수 모드 영향 |
|---|---|---|---|---|
| B1 | 기본 정보와 문제(As-Is)를 작성하고 파일을 첨부했는가 | 기본 정보의 발생 기기/서비스, 발생 일자, 발생 장비, 발생 계정이 채워져 있고, 문제(As-Is)에 오류 동작 설명이 있고, Jira 첨부 파일이 1개 이상 있음 | precheck.py | 실패 시 보류 |
| B2 | 개선(To-Be)을 작성했는가 | 개선(To-Be)에 정상 동작 설명이 있음 | precheck.py | 실패 시 보류 |
| B3 | 원인과 해결에 근거가 있는가 | TL;DR의 원인과 해결을 하위 기준 2개(cause, fix)로 판단함 | CI agent | 실패 시 보류 |
| B4 | To-Be 동작을 확인한 comment가 있는가 | 해결 이후의 사람 comment를 하위 기준 1개(confirm)로 판단함 | CI agent | 없으면 보류 |
| B5 | 다른 사람이 재현할 수 있게 문제를 작성했는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| B6 | 원인을 찾은 과정을 기록했는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| B7 | 해결을 확인한 방법을 기록했는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| A2 | request 전환 뒤 완료 기준을 바꾸지 않았는가 | 가장 최근 request 전환 이후에 완료 기준 구역(개선(To-Be))이 바뀌지 않음 | precheck.py | 실패 시 검토 요청 |

- 이 표 외에 `prompts/review.md`의 공통 검사 항목(R2, R3, R4, R5)도 checks에 넣는다.

B3, B4의 하위 기준표는 아래와 같다.

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| B3 | cause | 원인의 근거 링크 | TL;DR의 원인에 근거 링크(PR 또는 comment)가 있음 | 원인에 링크가 없음 |
| B3 | fix | 해결의 근거 링크나 배포 정보 | TL;DR의 해결에 근거 링크(PR 또는 comment)나 배포 정보(배포 버전 또는 배포 날짜)가 있음 | 해결에 링크와 배포 정보가 모두 없음 |
| B4 | confirm | 해결 뒤 사람이 남긴 확인 comment | To-Be 동작을 확인했다는 사람의 comment(comments.json의 kind가 "human")가 해결 이후에 있음 | 확인 comment가 없음 |

---

## 문서화 리뷰

B5–B7은 하위 기준마다 판정한다(`prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절).

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| B5 | steps | 재현 절차 | 다른 사람이 따라 할 수 있는 재현 절차(화면, 조작 순서)가 문제(As-Is)에 있음 | "export 안 됨"처럼 현상만 있음 |
| B5 | condition | 발생 조건 | 발생 조건(환경, 입력, 계정)이 문제(As-Is)에 있음 | 어떤 조건에서 일어나는지 없음 |
| B5 | frequency | 발생 빈도 | 발생 빈도(매번, 간헐, 횟수)가 문제(As-Is)에 있음 | 매번 일어나는지 알 수 없음 |
| B6 | process | 원인을 찾은 과정(로그, 재현 결과) | 원인을 찾은 과정(로그, 재현 결과)이 comment나 PR에 있음 | 원인 한 줄만 있고 확인 과정이 없음 |
| B7 | env | 반영 버전과 환경 | 해결을 반영한 버전이나 환경이 comment나 PR에 있음 | 어느 버전, 어느 환경인지 없음 |
| B7 | method | To-Be 동작 확인 방법 | To-Be 동작을 어떻게 확인했는지가 comment나 PR에 있음 | "확인함"만 있음 |

B4는 확인 comment가 있는지를, B7은 그 기록이 1년 뒤에도 이해될 만큼 충실한지를 판단한다.

```json
"checks": [
  { "id": "B5", "result": "fail", "criteria": [
      { "key": "steps", "met": "fail", "note": "'CSV export 안 됨' 현상만 있고 화면과 조작 순서가 없음" },
      { "key": "condition", "met": "pass", "note": "문제(As-Is)에 발생 환경과 계정이 있음" },
      { "key": "frequency", "met": "fail", "note": "매번 일어나는지 적혀 있지 않음" } ] },
  { "id": "B6", "result": "pass", "criteria": [
      { "key": "process", "met": "pass", "note": "원인 분석 comment에 오류 로그와 재현 결과가 있음" } ] },
  { "id": "B7", "result": "fail", "criteria": [
      { "key": "env", "met": "fail", "note": "해결 뒤 comment에 반영 버전과 확인 환경이 없음" },
      { "key": "method", "met": "fail", "note": "'확인함' 한 줄뿐이라 확인 방법이 없음" } ] }
],
"feedback": [
  { "id": "B5", "request": "문제(As-Is)에 재현 절차(화면과 조작 순서), 발생 조건, 발생 빈도 작성 필요" },
  { "id": "B6", "request": "" },
  { "id": "B7", "request": "To-Be 동작을 확인한 반영 버전, 확인 환경, 확인 방법 comment 필요" }
]
```

---

## comment (결과 요약 부분만)

원인과 해결이 무엇이었고 To-Be 동작 확인이 있었는지를 개조식 2–4줄로 적는다.
- 줄마다 근거 wiki 링크([PR 제목|URL] 또는 [comment 날짜|URL])를 붙인다.

---

## 검수 결과

- R3은 검수 결과에 영향이 없어 아래 조건에 넣지 않는다.
- R5의 두 기준(설명 기준, 내용 기준)의 우선순위는 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- B3, B4의 검사 결과나 R2의 link 하위 기준이 fail일 때 통과를 보류로 바꾸는 규칙은 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- pass(통과): 아래 검사가 모두 pass 또는 n/a다.
  - B1
  - B2
  - B3
  - B4
  - R2의 link 하위 기준
  - R4
  - R5
  - A2
- fix(보류): 아래 검사 중 fail이 있다. B1, B2의 fail은 제보자가 채우면 되므로 requests에 무엇이 비었는지 적는다.
  - B1
  - B2
  - B3
  - B4
  - R2의 link 하위 기준
  - R4
  - R5의 설명 기준
- escalate(검토 요청): 아래 중 하나에 해당한다.
  - 원인과 해결이 서로 맞지 않음
  - 재현 불가로 종료하려 함
  - A2가 fail
  - R5의 설명 기준에 fail이 없고 내용 기준이 fail(설명과 첨부 내용이 다름)
