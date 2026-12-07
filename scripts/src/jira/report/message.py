"""정기 보고 하나의 계산 결과와 묶음별 Slack 메시지를 만드는 Report 클래스.

실행 시각 기본값(`dt.datetime.now`)을 부르는 곳은 이 모듈의 Report.__init__뿐이라, 테스트가 이 모듈의 dt만 바꾸면 시각이 고정된다.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Iterable

from src.constant.check import CHECK_NAMES
from src.constant.slack import LEAD_NAME_DEFAULT
from src.constant.time import KST
from src.jira.report import fetch
from src.jira.report.fetch import PR_LIMIT
from src.jira.report.metrics import (
    RECENT_N,
    _rank,
    _status_counts,
    agreement_cases,
    agreement_summary,
    candidates,
    check_satisfaction,
    fail_counts,
    feedback_minutes,
    first_reviews,
    followup,
    kr_rows,
    lead_confirm_minutes,
    lead_wait,
    lead_wait_tickets,
    max_request_count,
    member_rows,
    pass_count,
    r4_count,
    ticket_overview,
    usage,
    usage_judgement,
)
from src.jira.report.model import BRANCHES, TOKEN_KO, Span, Ticket
from src.jira.report.period import add_months, months_span, quarter_first, span_text
from src.jira.report.text import (
    LINE_MAX,
    _capped_wrap,
    _cell,
    _cont,
    _esc,
    _item,
    _item_cont,
    _link,
    _median,
    _name,
    _pct,
    _rate,
    _ratio,
    _seconds,
    _shorten,
    _sub,
    _sub2,
    _times,
    _usd,
    _vlen,
    _who,
    _wrap,
    member_table,
    table_name,
    top_ticket_lines,
)

TOP_QUARTER = 5  # 분기 묶음의 검사 ID별 ❌ 상위 개수
TOP_YEAR = 3  # 연간 묶음에서 분기별 만족률을 적는 연간 ❌ 상위 검사 ID 수
KR_MAX = 5  # 분기 묶음에 적는 KR 행 수 상한. 넘으면 "외 n개"로 줄인다
DEF_URL = "https://github.com/everex-ai/.github/blob/main/docs/jira-doc-agent/alerts.md"
DEF_LINE = f"지표 정의: <{DEF_URL}|alerts.md>"  # 메시지 끝 줄. 앞에 빈 줄을 하나 둔다
NEW_STATUS_LINES = 2  # 새 ticket, 업데이트 없음의 상태별 수 줄 수 상한. 넘으면 뒤 상태를 "외 n종"으로 줄인다
MEMBER_HEAD = ["담당자", "첫 검수 통과", "최대 반복"]  # 팀원별 검수 결과 표의 앞 세 칸 이름
Section = tuple[str, str, list[str]]  # (절 이름, 절 제목 뒤 설명, 절의 줄)


class Report:
    """정기 보고 하나의 계산 결과와 묶음별 메시지 조립.

    메시지는 굵은 제목과 대상 기간 줄, 번호를 붙인 절, 빈 줄, 지표 정의 줄 순서다. 절 제목은 "*n. 이름*" 줄이고
    절 사이에 빈 줄을 하나씩 둔다. 절 안의 첫 단계 줄은 "• ", 그 아래는 한 단계씩 들여 쓴다.
    월간 묶음은 팀장 할 일, 판정 일치율, 팀 ticket 진행, 팀 검수 결과, 팀원별 검수 결과, Claude 사용량 절이다.
    분기 묶음은 팀장 할 일과 팀 ticket 진행 대신 KR 진행 절을 두고, 연간 묶음은 KR 진행 절도 없다.
    팀원별 검수 결과 절은 담당자 전원을 이름 순으로 code block 표에 적는다. 줄 수 상한은 없다.
    ready-to-done ticket은 대상 기간 끝과 실행 시각(now, 없으면 지금 시각) 중 이른 시각까지 센다.
    """

    def __init__(
        self,
        tickets: list[Ticket],
        month: str,
        lead: str,
        pr_ok: bool = True,
        pr_capped: bool = False,
        now: dt.datetime | None = None,
        lead_name: str = "",
        site: str = "",
    ):
        self.tickets, self.month, self.lead, self.pr_ok, self.pr_capped = tickets, month, lead, pr_ok, pr_capped
        self.lead_name = lead_name or LEAD_NAME_DEFAULT
        self.site = site
        self.now = now or dt.datetime.now(KST)
        self.year = month[:4]
        self.cur = months_span(month, month)
        self.prev_month = add_months(month, -1)
        self.prev = months_span(self.prev_month, self.prev_month)
        self.quarter = months_span(quarter_first(month), month)
        self.cur_usage, self.prev_usage = usage(tickets, self.cur), usage(tickets, self.prev)
        self.high = usage_judgement(self.cur_usage, self.prev_usage)
        self.cases = agreement_cases(tickets, lead)

    def quarters(self) -> list[tuple[str, Span]]:
        """대상 해의 네 분기.

        Returns:
            (분기 이름 Q1–Q4, 기간) 목록.
        """
        y = self.year
        return [(f"Q{q}", months_span(f"{y}-{q * 3 - 2:02d}", f"{y}-{q * 3:02d}")) for q in range(1, 5)]

    def assemble(self, title: str, sp: Span, sections: list[Section]) -> str:
        """메시지 하나를 조립한다.

        제목 줄은 굵은 제목 뒤에 대상 기간을 붙인다. 절은 순서대로 "*n. 이름*" 제목을 붙이고, 제목과 설명이 LINE_MAX자
        이내이면 설명을 제목 뒤에, 넘으면 제목 아래 첫 단계 줄에 적는다. 제목 줄, 절, 지표 정의 줄 사이에 빈 줄을 둔다.

        Args:
            title: 제목 줄(굵게 적기 전의 "[2026-10 jira-doc 월간 보고]").
            sp: 대상 기간.
            sections: 절 목록. (절 이름, 절 제목 뒤 설명, 절의 줄)이다.

        Returns:
            mrkdwn 문자열.
        """
        lines = [f"*{title}* {span_text(sp)}"]
        for no, (name, note, body) in enumerate(sections, 1):
            head = f"*{no}. {name}*"
            if not note:
                lines += ["", head, *body]
            elif _vlen(f"{head} {note}") <= LINE_MAX:
                lines += ["", f"{head} {note}", *body]
            else:
                lines += ["", head, _item(note), *body]
        return "\n".join([*lines, "", DEF_LINE])

    def agreement_lines(self, label: str, a: dict) -> list[str]:
        """판정 일치율 줄 "label x%(a/b건) · 최근 20건 x%(a/b건)".

        Args:
            label: 기간 이름(이번 달, 이번 분기, 연간).
            a: agreement_summary의 결과.

        Returns:
            Slack 본문 줄. 한 줄이 LINE_MAX자를 넘으면 두 줄로 나눈다.
        """
        cur = f"{label} {_ratio(a['match'], a['judged'])}"
        recent = f"최근 {RECENT_N}건 {_ratio(a['recent_match'], a['recent_n'])}"
        if _vlen(f"{cur} · {recent}") <= LINE_MAX:
            return [_item(f"{cur} · {recent}")]
        return [_item(cur), _item(recent)]

    def agreement_note(self) -> str:
        """판정 일치율 절 제목 뒤 설명을 만든다.

        Returns:
            "(CI agent 검수 결과와 {팀장 이름} 전환 비교)". 팀장 이름은 _name으로 줄인다.
        """
        return f"(CI agent 검수 결과와 {_name(self.lead_name)} 전환 비교)"

    def agreement_section(self, sp: Span, label: str, escalate: bool = False) -> Section:
        """판정 일치율 절(월간과 분기 묶음).

        Args:
            sp: 대상 기간.
            label: 기간 이름(이번 달, 이번 분기).
            escalate: True이면 검토 요청 비율 줄을 넣는다(분기 묶음).

        Returns:
            절.
        """
        a = agreement_summary(self.cases, sp)
        lead = _name(self.lead_name)
        lines = self.agreement_lines(label, a)
        if escalate:
            lines.append(_item(f"검토 요청 비율 {_ratio(a['escalate'], a['total'])}"))
        lines.append(_item(f"{lead} 확인까지 걸린 시간: {_median(lead_confirm_minutes(self.tickets, sp, self.lead))}"))
        return ("판정 일치율", self.agreement_note(), lines)

    def todo_section(self, sp: Span, follow: dict[str, tuple[str, str]]) -> Section:
        """팀장 할 일 절(월간 묶음). ready-to-done 전환 대기 ticket, 구두 피드백 대상, 지난달 피드백 대상 결과.

        Args:
            sp: 대상 기간.
            follow: 지난달 후보의 담당자 accountId -> (이름, 개선 여부 결과 값).

        Returns:
            절.
        """
        waiting = lead_wait_tickets(self.tickets, min(sp[1], self.now))
        lines = [_item(f"ready-to-done 전환 대기 {len(waiting)}건")]
        for t, days in waiting:
            lines.append(_sub(f"{_link(self.site, t.key)} {_who(t.assignee_name)} · 대기 {days}영업일"))
        cands = sorted(candidates(self.tickets, sp).items(), key=lambda x: (x[1].name.lower(), x[0]))
        lines.append(_item(f"구두 피드백 대상 {len(cands)}명"))
        for _, c in cands:
            rejected = [f"{key} 반려 {n}회" for key, n in c.rejected]
            lines += [_sub(x) for x in _capped_wrap(rejected, 1, f"{_name(c.name)}: ", unit="개")] or [
                _sub(_name(c.name))
            ]
            for cid, n in c.failed:
                head, name = f"{cid} ❌ {n}회", CHECK_NAMES.get(cid, "")
                lines.append(_sub2(f"{head}: {_shorten(name, LINE_MAX - len(head) - 2)}" if name else head))
        results = [f"{_name(name)} {res}" for name, res in sorted(follow.values(), key=lambda x: x[0].lower())]
        lines += _item_cont(_wrap("지난달 피드백 대상 결과: ", results or ["없음"]))
        return (f"{_name(self.lead_name)} 할 일", "", lines)

    def progress_section(self, sp: Span) -> Section:
        """팀 ticket 진행 절(월간 묶음). 월초 미완료 ticket의 진행, 새 ticket, 검색 한계 알림.

        Args:
            sp: 대상 기간.

        Returns:
            절.
        """
        ov = ticket_overview(self.tickets, sp, sp[0])
        head = f"월초 미완료 ticket {ov.existing}개"
        parts = [
            f"done {ov.updated_done}",
            f"업데이트 있음 {ov.updated - ov.updated_done}",
            f"업데이트 없음 {ov.idle_total}",
        ]
        lines = _item_cont(_wrap(f"{head}: ", parts, sep=" · "))
        lines += [_sub(x) for x in _capped_wrap(_status_counts(ov.idle), NEW_STATUS_LINES, "업데이트 없음 상태: ")]
        if not self.pr_ok:
            lines.append(_item("PR 검색 실패: PR 추가는 업데이트에서 뺌"))
        if self.pr_capped:
            lines.append(_item(f"PR 검색이 상한 {PR_LIMIT}건에 닿음"))
        lines.append(_item(f"이번 달 새 ticket {ov.new_total}개"))
        lines += [_sub(x) for x in _capped_wrap(_status_counts(ov.new), NEW_STATUS_LINES)]
        if len(self.tickets) >= fetch.SEARCH_LIMIT:
            lines.append(_item(f"검색 결과 상한 {fetch.SEARCH_LIMIT}개에 닿음: 빠진 ticket 있을 수 있음"))
        return ("팀 ticket 진행", "", lines)

    def review_section(
        self,
        sp: Span,
        with_prev: bool = False,
        repeat: bool = True,
        stop: bool = True,
        head: Iterable[str] = (),
        first_sub: Iterable[str] = (),
        tail: Iterable[str] = (),
    ) -> Section:
        """팀 검수 결과 절. 첫 검수 통과율, 최대 검수 반복, stop 사유 기록률 줄을 월간, 분기, 연간 묶음이 함께 쓴다.

        Args:
            sp: 대상 기간.
            with_prev: 첫 검수 통과율 줄에 전월 값을 붙인다. 전월 첫 검수 comment가 없으면 "(전월 기록 없음)"이다.
            repeat: 최대 검수 반복 줄을 넣는다.
            stop: stop 사유 기록률 줄을 넣는다. 대상(R4 행)이 없으면 "대상 없음"이다.
            head: 첫 검수 통과율 줄 앞에 둘 줄(분기 묶음의 ❌ 상위 줄).
            first_sub: 첫 검수 통과율 줄 아래에 둘 하위 줄(연간 묶음의 분기별 줄).
            tail: 마지막에 둘 줄(연간 묶음의 분기별 만족률 줄).

        Returns:
            절.
        """
        passed, total = pass_count(first_reviews(self.tickets, sp))
        first = f"첫 검수 통과율 {_ratio(passed, total)}"
        if with_prev:
            prev_pass, prev_total = pass_count(first_reviews(self.tickets, self.prev))
            first += f" (전월 {_rate(prev_pass, prev_total)})" if prev_total else " (전월 기록 없음)"
        lines = [*head, _item(first), *first_sub]
        if repeat:
            lines.append(_item(f"최대 검수 반복 {_times(*max_request_count(self.tickets, sp))}"))
        if stop:
            stop_ok, stop_n = r4_count(self.tickets, sp)
            lines.append(_item(f"stop 사유 기록률 {_ratio(stop_ok, stop_n) if stop_n else '대상 없음'}"))
        return ("팀 검수 결과", "", [*lines, *tail])

    def member_section(self, sp: Span, stop: bool = False, idle: bool = False, include: Iterable[str] = ()) -> Section:
        """팀원별 검수 결과 절. 담당자 전원을 이름 순으로 code block 표에 적는다.

        Args:
            sp: 대상 기간.
            stop: True이면 stop 사유 칸을 넣는다(분기 묶음).
            idle: True이면 업데이트 없음 칸을 넣는다(월간 묶음).
            include: 기록이 없어도 넣을 담당자 accountId.

        Returns:
            절. 담당자가 없으면 "• 기록 없음" 한 줄이다.
        """
        rows = member_rows(self.tickets, sp, include=include)
        if not rows:
            return ("팀원별 검수 결과", "", [_item("기록 없음")])
        header = [*MEMBER_HEAD, *(["stop 사유"] if stop else []), *(["업데이트 없음"] if idle else [])]
        table = []
        for r in rows:
            cells = [table_name(r.name), _cell(*r.first), _times(r.max_request[0])]
            if stop:
                cells.append(_cell(*r.stop))
            if idle:
                cells.append(f"{r.idle}개")
            table.append(cells)
        return ("팀원별 검수 결과", "", member_table(header, table))

    def claude_section(
        self, sp: Span, prev: Span, prev_name: str, monthly: bool = False, cost_sub: Iterable[str] = ()
    ) -> Section:
        """Claude 사용량 절. 월간, 분기, 연간 묶음이 함께 쓴다.

        API 환산 금액, 자동 검수 소요 시간, 비용 상위 ticket 순으로 적는다.
        API 환산 금액의 증감은 (대상 기간 - 직전 기간) / 직전 기간 × 100을 정수로 반올림한 값이다.
        직전 기간 API 환산 비용이 0이면 "직전 기록 없음"으로 적는다.

        Args:
            sp: 대상 기간.
            prev: 직전 기간.
            prev_name: 직전 기간 이름(전월, 전 분기, 전년).
            monthly: 월간 묶음이면 True. 사용량 많음(self.high)이 True면 API 환산 금액 줄에 표시를 붙인다.
            cost_sub: API 환산 금액 줄 아래에 둘 하위 줄(연간 묶음의 분기별 줄).

        Returns:
            절.
        """
        cur, before = usage(self.tickets, sp), usage(self.tickets, prev)
        if round(before.total_cost, 6) <= 0:
            notes = ["직전 기록 없음"]
        else:
            change = round((cur.total_cost - before.total_cost) / before.total_cost * 100)
            notes = [f"{prev_name} {_usd(before.total_cost)}, {change:+d}%"]
        cost = f"API 환산 금액 {_usd(cur.total_cost)}"
        high = monthly and self.high[0] is True
        if high and _vlen(f"{cost} ({', '.join([*notes, '사용량 많음'])})") <= LINE_MAX:
            notes.append("사용량 많음")
            high = False
        lines = [_item(f"{cost} ({', '.join(notes)})")]
        if high:
            lines.append(_sub("사용량 많음"))
        if cur.missing_cost:
            lines.append(_sub(f"비용 기록 없는 실행 {cur.missing_cost}건은 0 USD로 셈"))
        lines += cost_sub
        lines.append(_item(f"자동 검수 소요 시간 {_seconds(feedback_minutes(self.tickets, sp))}"))
        lines += top_ticket_lines(self.tickets, sp, self.site)
        return ("Claude 사용량", "", lines)

    def monthly_message(self) -> str:
        """월간 묶음 메시지.

        Returns:
            mrkdwn 문자열.
        """
        sp = self.cur
        prev_cands = candidates(self.tickets, self.prev)
        results = followup(prev_cands, self.tickets, sp, self.prev)
        follow = {aid: (name, res) for aid, (name, res, _) in zip(prev_cands, results)}
        sections = [
            self.todo_section(sp, follow),
            self.agreement_section(sp, "이번 달"),
            self.progress_section(sp),
            self.review_section(sp, with_prev=True),
            self.member_section(sp, idle=True, include=follow),
            self.claude_section(sp, self.prev, "전월", monthly=True),
        ]
        return self.assemble(f"[{self.month} jira-doc 월간 보고]", sp, sections)

    def kr_section(self, sp: Span) -> Section:
        """KR 진행 절(분기 묶음). KR별 하위 Task의 done 수와 결과 산출물 달성률.

        Args:
            sp: 대상 기간.

        Returns:
            절. KR 행은 KR_MAX개까지 적고 나머지는 "외 n개"로 줄인다.
        """
        rows = kr_rows(self.tickets, sp)
        lines = [_item("KR별 하위 Task" + ("" if rows else ": -"))]
        for r in rows[:KR_MAX]:
            rate = _pct(r.achieved, r.expected, "개") if r.expected else "-"
            miss = f"(달성 요약 줄 없음 {r.no_line}개)" if r.no_line else ""
            lines += _cont(_wrap(f"{r.key or _esc(r.name)}: ", [f"done {r.done}개", f"달성률 {rate}{miss}"]))
        if len(rows) > KR_MAX:
            lines.append(_sub(f"외 {len(rows) - KR_MAX}개"))
        return ("KR 진행", "", lines)

    def quarterly_message(self) -> str:
        """분기 묶음 메시지.

        Returns:
            mrkdwn 문자열.
        """
        sp = self.quarter
        top = sorted(fail_counts(self.tickets, sp).items(), key=_rank)[:TOP_QUARTER]
        fails = _wrap(f"❌ 상위 {TOP_QUARTER}개: ", [f"{cid} {n}" for cid, n in top]) or [f"❌ 상위 {TOP_QUARTER}개: -"]
        first = quarter_first(self.month)
        y, m = map(int, self.month.split("-"))
        sections = [
            self.agreement_section(sp, "이번 분기", escalate=True),
            self.kr_section(sp),
            self.review_section(sp, stop=False, head=_item_cont(fails)),
            self.member_section(sp, stop=True),
            self.claude_section(sp, months_span(add_months(first, -3), add_months(first, -1)), "전 분기"),
        ]
        return self.assemble(f"[{y} Q{(m - 1) // 3 + 1} jira-doc 분기 보고]", sp, sections)

    def yearly_message(self) -> str:
        """연간 묶음 메시지. 분기별 값은 그 분기에 기록이 없으면 "-"로 적는다.

        만족률은 연간 ❌ 상위 TOP_YEAR개 검사 ID의 분기별 값이다. 같은 횟수면 검사 ID 순(_rank)이다.

        Returns:
            mrkdwn 문자열.
        """
        sp = months_span(f"{self.year}-01", f"{self.year}-12")
        quarters = self.quarters()

        def per_quarter(value: Callable[[str, Span], str]) -> list[str]:
            return [f"{name} {value(name, qs)}" for name, qs in quarters]

        def agree(_: str, qs: Span) -> str:
            q = agreement_summary(self.cases, qs)
            return _cell(q["match"], q["judged"])

        def first_pass(_: str, qs: Span) -> str:
            return _cell(*pass_count(first_reviews(self.tickets, qs)))

        def cost(_: str, qs: Span) -> str:
            u = usage(self.tickets, qs)
            return f"{u.total_cost:.2f}" if u.total_runs else "-"

        a = agreement_summary(self.cases, sp)
        agree_lines = [_item(f"연간 {_ratio(a['match'], a['judged'])}"), *_cont(_wrap("분기별: ", per_quarter(agree)))]
        top = [cid for cid, _ in sorted(fail_counts(self.tickets, sp).items(), key=_rank)[:TOP_YEAR]]
        sat = {name: check_satisfaction(self.tickets, qs) for name, qs in quarters}
        satisfied = [_item(f"❌ 상위 {TOP_YEAR}개의 분기별 만족률" + ("" if top else ": -"))]
        for cid in top:
            items = per_quarter(lambda name, _, cid=cid: _cell(*sat[name].get(cid, (0, 0))))
            satisfied += _cont(_wrap(f"{cid}: ", items))
        review = self.review_section(
            sp, repeat=False, stop=False, first_sub=_cont(_wrap("분기별: ", per_quarter(first_pass))), tail=satisfied
        )

        prev_year = f"{int(self.year) - 1:04d}"
        prev = months_span(f"{prev_year}-01", f"{prev_year}-12")
        cost_sub = _cont(_wrap("분기별: ", per_quarter(cost)))
        sections = [
            ("판정 일치율", self.agreement_note(), agree_lines),
            review,
            self.member_section(sp),
            self.claude_section(sp, prev, "전년", cost_sub=cost_sub),
        ]
        return self.assemble(f"[{self.year} jira-doc 연간 보고]", sp, sections)

    def messages(self) -> list[str]:
        """팀장 채널로 보낼 Slack 메시지 목록. 묶음마다 메시지 하나다.

        월간 묶음은 매달, 분기 묶음은 대상 달이 3, 6, 9, 12월이면, 연간 묶음은 12월이면 이 순서로 붙는다.

        Returns:
            mrkdwn 문자열 목록.
        """
        out = [self.monthly_message()]
        if int(self.month[5:]) % 3 == 0:
            out.append(self.quarterly_message())
        if self.month.endswith("-12"):
            out.append(self.yearly_message())
        return out

    def summary_lines(self) -> list[str]:
        """Summary 탭에 남길 팀 합계 줄. 담당자 이름, 담당자별 수치, 구두 피드백 대상 후보는 넣지 않는다.

        Returns:
            markdown 줄.
        """
        cur, sp = self.cur_usage, self.cur
        fb = feedback_minutes(self.tickets, sp)
        ov = ticket_overview(self.tickets, sp, sp[0])
        a = agreement_summary(self.cases, sp)
        wait_n, wait_days = lead_wait(self.tickets, min(sp[1], self.now))
        idle = f"({', '.join(_status_counts(ov.idle))})" if ov.idle else ""
        lines = [
            f"### jira-doc 정기 보고 {self.month} (팀 합계)",
            "",
            f"- Claude 사용량: 실행 {cur.total_runs}건, API 환산 비용 {_usd(cur.total_cost)}",
            f"- 사용량 많음 판정: {self.high[1]}({'; '.join(self.high[2])})",
            *(f"- {ko}: 실행 {cur.runs[b]}건, {_usd(cur.cost[b])}" for b, ko in BRANCHES.items()),
            "- Claude 토큰: " + ", ".join(f"{ko} {cur.tokens[k]:,}" for k, ko in TOKEN_KO.items()),
            f"- 기존 ticket: {ov.existing}개(업데이트 {ov.updated}개, 그중 done 전환 {ov.updated_done}개)",
            f"- 업데이트 없는 기존 ticket: {ov.idle_total}개{idle}",
            f"- 새 ticket: {ov.new_total}개",
        ]
        if not self.pr_ok:
            lines.append("- PR 검색 실패: PR 추가는 업데이트에서 뺌")
        if self.pr_capped:
            lines.append(f"- PR 검색이 상한 {PR_LIMIT}건에 닿음")
        lines += [
            f"- 첫 검수 통과율: {_ratio(*pass_count(first_reviews(self.tickets, sp)))}",
            f"- 최대 검수 반복 횟수: {_times(*max_request_count(self.tickets, sp))}",
            f"- stop 사유 기록률: {_ratio(*r4_count(self.tickets, sp))}",
            f"- 자동 검수 소요 시간: {_seconds(fb)}",
            f"- 판정 일치율: {_ratio(a['match'], a['judged'])}",
            f"- ready-to-done ticket: {wait_n}건(최장 {wait_days}영업일)",
            f"- request 전환 뒤 상태 변경까지: {_median(lead_confirm_minutes(self.tickets, sp, self.lead))}",
        ]
        if int(self.month[5:]) % 3 == 0:
            q = agreement_summary(self.cases, self.quarter)
            lines.append(f"- 분기 판정 일치율: {_ratio(q['match'], q['judged'])}")
        lines += ["- 담당자별 수치와 구두 피드백 대상 후보는 팀장 채널 메시지에만 적음", ""]
        return lines
