# Task 검수 단계

work type이 Task인 ticket을 검수 모드에서 처리하는 단계를 정한다. 각 단계가 가리키는 절과 파일을 함께 적용한다.

---

## 검수 단계

1. description.wiki에서 사람 구역(진행 배경, 예상 산출물)을 읽는다.
   - `prompts/types/task/deliverables.md`의 "완료 판단 기준"으로 precheck.json의 expected(예상 산출물 항목 목록)를 확인한다.
   - expected가 비어 있으면 requests에 "예상 산출물(Task 완료 기준)에 이 ticket이 끝났을 때 나와야 하는 것의 목록 작성 필요"를 넣는다.
2. `deliverables.md`의 "예상 산출물과 결과 산출물의 대응"과 "판정 객체(verdict)의 items와 extra" 절에 따라 items와 extra를 작성한다.
3. work type 공통 파일의 "tldr 형식"으로 TL;DR을 작성한다. 결과는 가급적 정량 수치로 3–5개 항목으로 적는다. 마지막 항목의 검수 결과는 7단계에서 정한 값으로 채운다.
4. 사람 구역에 없는 유용한 링크가 있으면 work type 공통 파일의 "링크 추가 요청 문장"으로 requests에 적는다.
5. 아래 "검사 항목" 표의 검사와 `prompts/review.md`의 "공통 검사 항목"을 checks에 넣는다.
   - 계산 주체가 precheck.py인 검사(T1, T2, A2)는 precheck.json의 결과를 그대로 인용한다.
   - T3, T8은 apply.py가 계산하므로 넣지 않는다(`scripts/src/jira/issue.py`의 `apply_issue`, `scripts/src/jira/verdict.py`의 `check_t8`).
   - R2, R3은 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 criteria를 적는다.
6. 아래 "문서화 리뷰" 하위 기준표로 T4, T5, T6, T7, T9를 판단해 checks에 넣는다.
   - checks는 `prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절에 따라 적는다.
   - feedback은 같은 파일의 "문서화 리뷰 feedback 작성" 절에 따라 작성한다.
7. 아래 "검수 결과" 절과 `prompts/review.md`의 "검수 결과 코드값의 공통 기준"으로 검수 결과 코드값(verdict.verdict)을 정한다.
8. 아래 "comment (결과 요약 부분만)" 절과 `prompts/review.md`의 "결과 요약(comment) 작성" 절에 따라 tasks[].comment를 작성한다.

---

## 검사 항목

| ID | 이름 | 검사 내용 | 계산 주체 | 검수 모드 영향 |
|---|---|---|---|---|
| T1 | 예상 산출물을 작성했는가 | 예상 산출물 구역에 안내문이 아닌 목록 항목이 1개 이상 있음 | precheck.py | 실패 시 보류 |
| T2 | 진행 배경을 작성했는가 | 진행 배경 구역에 안내문 외의 내용이 2줄 이상 있음 | precheck.py | 실패 시 보류 |
| T3 | 예상 산출물마다 결과가 대응하는가 | 판정 객체(verdict)의 items 번호가 precheck.json의 expected 번호와 1:1로 같음 | apply.py (CI agent 출력 검증). CI agent는 checks에 넣지 않음 | 불일치 시 검토 요청 |
| T4 | 진행 배경을 구체적으로 작성했는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| T5 | 예상 산출물 항목마다 결과가 하나인가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| T6 | 진행 중 결과와 판단을 comment로 남겼는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| T7 | sub-task마다 목적과 결과를 기록했는가 | 아래 "문서화 리뷰" 참고 (sub-task가 없으면 검사 전체가 n/a) | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| T8 | 미달성·초과 달성 항목에 사유가 있는가 | 미달성 items와 extra마다 why가 채워져 있음. 미달성 items의 why가 "근거 부족으로 확인 불가"이면 비어 있는 것으로 셈 | apply.py. CI agent는 checks에 넣지 않음 | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| T9 | 진행 배경의 목적이 예상 산출물과 결과로 이어지는가 | 아래 "문서화 리뷰" 참고 | CI agent | 관찰 모드는 검수 결과에 반영하지 않음. 게이트 모드는 fail이면 통과를 보류로 바꿈(`prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절) |
| A2 | request 전환 뒤 완료 기준을 바꾸지 않았는가 | 가장 최근 request 전환 이후에 완료 기준 구역(예상 산출물)이 바뀌지 않음 | precheck.py | 실패 시 검토 요청 |

- 이 표 외에 `prompts/review.md`의 공통 검사 항목(R2, R3, R4, R5)도 checks에 넣는다.

---

## 문서화 리뷰

T4–T7, T9는 하위 기준마다 판정한다(`prompts/review.md`의 "하위 기준 판정(criteria) 작성" 절).

