"""정기 보고 Slack 본문의 숫자와 문자열 서식, 줄 감싸기, 팀원별 표, 비용 상위 ticket 줄."""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Iterable

from src.common.text import fmt
from src.constant.slack import SLACK_INDENT
from src.jira.report.model import BRANCHES, Span, Ticket
from src.jira.report.period import _in

LINE_MAX = 50  # 줄 하나의 글자 수 상한(목록 기호, 들여쓰기, Slack 링크 문법 `<url|`과 `>` 제외)
NAME_MAX = 12  # 담당자 이름 글자 수 상한(code block 표 안에서는 화면 폭 칸 수). 넘으면 자르고 "…"를 붙인다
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


def _times(n: int, key: str = "") -> str:
    """횟수 값 "n회(키)". 0이면 "-"."""
    if not n:
        return "-"
    return f"{n}회({key})" if key else f"{n}회"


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
    """담당자 표시 이름. NAME_MAX자를 넘으면 자르고 "…"를 붙인다. Slack 제어 문자는 바꾼다."""
    return _esc(name if len(name) <= NAME_MAX else name[:NAME_MAX] + "…")


def _who(name: str) -> str:
    """담당자 표시 문구. 이름이 비었으면(담당자 없음) "-", 아니면 _name."""
    return _name(name) if name else "-"


def _shorten(text: str, room: int) -> str:
    """text가 room자를 넘으면 앞 room-1자와 "…"로 줄인다."""
    return text if len(text) <= room else text[: room - 1] + "…"


def _width(text: str) -> int:
    """고정폭 글꼴에서 text가 차지하는 칸 수. 한글, 한자 같은 넓은 글자는 2칸, 그 밖의 글자는 1칸으로 센다."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def _cut_width(text: str, room: int) -> str:
    """text가 room칸을 넘으면 "…"를 붙여 room칸 이내로 줄인다. 글자를 앞에서부터 칸 수(_width)로 센다."""
    if _width(text) <= room:
        return text
    kept = ""
    for c in text:
        if _width(kept + c) > room - 1:
            break
        kept += c
    return kept + "…"


def table_name(name: str) -> str:
    """code block 표에 적는 담당자 이름.

    백틱을 모두 지운다. 지운 뒤 비거나 공백뿐이면 "-"를 적는다. 화면 폭이 NAME_MAX칸을 넘으면 "…"를 붙여 줄인다.

    Args:
        name: 담당자 이름.

    Returns:
        표 안에 적는 이름.
    """
    clean = name.replace("`", "")
    return _cut_width(clean if clean.strip() else "-", NAME_MAX)


def member_table(header: list[str], rows: list[list[str]], limit: int = LINE_MAX) -> list[str]:
    """담당자별 표를 Slack code block 줄로 만든다.

    칸은 가장 넓은 값에 맞춰 공백으로 채우고(한글은 2칸으로 센다) 줄 끝 공백은 지운다. 칸 사이는 공백 두 칸이고,
    줄(머리 줄 포함)의 화면 폭이 limit칸을 넘으면 한 칸으로 줄인다. 그래도 넘으면 첫 칸(이름)을 줄인다.
    칸 값의 &, <, >는 채운 뒤에 바꾼다(Slack은 code block 안에서도 메시지 전체의 escape를 요구한다).
    그래서 채우는 칸 수는 바꾸기 전 문자열로 센다.

    Args:
        header: 칸 이름 목록.
        rows: 줄마다의 칸 값 목록(칸 수는 header와 같다). 첫 칸은 담당자 이름이다.
        limit: 줄의 화면 폭 상한.

    Returns:
        "```"로 시작하고 끝나는 줄 목록.
    """
    widths = [max(_width(r[i]) for r in [header, *rows]) for i in range(len(header))]
    gap = 2
    if sum(widths) + gap * (len(widths) - 1) > limit:
        gap = 1
    over = sum(widths) + gap * (len(widths) - 1) - limit
    if over > 0:  # 이름이 가장 긴 줄이 limit칸에 들도록 첫 칸을 줄인다. 머리 칸 이름보다는 줄이지 않는다
        room = max(widths[0] - over, _width(header[0]))
        rows = [[_cut_width(r[0], room), *r[1:]] for r in rows]
        widths[0] = max(_width(r[0]) for r in [header, *rows])
    body = [
        (" " * gap).join(_esc(c) + " " * (w - _width(c)) for c, w in zip(r, widths)).rstrip() for r in [header, *rows]
    ]
    return ["```", *body, "```"]


def top_ticket_lines(tickets: Iterable[Ticket], sp: Span, site: str = "") -> list[str]:
    """비용 상위 ticket 줄. 기간 안 실행의 API 환산 비용 합이 큰 ticket TOP_TICKETS개를 적는다.

    기간 안 실행이 1건 이상인 ticket만 넣는다. 비용이 없는 실행은 0으로 더한다. 같은 비용이면 ticket 키 순
    (짧은 키, 사전 순)이다. ticket마다 한 줄 "<링크|키> 담당자 n.nn USD: 갈래 n · 갈래 n"이다.
    갈래는 기간 안 실행을 BRANCHES 순서로 센 횟수이고 0회 갈래는 뺀다. 줄이 LINE_MAX자를 넘으면 뒤 갈래부터
    "외 n종"으로 줄인다.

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
        prefix = f"{_link(site, t.key)} {_who(t.assignee_name)} {_usd(cost)}: "
        reasons = [f"{ko} {branches[b]}" for b, ko in BRANCHES.items() if branches[b]]
        lines.append(_sub(_capped_wrap(reasons, 1, prefix, " · ")[0]))
    return lines
