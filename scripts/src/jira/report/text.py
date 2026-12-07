"""정기 보고 Slack 본문의 숫자와 문자열 서식, 줄 감싸기, 팀원별 표, 비용 상위 ticket 줄."""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Iterable

from src.common.text import fmt
from src.constant.check import CHECK_NAMES
from src.constant.slack import SLACK_INDENT
from src.jira.report.model import BRANCHES, Span, Ticket
from src.jira.report.period import _in

LINE_MAX = 50  # 줄 하나의 글자 수 상한(목록 기호, 들여쓰기, Slack 링크 문법 `<url|`과 `>` 제외)
COL_GAP = "  "  # code block 표 칸 사이
TOP_TICKETS = 3  # Claude 사용량 절에 적는 비용 상위 ticket 수
LINK_RE = re.compile(r"<[^|>]*\|([^>]*)>")  # Slack 링크 문법 <url|표시 문구>


def _rate(a: int, b: int) -> str:
    """백분율 값 "x%"(소수 첫째 자리). b는 0이 아니어야 한다."""
    return f"{a / b * 100:.1f}%"


def _pct(a: int, b: int, unit: str = "건") -> str:
    """비율 값 "x%(a/b건)". 분모가 0이면 "기록 없음"."""
    return f"{_rate(a, b)}({a}/{b}{unit})" if b else "기록 없음"


def _ratio(a: int, b: int) -> str:
    """비율 값 "x%(a/b건)". 분모가 0이면 기록 없음 표시 "-"."""
    return _pct(a, b) if b else "-"


def _cell(a: int, b: int) -> str:
    """표 칸의 비율 값 "x%(a/b)". 분모가 0이면 "-"."""
    return _pct(a, b, "") if b else "-"


def _times(n: int, key: str = "", site: str = "") -> str:
    """횟수 값 "n회(키)". 0이면 "-". site가 있으면 키에 Jira 링크를 건다."""
    if not n:
        return "-"
    return f"{n}회({_link(site, key)})" if key else f"{n}회"


def _dur(minutes: float) -> str:
    """시간 값. 60분 미만은 분, 그 이상은 시간으로 적는다."""
    return f"{fmt(minutes)}분" if minutes < 60 else f"{fmt(minutes / 60)}시간"


def _median(values: list[float]) -> str:
    """중앙값과 표본 수 "중앙값 30분(5건)". 표본이 없으면 "-"."""
    return f"중앙값 {_dur(statistics.median(values))}({len(values)}건)" if values else "-"


def _seconds(minutes: list[float]) -> str:
    """자동 검수 소요 시간 값 "평균 390초(120–900초, 24건)". 초는 반올림한 정수다. 기록이 없으면 "-"."""
    if not minutes:
        return "-"
    secs = [m * 60 for m in minutes]
    return f"평균 {round(statistics.mean(secs))}초({round(min(secs))}–{round(max(secs))}초, {len(secs)}건)"


def _usd(x: float) -> str:
    return f"{x:.2f} USD"


def _item(text: str) -> str:
    """Slack 본문의 절 아래 첫 단계 줄. "• "를 붙인다."""
    return f"• {text}"


def _sub(text: str, depth: int = 1) -> str:
    """Slack 본문의 항목 아래 줄. depth 단계만큼 SLACK_INDENT로 들여 쓰고 1단계는 "◦", 2단계 이상은 "‣"를 붙인다."""
    return f"{SLACK_INDENT * depth}{'◦' if depth == 1 else '‣'} {text}"


def _sub2(text: str) -> str:
    """Slack 본문의 항목 아래 2단계 줄(_sub의 depth 2)."""
    return _sub(text, 2)


def _cont(lines: list[str], depth: int = 1) -> list[str]:
    """감싼 줄 목록을 하위 줄로 바꾼다. 첫 줄은 depth 단계, 이어지는 줄은 한 단계 더 들여 쓴다."""
    return [_sub(x, depth if i == 0 else depth + 1) for i, x in enumerate(lines)]


def _item_cont(lines: list[str]) -> list[str]:
    """감싼 줄 목록을 첫 단계 줄로 바꾼다. 첫 줄은 "• ", 이어지는 줄은 한 단계(◦) 들여 쓴다."""
    return [_item(x) if i == 0 else _sub(x) for i, x in enumerate(lines)]


