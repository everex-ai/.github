# Issue 검수 단계

work type이 Issue인 ticket을 검수 모드에서 처리하는 단계를 정한다. 각 단계가 가리키는 절과 파일을 함께 적용한다.

---

## 검수 단계

1. description.wiki에서 사람 구역(이슈 유형, 이슈 내용)을 읽는다.
2. 아래 "완료 판단 기준"으로 사람의 기록에서 대응 결과와 그 근거를 찾는다.
3. work type 공통 파일의 "tldr 형식"으로 TL;DR의 대응 결과를 작성한다. 마지막 항목의 검수 결과는 7단계에서 정한 값으로 채운다.
4. 사람 구역에 없는 유용한 링크가 있으면 work type 공통 파일의 "링크 추가 요청 문장"으로 requests에 적는다.
5. 아래 "검사 항목" 표의 검사와 `prompts/review.md`의 "공통 검사 항목"을 모두 checks에 넣는다.
   - 계산 주체가 precheck.py인 검사(I1, I2)는 precheck.json의 결과를 그대로 인용한다. I1이 unknown(스크립트가 체크박스 상태를 확인하지 못한 결과)이면 표 아래 규칙으로 판단한다.
   - I3은 CI agent가 3단계에서 작성한 TL;DR로 판단한다.
   - I3, R2, R3은 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 criteria를 적는다.
6. 아래 "문서화 리뷰" 하위 기준표로 I4, I5를 판단해 checks에 넣는다.
   - checks는 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 적는다.
   - feedback은 같은 파일의 "문서화 리뷰 feedback 작성" 절에 따라 작성한다.
7. 아래 "검수 결과" 절과 `prompts/review.md`의 "검수 결과 코드값의 공통 기준"으로 검수 결과 코드값(verdict.verdict)을 정한다.
8. 아래 "comment (결과 요약 부분만)" 절과 `prompts/review.md`의 "결과 요약(comment) 작성" 절에 따라 tasks[].comment를 작성한다.

---

## 완료 판단 기준

대응 결과가 근거와 함께 있어야 한다(I3).
- 대응 결과는 수용, 반려, 다른 ticket으로 이관 중 하나이며 이유 한 줄이 있어야 한다.
- 근거는 결정을 적은 comment의 링크, 또는 이관해서 만든 ticket의 키다.

---

## 검사 항목

| ID | 이름 | 검사 내용 | 계산 주체 | 검수 모드 영향 |
|---|---|---|---|---|
| I1 | 이슈 유형을 선택했는가 | 이슈 유형 체크박스가 1개 이상 선택됨 (precheck.json의 결과가 unknown이면 CI agent가 description 원문으로 판단) | precheck.py, 보조로 CI agent | 실패 시 보류 |
| I2 | 이슈 내용을 작성했는가 | 이슈 내용이 있음 | precheck.py | 실패 시 보류 |
| I3 | 대응 결과에 근거가 있는가 | TL;DR의 대응 결과를 하위 기준 2개(result, evidence)로 판단함 | CI agent | 실패 시 보류 |
| I4 | 이슈를 제기한 이유와 결정할 것을 작성했는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| I5 | 검토한 대안과 결정 이유를 기록했는가 | 아래 "문서화 리뷰" 참고 (결정이 필요한 안건이 없으면 검사 전체가 n/a) | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |

- 이 표 외에 `prompts/review.md`의 공통 검사 항목(R2, R3, R4, R5)도 checks에 넣는다.

I3의 하위 기준표는 아래와 같다.

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| I3 | result | 대응 결과(수용, 반려, 이관)와 이유 | TL;DR의 대응 결과가 수용, 반려, 다른 ticket으로 이관 중 하나이고 이유 한 줄이 있음 | 대응 결과나 이유가 없음 |
| I3 | evidence | 결정을 적은 comment 링크 | 결정을 적은 comment의 링크, 또는 이관해서 만든 ticket의 키가 있음 | 근거가 없음 |

- precheck.json(`scripts/precheck.py`가 계산한 검사 결과 파일)의 I1 결과가 unknown이면, description.wiki의 이슈 유형 구역을 직접 읽는다.
  - 읽고 선택된 항목이 있는지 판단한다.
  - unknown은 스크립트가 체크박스 상태를 텍스트로 확인할 수 없을 때의 결과다(`scripts/src/jira/precheck/template.py`의 `check_issue_template`).
  - 이슈 유형 체크박스에서 선택한 항목은 description.wiki에 취소선(예: `-제안-`)으로 나온다(INNO-36 시험 실행, 2026-10-08). 취소선 항목이 있으면 선택된 것으로 판단한다.

---

## 문서화 리뷰

I4, I5는 하위 기준마다 판정한다(`prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절).

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| I4 | why | 이슈를 제기한 이유 | 왜 제기했는지(문제, 근거 수치)가 이슈 내용에 있음 | 요구만 있고 이유가 없음 |
| I4 | decide | 결정이 필요한 것 | 결정이 필요한 것이 이슈 내용에 있음 | 무엇을 정해야 하는지 없음 |
| I5 | options | 검토한 대안이나 의견 | 검토한 대안이나 의견이 comment에 있음 | 결정만 있고 검토한 대안이 없음 |
| I5 | reason | 결정 이유 | 결정 이유가 comment에 있음 | 결정만 있고 이유가 없음 |

I3은 결정을 적은 근거가 있는지를, I5는 결정에 이른 논의와 이유가 충실한지를 판단한다.

```json
"checks": [
  { "id": "I4", "result": "pass", "criteria": [
      { "key": "why", "met": "pass", "note": "GPU 메모리 부족으로 요청이 실패한 사례가 있음" },
      { "key": "decide", "met": "pass", "note": "서버 증설 또는 모델 경량화 선택이 필요함" } ] },
  { "id": "I5", "result": "fail", "criteria": [
      { "key": "options", "met": "fail", "note": "서버 증설, 모델 경량화 대안 비교가 comment에 없음" },
      { "key": "reason", "met": "fail", "note": "이관을 고른 이유가 comment에 없음" } ] }
],
"feedback": [
  { "id": "I4", "request": "" },
  { "id": "I5", "request": "검토한 대안과 이관을 결정한 이유 comment 필요" }
]
```

---

## comment (결과 요약 부분만)

대응 결과가 무엇이고 어디에 근거가 있는지를 개조식 1–3줄로 적는다.
- 줄마다 근거 wiki 링크([comment 날짜|URL]) 또는 이관해서 만든 ticket의 키를 붙인다.

---

## 검수 결과

- R3은 검수 결과에 영향이 없어 아래 조건에 넣지 않는다.
- R5의 두 기준(설명 기준, 내용 기준)의 우선순위는 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- I3의 검사 결과나 R2의 link 하위 기준이 fail일 때 통과를 보류로 바꾸는 규칙은 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- pass(통과): 아래 검사가 모두 pass 또는 n/a다.
  - I1
  - I2
  - I3
  - R2의 link 하위 기준
  - R4
  - R5
- fix(보류): 아래 검사 중 fail이 있다.
  - I1
  - I2
  - I3
  - R2의 link 하위 기준
  - R4
  - R5의 설명 기준
- escalate(검토 요청): 아래 중 하나에 해당한다.
  - 대응 결과가 comment마다 다르게 적혀 있어 무엇이 최종인지 알 수 없다.
  - R5의 설명 기준에 fail이 없고 내용 기준이 fail(설명과 첨부 내용이 다름)