| ID | 하위 기준 키 | 하위 기준 이름 | pass 조건 | fail 예 |
|---|---|---|---|---|
| T4 | why | 이 일을 하는 이유 | 왜 이 일을 하는지(문제, 요구, 동기)가 진행 배경에 있음 | "test", "모델 개선"처럼 이유가 없음 |
| T4 | target | 작업 대상 | 무엇을 대상으로 하는지(데이터, 모델, 서비스, 문서)가 진행 배경에 있음 | 무엇을 다루는지 알 수 없음 |
| T4 | context | 관련 문서나 선행 ticket 링크 | 선행 ticket이나 관련 문서의 링크가 진행 배경에 1개 이상 있음 | 진행 배경에 링크가 없음 |
| T5 | single | 항목마다 결과 하나 | 예상 산출물 항목마다 따로 달성 여부가 갈리는 결과가 하나뿐임 | "데이터 정제 및 모델 재학습"처럼 결과 두 개가 한 항목에 묶임 |
| T5 | done | 끝났다고 판단할 기준 | 항목마다 무엇이 나오면 끝인지(수치, 산출물 형태, 대상) 판단할 수 있음. '<대상> 개발', '<대상> 적용'처럼 끝 기준이 없는 문구는 하위 항목(들여쓰기)으로 구체화했거나, comment에 그 항목의 중간 진행상황 기록이 있으면 pass | "성능 개선", "검토"처럼 끝 기준이 없음. 하위 항목 없는 "캐시 기능 개발"에 완료만 적은 comment뿐임 |
| T6 | interim | 작업 중 결과나 판단을 적은 사람 comment | 작업 기간 중 중간 진행상황 기록이 1개 이상 있음. 완료만 적은 comment("개발 완료"처럼 무엇을 했고 어떻게 확인했는지 없이 완료만 적은 사람 comment)와 상태만 적은 comment("진행 중", "작업함")는 중간 진행상황 기록으로 세지 않음. 상태만 적은 comment가 있는데, 그 comment와 다음 사람 comment 사이에 한 일과 결과가 어느 사람 comment에도 없거나 마지막 사람 comment 하나에 몰아서 적혀 있으면 fail | 작업 기간 중 사람 comment가 없음. 완료만 적은 comment만 있음 |
| T6 | timing | 작업 기간 중 나눠 남긴 사람 comment | 작업 기간이 영업일 기준 3일 이상이면, 작업 기간 중 사람 comment를 남긴 날 중 하루 이상이 마지막 request 전환일(precheck.json의 `lastRequestedAt` 날짜)보다 2일 이상 앞섬. 영업일 기준 3일 미만이면 n/a | 영업일 기준 3일 이상인데 사람 comment를 남긴 날이 모두 마지막 request 전환일과 그 전날임 |
| T6 | change | 방향을 바꾼 이유 | 방향이나 범위를 바꿨으면 그 이유가 사람 comment에 있음. 바꾸지 않았으면 n/a | 방향이나 범위가 바뀌었는데 이유가 없음 |
| T7 | purpose | 무엇을 왜 하는지 | sub-task마다 description에 무엇을 왜 하는지가 있음 | description이 비었거나 요약만 반복함 |
| T7 | result | 끝난 sub-task의 결과 기록 | done인 sub-task마다 결과 comment나 PR(sub-task의 prs 포함)이 있음 | done인데 결과 기록이 없음 |
| T9 | plan | 예상 산출물이 배경의 목적에 맞음 | 예상 산출물이 진행 배경의 문제나 요구를 해결하는 결과임 | 진행 배경과 관계없는 예상 산출물이 있음 |
| T9 | trail | 작업 중 사람 comment가 어느 예상 산출물의 작업인지 보임 | 중간 진행상황 기록마다 어느 예상 산출물을 향한 작업인지 알 수 있음 | 중간 진행상황 기록의 절반 넘게가 예상 산출물에 없는 작업인데 이유가 없음 |
| T9 | answer | 결과가 배경의 목적을 이룸 | 결과 산출물로 진행 배경의 문제나 요구가 어떻게 해결됐는지 알 수 있음 | 진행 배경은 GPU 사용 시간 절감이 목적인데 결과에는 재추론 비율만 있음 |

- 중간 진행상황 기록은 작업 기간 중 무엇을 했고 결과나 판단이 무엇인지 적은 사람 comment다.
- 사람 comment는 comments.json의 kind가 "human"인 comment다.

- T9는 T4, T5와 검사 대상이 다르다.
  - T4는 진행 배경이 충실한지만 검사한다.
  - T5는 예상 산출물 항목 하나하나의 단위와 끝 기준만 검사한다.
  - T9는 진행 배경, 예상 산출물, 중간 진행상황 기록, 결과 산출물 사이가 이어지는지만 검사한다.

