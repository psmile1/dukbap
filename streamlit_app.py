"""덕밥 MVP — Streamlit 버전.

실행:  pip install -r requirements.txt
       streamlit run streamlit_app.py      → http://localhost:8501

화면은 Figma "덕밥 wireframe 수정"의 13개 화면, 추천 규칙은 기획안 5장을 따른다.
추천·영업시간·학점 계산은 logic.py, 식당 데이터는 places.py, 저장은 storage.py (Flask 버전과 같은 파일).
"""
import base64
import html
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

import logic as L
import storage

HERE = Path(__file__).parent
KST = timezone(timedelta(hours=9))          # 서버가 해외(UTC)에 있어도 한국 시각으로 영업 여부를 계산
REVIEW_TAGS = ["가성비", "혼밥", "빠른 식사", "양이 많아요", "학교와 가까워요"]
EXPLORE_KINDS = ["전체", "한식", "일식", "카페"]

def asset_path(name):
    """이미지는 assets/ 폴더에 있어도, 폴더 없이 바로 옆에 있어도 찾는다"""
    for d in (HERE / "assets", HERE):
        if (d / name).exists():
            return d / name
    return HERE / "assets" / name


st.set_page_config(page_title="덕밥 · 오늘 뭐 먹지?", page_icon=str(asset_path("deoksae.png")),
                   layout="centered", initial_sidebar_state="collapsed")
S = st.session_state


# ============================================================ 공통 도구
def esc(x):
    return html.escape(str(x), quote=True)


def md(h):
    st.markdown(h, unsafe_allow_html=True)


@st.cache_resource
def img_src(name):
    data = base64.b64encode(asset_path(name).read_bytes()).decode()
    return f"data:image/png;base64,{data}"


def css_text():
    return (HERE / "style.css").read_text(encoding="utf-8")


def now():
    """현재 시각(한국). 시연 도구로 요일·시각을 바꿨으면 그 값"""
    real = datetime.now(KST).replace(tzinfo=None)
    o = S.get("time_override")
    if not o:
        return real
    d = real + timedelta(days=(o["day"] - L.js_day(real)) % 7)
    h, m = map(int, o["time"].split(":"))
    return d.replace(hour=h, minute=m, second=0, microsecond=0)


def today_key():
    return datetime.now(KST).strftime("%Y-%m-%d")


def short_date(key):
    if key == today_key():
        return "오늘"
    _, m, d = key.split("-")
    return f"{m}.{d}"


# ============================================================ 상태 · 화면 이동
PAGES = ("splash", "home", "select", "results", "random", "explore", "place", "reviews", "myreviews",
         "write", "done", "favorites", "rewards", "coupon", "my")


def init_state():
    qp = st.query_params
    uid = qp.get("u", "")
    if not re.fullmatch(r"[0-9a-f]{32}", uid or ""):
        uid = uuid.uuid4().hex
    S.uid = uid
    page = qp.get("p", "splash")
    S.page = page if page in PAGES else "splash"
    raw = qp.get("i", "")
    S.pid = raw if raw else None
    S.stack = []
    S.sel = {}
    S.ex = {"kind": "전체", "open": True, "budget": False, "solo": False, "sort": "grade", "q": ""}
    S.rand_id = None
    S.rv_grade, S.rv_tags, S.rv_error = "", [], None
    S.rv_filter = "전체"
    S.confirm_reset = False
    S.inited = True


def go(page, pid=None, push=True):
    if push:
        S.stack = (S.stack + [(S.page, S.pid)])[-20:]
    S.page, S.pid = page, (str(pid) if pid is not None else None)
    S.rv_error = None
    S.scroll_top = True
    if page == "write":
        S.rv_grade, S.rv_tags, S.rv_text = "", [], ""
    if page in ("reviews", "myreviews"):
        S.rv_filter = "전체"


def goto_root(page):
    """하단 탭 이동: 이동 기록을 비운다"""
    S.stack = []
    go(page, push=False)