def _esc(text: str) -> str:
    """Slack이 제어 문자로 읽는 &, <, >를 바꾼다."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _vlen(text: str) -> int:
    """줄의 글자 수. Slack 링크 문법 `<url|표시 문구>`는 표시 문구만 센다."""
    return len(LINK_RE.sub(r"\1", text))


def _link(site: str, key: str) -> str:
    """ticket 키의 Slack 링크 `<site/browse/키|키>`. site가 비면 키만 돌려준다."""
    return f"<{site}/browse/{key}|{key}>" if site else key


def _wrap(prefix: str, items: list[str], limit: int = LINE_MAX, sep: str = ", ") -> list[str]:
    """prefix 뒤에 items를 sep로 이어 적고, 한 줄이 limit자를 넘으면 다음 줄로 넘긴다.

    Args:
        prefix: 첫 줄 앞 문구.
        items: 이어 적을 값.
        limit: 줄 글자 수 상한(목록 기호와 Slack 링크 문법 제외).
        sep: 값 사이 구분자.

    Returns:
        줄 목록. items가 비었으면 빈 목록.
    """
    lines: list[str] = []
    cur = ""
    for item in items:
        if not cur:
            cur = f"{prefix}{item}"
        elif _vlen(f"{cur}{sep}{item}") > limit:
            lines.append(cur)
            cur = item
        else:
            cur = f"{cur}{sep}{item}"
    return [*lines, cur] if cur else lines


def _wrap_paren(prefix: str, items: list[str], sep: str = ", ") -> list[str]:
    """_wrap으로 나눈 줄의 끝에 닫는 괄호를 붙인다.

    Args:
        prefix: 첫 줄 앞 문구. 여는 괄호를 포함한다(예: "구두 피드백 대상 2명(").
        items: 이어 적을 값.
        sep: 값 사이 구분자.

    Returns:
        줄 목록. 마지막 줄 끝에 ")"가 있고, 닫는 괄호를 포함해 줄마다 LINE_MAX자 이내다. items가 비었으면 빈 목록.
    """
    lines = _wrap(prefix, items, LINE_MAX - 1, sep)
    return [*lines[:-1], f"{lines[-1]})"] if lines else lines


def _capped_paren(prefix: str, items: list[str], unit: str = "명", sep: str = ", ") -> str:
    """prefix 뒤에 items를 sep로 이어 적고 ")"로 닫은 한 줄. LINE_MAX자를 넘으면 뒤 값부터 "외 n명"으로 줄인다.

    Args:
        prefix: 줄 앞 문구. 여는 괄호를 포함한다(예: "구두 피드백 대상 9명(").
        items: 이어 적을 값.
        unit: "외 n명"의 단위.
        sep: 값 사이 구분자.

    Returns:
        한 줄. 닫는 괄호를 포함해 LINE_MAX자 이내다. 첫 값만 적어도 넘으면 첫 값은 줄이지 않고 적는다(이 줄은
        LINE_MAX 상한에서 뺀다). 값이 둘 이상이면 나머지는 "외 n명"이다.
    """
    for rest in range(len(items)):
        shown = items[: len(items) - rest] + ([f"외 {rest}{unit}"] if rest else [])
        line = f"{prefix}{sep.join(shown)})"
        if _vlen(line) <= LINE_MAX:
            return line
    rest = len(items) - 1
    return f"{prefix}{sep.join(items[:1] + ([f'외 {rest}{unit}'] if rest else []))})"


def _capped_wrap(items: list[str], max_lines: int, prefix: str = "", sep: str = ", ", unit: str = "종") -> list[str]:
    """_wrap으로 나눈 줄이 max_lines를 넘으면 뒤 값부터 "외 n종"(unit이 "개"이면 "외 n개")으로 줄인다.

    Args:
        items: 이어 적을 값.
        max_lines: 줄 수 상한.
        prefix: 첫 줄 앞 문구.
        sep: 값 사이 구분자.
        unit: "외 n종"의 단위.

    Returns:
        줄 목록. items가 비었으면 빈 목록.
    """
    for rest in range(len(items) + 1):
        shown = items[: len(items) - rest] + ([f"외 {rest}{unit}"] if rest else [])
        lines = _wrap(prefix, shown, sep=sep)
        if len(lines) <= max_lines:
            return lines
    return [f"{prefix}외 {len(items)}{unit}"]


def _name(name: str) -> str:
    """담당자 표시 이름. 줄이지 않고 Slack 제어 문자만 바꾼다."""
    return _esc(name)


def check_name(cid: str) -> str:
    """메시지에 적는 검사 이름. CHECK_NAMES에 없는 검사 ID는 ID를 그대로 적는다. Slack 제어 문자는 바꾼다.

    Args:
        cid: 검사 ID(예: "T2").

    Returns:
        검사 이름. 줄이지 않는다.
    """
    return _esc(CHECK_NAMES.get(cid) or cid)


def _who(name: str) -> str:
    """담당자 표시 문구. 이름이 비었으면(담당자 없음) "-", 아니면 _name."""
    return _name(name) if name else "-"


def _width(text: str) -> int:
    """고정폭 글꼴에서 text가 차지하는 칸 수. 한글, 한자 같은 넓은 글자는 2칸, 그 밖의 글자는 1칸으로 센다."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def table_name(name: str) -> str:
    """code block 표에 적는 담당자 이름.

    백틱을 모두 지운다. 지운 뒤 비거나 공백뿐이면 "-"를 적는다. 이름은 줄이지 않는다.

    Args:
        name: 담당자 이름.

    Returns:
        표 안에 적는 이름.
    """
    clean = name.replace("`", "")
    return clean if clean.strip() else "-"