```json
"checks": [
  { "id": "T4", "result": "fail", "criteria": [
      { "key": "why", "met": "pass", "note": "평가 지표를 바꾼 계기(고객 불만 2건)가 있음" },
      { "key": "target", "met": "pass", "note": "대상 모델 v2와 검증 데이터가 있음" },
      { "key": "context", "met": "fail", "note": "진행 배경에 링크가 없음" } ] },
  { "id": "T5", "result": "fail", "criteria": [
      { "key": "single", "met": "fail", "note": "3번 '데이터 정제 및 모델 재학습'에 결과 두 개가 묶임" },
      { "key": "done", "met": "pass", "note": "항목마다 수치나 산출물 형태가 있음" } ] },
  { "id": "T6", "result": "fail", "criteria": [
      { "key": "interim", "met": "fail", "note": "사람 comment가 request 전환(담당자의 완료 요청) 당일 1건뿐임" },
      { "key": "timing", "met": "fail", "note": "영업일 기준 8일 중 사람 comment는 request 전환(담당자의 완료 요청) 당일뿐임" },
      { "key": "change", "met": "n/a", "note": "방향이나 범위를 바꾼 기록이 없음" } ] },
  { "id": "T7", "result": "fail", "criteria": [
      { "key": "purpose", "met": "fail", "note": "INNO-19 description이 비어 있음" },
      { "key": "result", "met": "pass", "note": "INNO-18은 결과 comment와 PR이 있음" } ] },
  { "id": "T9", "result": "pass", "criteria": [
      { "key": "plan", "met": "pass", "note": "예상 산출물이 export 오류 재발 방지에 맞음" },
      { "key": "trail", "met": "pass", "note": "중간 진행상황 기록이 1번 항목의 작업임을 알 수 있음" },
      { "key": "answer", "met": "pass", "note": "재현 테스트 추가 PR로 재발 방지를 이룸" } ] }
],
"feedback": [
  { "id": "T4", "request": "진행 배경에 선행 ticket이나 관련 문서 링크 추가 필요" },
  { "id": "T5", "request": "예상 산출물 3번을 '데이터 정제'와 '모델 재학습' 두 항목으로 나누고 각각 끝났을 때의 기준 작성 필요" },
  { "id": "T6", "request": "작업 기간 중 한 일과 중간 결과나 판단을 적은 사람 comment 필요" },
  { "id": "T7", "request": "INNO-19 description에 무엇을 왜 했는지 작성 필요" },
  { "id": "T9", "request": "" }
]
```

---

## comment (결과 요약 부분만)

이 ticket에서 무엇이 어떻게 되었고 왜 이 검수 결과인지를 개조식 2–5줄로 적는다.
- 줄마다 근거 wiki 링크([PR 제목|URL] 또는 [comment 날짜|URL])를 붙인다.

```
* 재현 테스트 추가 항목은 [PR #42 export 오류 수정|https://github.com/everex-ai/repo/pull/42]로 병합되어 달성함
* 오류율 1% 미만 항목은 모델 v2의 검증 데이터 오류율 0.7%라는 수치만 있고 계산 방법과 리포트 링크가 기록에 없어 미달성으로 둠([comment 2026-09-12|https://<site>/browse/INNO-17?focusedCommentId=10123])
* 예상에 없던 오류율 대시보드([PR #45 오류율 대시보드|https://github.com/everex-ai/repo/pull/45])는 초과 달성으로 기록함
```

---

## 검수 결과

- R3은 검수 결과에 영향이 없어 아래 조건에 넣지 않는다.
- R5의 두 기준(설명 기준, 내용 기준)의 우선순위는 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- R2의 link 하위 기준이 fail일 때 통과를 보류로 바꾸는 규칙은 `prompts/review.md`의 "검수 결과 코드값의 공통 기준" 절을 따른다.
- pass(통과): items가 모두 done이고, 아래 검사가 모두 pass 또는 n/a다.
  - T1
  - T2
  - R2의 link 하위 기준
  - R4
  - R5
  - A2
- fix(보류): 아래 중 하나에 해당한다.
  - done이 false이고 why가 빈 문자열이거나 "근거 부족으로 확인 불가"인 항목이 있음
  - T1, T2, R2의 link 하위 기준, R4, R5의 설명 기준 중 fail이 있음
- escalate(검토 요청): 아래 중 하나에 해당한다.
  - done이 false인 항목마다 why에 사람의 기록(comment, sub-task, PR)에 있는 사유가 있음
    - 이 경우에도 T1, T2, R2의 link 하위 기준, R4, R5의 설명 기준은 fail이 아니어야 함
  - 예상 산출물이 모호해 대응할 수 없음
  - A2가 fail
  - R5의 설명 기준에 fail이 없고 내용 기준이 fail(설명과 첨부 내용이 다름)