def go_back(default, pid=None):
    if S.stack:
        S.page, S.pid = S.stack.pop()
        S.scroll_top = True
        S.rv_error = None
    else:
        go(default, pid, push=False)


def sync_url():
    q = {"u": S.uid, "p": S.page}
    if S.pid:
        q["i"] = S.pid
    if dict(st.query_params) != q:
        st.query_params.from_dict(q)


def place_id():
    """주소의 식당 번호가 올바른 식당이 아니면 None"""
    try:
        pid = int(S.pid)
    except (TypeError, ValueError):
        return None
    return pid if L.get_place(pid) else None


# ============================================================ 공통 컴포넌트
def header(title, back=None):
    """back = (기본 목적지, 식당 번호) 또는 None. 화살표 위에 투명한 버튼을 겹쳐 놓는다."""
    with st.container(key="hdr"):
        arrow = ('<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" style="margin-left:-4px">'
                 '<path d="M15 5l-7 7 7 7" stroke="#1a1a1a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
                 if back else "")
        md(f'<div class="hdr-html">{arrow}<span class="hdr-title">{esc(title)}</span></div>')
        if back:
            st.button("뒤로", key="back_btn", on_click=go_back, args=back)


def nav(active):
    items = [("home", "홈"), ("explore", "탐색"), ("favorites", "찜"), ("rewards", "리워드"), ("my", "마이")]
    with st.container(key="nav", horizontal=True):
        for key, label in items:
            st.button(label, key=f"tab_{key}", type="primary" if key == active else "secondary",
                      on_click=goto_root, args=(key,))


def chip_row(group, options, is_on, on_click):
    """options = [(값, 글자)]. 눌린 칩은 primary 색."""
    with st.container(key=f"chips-{group}", horizontal=True):
        for val, label in options:
            st.button(label, key=f"{group}__{val}", type="primary" if is_on(val) else "secondary",
                      on_click=on_click, args=(val,))


def static_chip(label, on=False):
    return f'<span class="chip{" on" if on else ""}">{esc(label)}</span>'


def open_card(key, inner_html, label, pid):
    """카드 전체를 누르면 식당 상세로 (투명 버튼을 카드 위에 덮는다)"""
    with st.container(key=f"card-{key}"):
        md(inner_html)
        st.button(label, key=f"cardbtn-{key}", on_click=go, args=("place", pid))


def card_data(p, rbp, n):
    return {"p": p, "meta": L.meta_line(p, rbp.get(p["id"], []), n)}


def store_summary(c, key):
    p = c["p"]
    open_card(key, f'<div class="card sum"><span class="nm">{esc(p["name"])}</span><span class="menu">{esc(p["menu"])}</span>'
                   f'<span class="meta">{esc(c["meta"])}</span></div>', f'{p["name"]} 상세 보기', p["id"])


def review_item(r, with_place=False):
    place = f'<span class="pl">{esc(r["place"]["name"])}</span>' if with_place else ""
    tags = f'<p class="tg">{esc(" · ".join(r["tags"]))}</p>' if r.get("tags") else ""
    return (f'<div class="rv"><div class="top">{place}<span class="gr">{esc(r["grade"])}</span>'
            f'<span class="dt">{esc(short_date(r["date"]))}</span></div><p class="bd">{esc(r["text"])}</p>{tags}</div>')


def reward_card(points, msg):
    filled = min(points, L.COUPON_COST)
    stamps = "".join(f'<span class="stamp{" on" if i < filled else ""}">{"✓" if i < filled else i + 1}</span>'
                     for i in range(L.COUPON_COST))
    return (f'<div class="card reward"><div class="row"><div class="pt"><span class="l">현재 리워드</span>'
            f'<span class="v">{points}점</span></div><img src="{img_src("bokdani.png")}" width="96" height="91" alt=""></div>'
            f'<div class="stamps">{stamps}</div><p class="msg">{esc(msg)}</p></div>')