def member_table(header: list[str], rows: list[list[str]]) -> list[str]:
    """담당자별 표를 Slack code block 줄로 만든다.

    칸은 가장 넓은 값에 맞춰 공백으로 채우고(한글은 2칸으로 센다) 줄 끝 공백은 지운다. 칸 사이는 항상 COL_GAP(공백
    두 칸)이다. 표 행은 LINE_MAX 상한에서 빼서 줄이지 않는다. 칸 값의 &, <, >는 채운 뒤에 바꾼다(Slack은
    code block 안에서도 메시지 전체의 escape를 요구한다). 그래서 채우는 칸 수는 바꾸기 전 문자열로 센다.

    Args:
        header: 칸 이름 목록.
        rows: 줄마다의 칸 값 목록(칸 수는 header와 같다). 첫 칸은 담당자 이름이다.

    Returns:
        "```"로 시작하고 끝나는 줄 목록.
    """
    widths = [max(_width(r[i]) for r in [header, *rows]) for i in range(len(header))]
    body = [COL_GAP.join(_esc(c) + " " * (w - _width(c)) for c, w in zip(r, widths)).rstrip() for r in [header, *rows]]
    return ["```", *body, "```"]


def ticket_list_lines(tickets: Iterable[Ticket], site: str = "") -> list[str]:
    """ticket 목록을 한 줄에 하나씩 적은 둘째 하위 줄. 줄 꼴은 "<링크|키> 담당자: 제목"이다.

    ticket 키 순(짧은 키, 사전 순)이다. 담당자가 없으면 "-"를 적는다. 제목은 Slack 제어 문자를 바꾼 뒤 전체를
    적는다. 줄이 LINE_MAX자를 넘어도 자르거나 감싸지 않는다(LINE_MAX 상한에서 뺀 줄). 제목이 비면 ": "와
    제목을 적지 않는다.

    Args:
        tickets: ticket 기록.
        site: Jira 사이트 주소. 비면 키에 링크를 걸지 않는다.

    Returns:
        Slack 본문 줄. tickets가 비었으면 빈 목록.
    """
    lines = []
    for t in sorted(tickets, key=lambda t: (len(t.key), t.key)):
        head = f"{_link(site, t.key)} {_who(t.assignee_name)}"
        title = t.title.strip()
        lines.append(_sub2(f"{head}: {_esc(title)}" if title else head))
    return lines


def top_ticket_lines(tickets: Iterable[Ticket], sp: Span, site: str = "") -> list[str]:
    """비용 상위 ticket 줄. 기간 안 실행의 API 환산 비용 합이 큰 ticket TOP_TICKETS개를 적는다.

    기간 안 실행이 1건 이상인 ticket만 넣는다. 비용이 없는 실행은 0으로 더한다. 같은 비용이면 ticket 키 순
    (짧은 키, 사전 순)이다. ticket마다 첫 줄 "<링크|키> 담당자 n.nn USD" 아래 하위 줄에 갈래를 적는다.
    갈래는 기간 안 실행을 BRANCHES 순서로 센 횟수 "갈래 n"이고 0회 갈래는 뺀다. 갈래 줄이 LINE_MAX자를 넘으면
    다음 하위 줄로 감싼다.

    Args:
        tickets: ticket 기록.
        sp: 기간.
        site: Jira 사이트 주소. 비면 키에 링크를 걸지 않는다.

    Returns:
        Slack 본문 줄. 기간 안 실행이 없으면 "• 비용 상위 ticket: -" 한 줄.
    """
    rows: list[tuple[Ticket, float, Counter]] = []
    for t in tickets:
        runs = [r for r in t.runs if _in(r.at, sp)]
        if runs:
            rows.append((t, sum(r.cost or 0.0 for r in runs), Counter(r.branch for r in runs)))
    if not rows:
        return [_item("비용 상위 ticket: -")]
    rows.sort(key=lambda x: (-round(x[1], 6), len(x[0].key), x[0].key))
    lines = [_item("비용 상위 ticket")]
    for t, cost, branches in rows[:TOP_TICKETS]:
        lines.append(_sub(f"{_link(site, t.key)} {_who(t.assignee_name)} {_usd(cost)}"))
        lines += [_sub2(x) for x in _wrap("", [f"{ko} {branches[b]}" for b, ko in BRANCHES.items() if branches[b]])]
    return lines