def coupon_card(c):
    return (f'<div class="card coupon"><p class="t">학교 카페 쿠폰</p><p class="i">아메리카노 1잔</p>'
            f'<div class="divider"></div><p class="code">{esc(c["code"])}</p>'
            f'<p class="f">{esc(short_date(c["issued"]))} 발급 · 시연용 쿠폰 · 사용 정책 추후 확정</p></div>')


def all_reviews():
    out = []
    for pid, lst in storage.reviews_by_place().items():
        out += [{**r, "place": L.get_place(pid)} for r in lst if L.get_place(pid)]
    return sorted(out, key=lambda r: r["ts"], reverse=True)


def h1(t):
    md(f'<div class="h1">{esc(t)}</div>')


def lead(t):
    md(f'<div class="lead">{esc(t)}</div>')


# ============================================================ 01 스플래시 · 02 홈
def page_splash():
    with st.container(key="splash"):
        md(f'<div class="splash"><img src="{img_src("duo.png")}" width="230" height="162" alt="덕밥 캐릭터 덕새와 복단이">'
           f'<p class="logo">덕밥</p><p class="tag">오늘 뭐 먹지? 덕밥이 골라줄게요</p><div style="height:32px"></div></div>')
        st.button("덕밥 시작하기", key="start", type="primary", on_click=goto_root, args=("home",))


def pick_random(exclude=None):
    p = L.random_pick(now(), exclude)
    S.rand_id = p["id"] if p else None
    go("random")


def page_home():
    header("덕밥")
    h1("오늘 뭐 먹지?")
    lead("덕우의 오늘에 딱 맞는 한 끼를 찾아요.")
    with st.container(key="homecard-1"):
        md(f'<div class="home-card"><div class="row"><div class="txt"><div class="t1">덕새의 맞춤 추천</div>'
           f'<div class="d">날씨와 기분에 맞춰 최대 2곳 추천해요.</div></div>'
           f'<img src="{img_src("deoksae.png")}" width="115" height="119" alt=""></div></div>')
        st.button("내 조건으로 추천받기", key="to_select", type="primary", on_click=go, args=("select",))
    with st.container(key="homecard-2"):
        md(f'<div class="home-card" style="gap:10px"><div class="row" style="gap:10px"><div class="txt"><div class="t2">복단이의 랜덤 추천</div>'
           f'<div class="d13">결정하기 어렵다면 한 번에!</div></div>'
           f'<img src="{img_src("bokdani.png")}" width="96" height="91" alt=""></div></div>')
        st.button("랜덤으로 골라줘", key="to_random", on_click=pick_random)
    st.button("학교 주변 식당 둘러보기", key="to_explore", on_click=go, args=("explore",))


# ============================================================ 03 조건 선택 · 04 추천 결과
def set_sel(key, val):
    S.sel = {**S.sel, key: val}


def page_select():
    header("맞춤 추천", ("home", None))
    h1("지금 어떤 한 끼가 필요해요?")
    lead("오늘의 조건을 선택해 주세요.")
    for c in L.CONDS:
        md(f'<div class="label" style="margin-bottom:-6px">{esc(c["label"])}</div>')
        chip_row(f'sel-{c["key"]}', c["opts"], lambda v, k=c["key"]: S.sel.get(k) == v,
                 lambda v, k=c["key"]: set_sel(k, v))
    st.button("추천받기", key="do_recommend", type="primary", disabled=not L.valid_selection(S.sel),
              on_click=go, args=("results",))


def page_results():
    if not L.valid_selection(S.sel):
        go("select", push=False)
        st.rerun()
    header("추천 결과", ("select", None))
    n, rbp = now(), storage.reviews_by_place()
    recs = L.recommend(S.sel, n, rbp)
    h1(f"지금 가기 좋은 {len(recs)}곳" if recs else "지금 영업 중인 곳이 없어요")
    lead(" · ".join(L.selection_labels(S.sel)))
    for r in recs:
        p = r["p"]
        why = " · ".join(r["why"]) or "지금 바로 갈 수 있어요"
        badge = '<span class="badge">학식</span>' if p["school"] else ""
        open_card(f'r{p["id"]}',
                  f'<div class="store"><span class="photo">가게 사진</span><span class="name-row"><span class="nm">{esc(p["name"])}</span>{badge}</span>'
                  f'<span class="menu">{esc(p["menu"])}</span><span class="meta">{esc(L.meta_line(p, rbp.get(p["id"], []), n))}</span>'
                  f'<span class="reason">{esc(why)}</span></div>', f'{p["name"]} 상세 보기', p["id"])
    if not recs:
        md('<p class="empty">다른 조건을 고르거나 잠시 후 다시 찾아보세요.</p>')
    st.button("조건 다시 선택하기", key="again", on_click=go_back, args=("select",))


def page_random():
    header("추천 결과", ("home", None))
    n, rbp = now(), storage.reviews_by_place()
    p = L.get_place(S.rand_id) if S.rand_id else None
    h1("복단이의 랜덤 추천" if p else "지금 영업 중인 곳이 없어요")
    lead("복단이가 지금 영업 중인 곳 중에서 골랐어요.")
    if p:
        badge = '<span class="badge">학식</span>' if p["school"] else ""
        open_card(f'r{p["id"]}',
                  f'<div class="store"><span class="photo">가게 사진</span><span class="name-row"><span class="nm">{esc(p["name"])}</span>{badge}</span>'
                  f'<span class="menu">{esc(p["menu"])}</span><span class="meta">{esc(L.meta_line(p, rbp.get(p["id"], []), n))}</span>'
                  f'<span class="reason">복단이가 골랐어요 · 지금 영업 중</span></div>', f'{p["name"]} 상세 보기', p["id"])
    else:
        md('<p class="empty">다른 조건을 고르거나 잠시 후 다시 찾아보세요.</p>')
    st.button("랜덤으로 다시 골라줘", key="re_random", on_click=pick_random, args=(S.rand_id,))


# ============================================================ 05 식당 탐색
def set_ex(**kw):
    S.ex = {**S.ex, **kw}


def page_explore():
    header("식당 탐색")
    h1("덕성 주변 맛집")
    lead("먹고 싶은 메뉴나 식당을 찾아보세요.")
    md('<div class="label" style="font-size:15px;margin-bottom:-8px">검색</div>')
    q = st.text_input("검색", value=S.ex["q"], key="q_input", max_chars=40, placeholder="식당명 또는 메뉴 검색",
                      label_visibility="collapsed")
    S.ex = {**S.ex, "q": q}
    chip_row("kind", [(k, k) for k in EXPLORE_KINDS], lambda v: S.ex["kind"] == v, lambda v: set_ex(kind=v))
    with st.container(key="chips-flags", horizontal=True):
        for key, label in (("open", "영업 중"), ("budget", "1만원 이하"), ("solo", "혼밥")):
            st.button(label, key=f"flag__{key}", type="primary" if S.ex[key] else "secondary",
                      on_click=lambda k=key: set_ex(**{k: not S.ex[k]}))
    with st.container(key="sortbtn"):
        st.button(("가까운 순" if S.ex["sort"] == "walk" else "학점 높은 순") + " ▾", key="sort_toggle",
                  on_click=lambda: set_ex(sort="grade" if S.ex["sort"] == "walk" else "walk"))
    n, rbp = now(), storage.reviews_by_place()
    items = [card_data(p, rbp, n) for p in L.explore(S.ex, n, rbp)]
    for c in items:
        store_summary(c, f'e{c["p"]["id"]}')
    if not items:
        md('<p class="empty">조건에 맞는 식당이 없어요.</p>')


# ============================================================ 06 식당 상세
def toggle_fav(pid):
    if storage.toggle_fav(S.uid, pid):
        goto_root("favorites")


def page_place():
    pid = place_id()
    if pid is None:
        goto_root("explore")
        st.rerun()
    p = L.get_place(pid)
    header("식당 상세", ("explore", None))
    n = now()
    rv = storage.reviews_by_place().get(pid, [])
    grade = L.grade_of(rv)
    st_open = L.open_state(p, n)["open"]
    main_hours, *rest = p["hours_text"].split(", ")
    sub_hours = " · ".join(rest)
    md('<div class="photo-lg">가게 사진</div>')
    h1(p["name"])
    lead(f'{p["cat"]} · {p["menu"]}')
    md('<div class="chips">' + static_chip(L.status_text(p, n), st_open) + static_chip(L.walk_text(p))
       + static_chip(grade or "학점 없음", bool(grade)) + "</div>")
    loc = "교내" if p["walk"] == 0 else f'정문에서 도보 {p["walk"]}분'
    info = (f'<div class="card info"><p class="m">영업시간  {esc(main_hours)}</p>'
            + (f'<p class="s">{esc(sub_hours)}</p>' if sub_hours else "")
            + f'<p class="m">위치  {esc(loc)}</p><p class="m">대표 메뉴  {esc(p["menu"])}</p>'
            + ('<p class="s">학식 메뉴는 매일 바뀌어요. 학교 식단표를 확인해 주세요.</p>' if p.get("daily_menu") else "") + "</div>")
    md(info)
    with st.container(key="graderow", horizontal=True):
        md(f'<div class="grade-row"><span class="g">덕우 학점  {esc(grade or "–")}</span></div>')
        with st.container(key="morebtn"):
            st.button(f"리뷰 {len(rv)}개 보기 ›" if rv else "아직 리뷰가 없어요 ›", key="more_reviews",
                      on_click=go, args=("reviews", pid))
    if rv:
        r = rv[-1]
        md(review_item(r))
    st.button("학점 리뷰 남기기", key="to_write", type="primary", on_click=go, args=("write", pid))
    is_fav = pid in storage.user(S.uid)["favs"]
    st.button("찜한 식당에서 빼기" if is_fav else "찜한 식당에 추가하기", key="fav_btn", on_click=toggle_fav, args=(pid,))


# ============================================================ 07 리뷰 목록
def set_rv_filter(g):
    S.rv_filter = g


def review_list(rv, title, sub, total_label, mine, back_default, back_pid, write_pid):
    header("내 리뷰" if mine else "덕우 리뷰", (back_default, back_pid))
    h1(title)
    lead(sub)
    if rv:
        counts = [(g, sum(1 for r in rv if r["grade"] == g)) for g in L.GRADES]
        counts = [(g, c) for g, c in counts if c]
        mx = max(c for _, c in counts)
        bars = "".join(f'<div class="r"><span class="k">{esc(g)}</span><span class="bar" style="width:{round(c / mx * 65)}%"></span>'
                       f'<span class="c">{c}개</span></div>' for g, c in counts)
        md(f'<div class="card dist"><p class="total">{esc(total_label)}  {esc(L.to_grade(L.avg_of(rv)))}</p>{bars}</div>')
        f = S.rv_filter if S.rv_filter in dict(counts) else "전체"
        chip_row("rvf", [("전체", "전체")] + [(g, g) for g, _ in counts], lambda v: f == v, set_rv_filter)
        shown = [r for r in rv if f == "전체" or r["grade"] == f]
        md("".join((("" if i == 0 else '<div class="divider"></div>') + review_item(r, mine)) for i, r in enumerate(shown)))
    else:
        md(f'<p class="empty">{"아직 남긴 리뷰가 없어요." if mine else "아직 리뷰가 없어요. 첫 학점을 남겨주세요!"}</p>')
    if mine:
        st.button("식당 탐색하기", key="rv_explore", on_click=goto_root, args=("explore",))
    else:
        st.button("나도 학점 리뷰 남기기", key="rv_write", type="primary", on_click=go, args=("write", write_pid))


def page_reviews():
    pid = place_id()
    if pid is None:
        goto_root("explore")
        st.rerun()
    p = L.get_place(pid)
    rv = list(reversed(storage.reviews_by_place().get(pid, [])))
    review_list(rv, p["name"], f"덕우 리뷰 {len(rv)}개", "종합 학점", False, "place", pid, pid)


def page_myreviews():
    rv = [r for r in all_reviews() if r["user"] == S.uid]
    review_list(rv, "내가 남긴 리뷰", f"내 리뷰 {len(rv)}개", "평균 학점", True, "my", None, None)


# ============================================================ 08 리뷰 작성 · 09 완료
def set_grade(g):
    S.rv_grade = g


def toggle_tag(t):
    S.rv_tags = [x for x in S.rv_tags if x != t] if t in S.rv_tags else S.rv_tags + [t]


def wrote_today(pid):
    return any(r["user"] == S.uid and r["date"] == today_key() for r in storage.reviews_by_place().get(pid, []))


def submit_review(pid):
    text = (S.get("rv_text") or "").strip()[:100]
    if S.rv_grade not in L.GRADES:                                  # 예외: 학점 없음
        S.rv_error = "학점을 골라주세요."
    elif len(text) < L.MIN_REVIEW_LEN:                              # 예외: 10자 미만
        S.rv_error = f"한 줄 리뷰를 {L.MIN_REVIEW_LEN}자 이상 써주세요."
    else:
        review = {"grade": S.rv_grade, "tags": [t for t in S.rv_tags if t in REVIEW_TAGS], "text": text,
                  "date": today_key(), "ts": datetime.now().timestamp()}
        if storage.add_review(S.uid, pid, review, L.POINTS_PER_REVIEW):
            S.stack = []                                              # 완료 화면의 뒤로가기는 식당 상세로 고정
            go("done", pid, push=False)
        else:                                                         # 예외: 같은 식당 하루 한 번
            S.rv_error = "오늘은 이미 이 식당에 리뷰를 남겼어요."


def page_write():
    pid = place_id()
    if pid is None:
        goto_root("explore")
        st.rerun()
    p = L.get_place(pid)
    header("리뷰 작성", ("place", pid))
    h1("이 식당에 학점을 준다면?")
    lead(p["name"])
    wrote = wrote_today(pid)
    if wrote:
        md('<div class="notice">오늘은 이미 이 식당에 리뷰를 남겼어요. 같은 식당에는 하루에 한 번만 쓸 수 있어요.</div>')
    if S.rv_error:
        md(f'<div class="error" role="alert">{esc(S.rv_error)}</div>')
    md('<div class="label16" style="margin-bottom:-2px">학점 선택</div>')
    chip_row("grade-a", [(g, g) for g in L.GRADES[:4]], lambda v: S.rv_grade == v, set_grade)
    chip_row("grade-b", [(g, g) for g in L.GRADES[4:]], lambda v: S.rv_grade == v, set_grade)
    md('<div class="label16" style="margin-bottom:-2px">어떤 점이 좋았나요? (선택)</div>')
    chip_row("tag-a", [(t, t) for t in REVIEW_TAGS[:3]], lambda v: v in S.rv_tags, toggle_tag)
    chip_row("tag-b", [(t, t) for t in REVIEW_TAGS[3:]], lambda v: v in S.rv_tags, toggle_tag)
    md(f'<div class="label16" style="margin-bottom:-6px">한 줄 리뷰 ({L.MIN_REVIEW_LEN}자 이상)</div>')
    st.text_area("한 줄 리뷰", key="rv_text", max_chars=100, height=100, label_visibility="collapsed",
                 placeholder="예) 시험 전에 빨리 먹기 좋아요. 국물도 따뜻해서 만족했어요.")
    md(f'<div class="hint">리뷰 등록하면 리워드 +{L.POINTS_PER_REVIEW}점</div>')
    st.button("리뷰 등록하기", key="submit_review", type="primary", disabled=wrote, on_click=submit_review, args=(pid,))


def page_done():
    pid = place_id()
    if pid is None:
        goto_root("explore")
        st.rerun()
    header("리뷰 등록 완료", ("place", pid))
    points = storage.user(S.uid)["points"]
    left = "카페 쿠폰을 받을 수 있어요." if points >= L.COUPON_COST else f"쿠폰까지 {L.COUPON_COST - points}점 남았어요."
    md(f'<div style="height:36px"></div><div style="display:flex;flex-direction:column;align-items:center;gap:14px">'
       f'<img src="{img_src("duo.png")}" width="218" height="154" alt="덕새와 복단이"><p class="done-title">리뷰 등록 완료!</p>'
       f'<p class="lead" style="width:auto">덕우의 한 끼에 도움을 줬어요.</p></div>')
    md(f'<div class="card" style="display:flex;flex-direction:column;gap:8px"><p class="big-pt">리워드 +{L.POINTS_PER_REVIEW}점</p>'
       f'<p class="body14">현재 {points}점 · {esc(left)}</p></div>')
    st.button("내 리워드 확인하기", key="done_rewards", type="primary", on_click=goto_root, args=("rewards",))
    st.button("식당 상세로 돌아가기", key="done_place", on_click=go, args=("place", pid, False))


# ============================================================ 10 찜 · 11 리워드 · 12 쿠폰
def page_favorites():
    header("찜한 식당")
    n, rbp = now(), storage.reviews_by_place()
    favs = [card_data(L.get_place(i), rbp, n) for i in storage.user(S.uid)["favs"] if L.get_place(i)]
    h1("다시 가고 싶은 식당")
    lead(f"저장한 식당 {len(favs)}곳")
    for c in favs:
        store_summary(c, f'f{c["p"]["id"]}')
    if not favs:
        md('<p class="empty">아직 찜한 식당이 없어요. 식당 상세에서 찜해 보세요.</p>')
    st.button("식당 더 둘러보기", key="fav_explore", on_click=goto_root, args=("explore",))


def take_coupon():
    code = f"DB-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    if storage.issue_coupon(S.uid, L.COUPON_COST, {"code": code, "issued": today_key()}) is not None:   # 예외: 5점 미만
        go("coupon", code)


def page_rewards():
    header("내 리워드")
    u = storage.user(S.uid)
    hist = [r for r in all_reviews() if r["user"] == S.uid][:3]
    h1("리뷰가 쌓이면 행운도 쌓여요")
    lead("리뷰 1개 = 1점 · 5점 = 학교 카페 쿠폰 1장")
    md(reward_card(u["points"], "5점 달성! 쿠폰을 받을 수 있어요." if u["points"] >= L.COUPON_COST
                   else f"쿠폰까지 {L.COUPON_COST - u['points']}점 남았어요."))
    st.button("5점으로 쿠폰 받기", key="take_coupon", type="primary", disabled=u["points"] < L.COUPON_COST,
              on_click=take_coupon)
    md('<div class="section-title">최근 적립 내역</div>')
    if hist:
        for r in hist:
            md(f'<div class="card hist"><p class="n">{esc(r["place"]["name"])}</p>'
               f'<p class="p">리뷰 작성  +{L.POINTS_PER_REVIEW}점 · {esc(short_date(r["date"]))}</p></div>')
    else:
        md('<p class="empty">아직 적립 내역이 없어요. 리뷰를 남기면 1점씩 쌓여요.</p>')
    if u["coupons"]:
        md(f'<div class="section-title">받은 쿠폰 {len(u["coupons"])}장</div>')
        for c in reversed(u["coupons"]):
            md(coupon_card(c))
    st.button("식당 탐색하기", key="rw_explore", on_click=goto_root, args=("explore",))


def page_coupon():
    u = storage.user(S.uid)
    c = next((c for c in u["coupons"] if c["code"] == S.pid), None)
    if not c:
        goto_root("rewards")
        st.rerun()
    header("쿠폰 발급", ("rewards", None))
    h1("쿠폰 1장이 발급됐어요!")
    lead(f"리워드 {L.COUPON_COST}점이 차감됐어요.")
    md(reward_card(u["points"], "쿠폰을 한 장 더 받을 수 있어요." if u["points"] >= L.COUPON_COST
                   else f"다음 쿠폰까지 {L.COUPON_COST - u['points']}점 남았어요."))
    md(coupon_card(c))
    st.button("홈으로 돌아가기", key="cp_home", type="primary", on_click=goto_root, args=("home",))
    st.button("마이페이지", key="cp_my", on_click=goto_root, args=("my",))


# ============================================================ 13 마이페이지 · 시연 도구
def demo_set_time(day, t):
    S.time_override = {"day": day, "time": t.strftime("%H:%M")}


def demo_real():
    S.pop("time_override", None)


def demo_points():
    storage.add_points(S.uid, 5)


def demo_reset():
    if S.confirm_reset:
        storage.reset_user(S.uid)
        S.confirm_reset = False
    else:
        S.confirm_reset = True


def page_my():
    header("마이페이지")
    u = storage.user(S.uid)
    mine = [r for r in all_reviews() if r["user"] == S.uid]
    recent = mine[0] if mine else None
    h1("안녕하세요, 덕우님!")
    lead("나의 덕밥 활동을 확인해요.")
    with st.container(key="homecard-act"):
        md('<div class="section-title">내 활동</div>')
        st.button(f"찜한 식당  {len(u['favs'])}곳", key="my_fav", on_click=go, args=("favorites",))
        st.button(f"내 리뷰  {len(mine)}개", key="my_rv", on_click=go, args=("myreviews",))
        st.button("리워드 및 쿠폰", key="my_rw", on_click=go, args=("rewards",))
    if recent:
        body = (f'<p class="p">{esc(recent["place"]["name"])} · {esc(recent["grade"])}</p><p class="b">{esc(recent["text"])}</p>')
    else:
        body = '<p class="b">아직 남긴 리뷰가 없어요.</p>'
    md(f'<div class="card recent"><div class="t">최근 남긴 학점 리뷰</div>{body}</div>')
    st.button("홈으로 돌아가기", key="my_home", type="primary", on_click=goto_root, args=("home",))

    with st.expander("시연 도구"):
        o = S.get("time_override")
        md(f'<div class="demo-note">{"시연 시각: %s요일 %s" % (L.DAY_NAMES[o["day"]], o["time"]) if o else "실제 시각 사용 중"}</div>')
        n = now()
        day = st.selectbox("요일", range(7), index=L.js_day(n), format_func=lambda d: f"{L.DAY_NAMES[d]}요일", key="demo_day")
        t = st.time_input("시각", value=n.time().replace(second=0, microsecond=0), key="demo_time")
        st.button("이 시각으로 보기", key="demo_apply", on_click=demo_set_time, args=(day, t))
        st.button("실제 시각으로", key="demo_realbtn", on_click=demo_real)
        st.button("리워드 +5점", key="demo_pts", on_click=demo_points)
        st.button("정말 지울까요? 한 번 더 누르세요" if S.confirm_reset else "내 기록 지우기", key="demo_reset", on_click=demo_reset)


# ============================================================ 실행
if not S.get("inited"):
    init_state()

st.html(f"<style>{css_text()}</style>")

ROUTES = {
    "splash": (page_splash, None), "home": (page_home, "home"), "select": (page_select, "home"),
    "results": (page_results, "home"), "random": (page_random, "home"), "explore": (page_explore, "explore"),
    "place": (page_place, "explore"), "reviews": (page_reviews, "explore"), "myreviews": (page_myreviews, "my"),
    "write": (page_write, "explore"), "done": (page_done, "explore"), "favorites": (page_favorites, "favorites"),
    "rewards": (page_rewards, "rewards"), "coupon": (page_coupon, "rewards"), "my": (page_my, "my"),
}
fn, tab = ROUTES[S.page]
fn()
if tab:
    nav(tab)
sync_url()

# 화면이 바뀌면 맨 위로 (이동 직후 한 번만)
if S.pop("scroll_top", False):
    import streamlit.components.v1 as components
    components.html('<script>const m=window.parent.document.querySelector("[data-testid=stMain]");if(m)m.scrollTo(0,0);</script>', height=0)
