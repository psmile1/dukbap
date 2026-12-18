"""덕밥 핵심 로직: 영업 상태, 학점, 추천 규칙 (기획안 5장)."""
import random

from places import PLACES, PLACE_BY_ID

# ---------- 설정 ----------
POINTS_PER_REVIEW = 1
COUPON_COST = 5
MIN_REVIEW_LEN = 10
MAX_RESULTS = 2
BUDGET_LIMIT = 10_000
# 영업시간 "확인 필요"(12 미아리우동집, 17 이디야)를 추천에 넣을지. 규칙 1에 따라 기본은 제외.
INCLUDE_UNKNOWN_HOURS = False

DAY_NAMES = ["일", "월", "화", "수", "목", "금", "토"]

# ---------- 학점 ----------
GRADES = ["A+", "A0", "B+", "B0", "C+", "C0", "D", "F"]
GRADE_PT = {"A+": 4.5, "A0": 4.0, "B+": 3.5, "B0": 3.0, "C+": 2.5, "C0": 2.0, "D": 1.0, "F": 0.0}


def to_grade(avg):
    """평균 점수를 가장 가까운 학점으로"""
    return min(GRADES, key=lambda g: abs(GRADE_PT[g] - avg))


# ---------- 추천 조건 (Figma 03 화면) ----------
CONDS = [
    {"key": "type", "label": "종류", "opts": [("meal", "식사"), ("cafe", "카페·디저트")]},
    {"key": "weather", "label": "날씨", "opts": [("맑음", "맑음"), ("비", "비"), ("눈", "눈"), ("흐림", "흐림")]},
    {"key": "mood", "label": "기분", "opts": [("좋음", "좋음"), ("보통", "보통"), ("지침", "지침"), ("우울", "우울")]},
    {"key": "exam", "label": "시험기간", "opts": [("yes", "시험기간"), ("no", "평소")]},
    {"key": "budget", "label": "예산", "opts": [("any", "상관없음"), ("low", "1만원 이하")]},
    {"key": "people", "label": "인원", "opts": [("solo", "혼밥"), ("group", "같이 먹기")]},
]
COND_KEYS = [c["key"] for c in CONDS]

# 화면의 선택지 -> 식당 태그(기획안 표)로 연결
WEATHER_TAG = {"맑음": "맑음", "비": "비", "눈": "추움", "흐림": "비"}
MOOD_TAG = {"좋음": "신남", "보통": "평온", "지침": "지침", "우울": "우울"}
WEATHER_REASON = {"맑음": "맑은 날 추천", "비": "따뜻한 국물", "눈": "눈 오는 날 따뜻하게", "흐림": "흐린 날 추천"}
MOOD_REASON = {"좋음": "기분 좋은 날", "보통": "편하게 한 끼", "지침": "지친 날 든든하게", "우울": "기분 전환"}


def valid_selection(sel):
    """여섯 항목을 모두, 정해진 값으로 골랐는지"""
    return all(sel.get(c["key"]) in dict(c["opts"]) for c in CONDS)


def selection_labels(sel):
    return [dict(c["opts"])[sel[c["key"]]] for c in CONDS]


# ---------- 영업 상태 ----------
def js_day(d):
    """파이썬 weekday(월=0)를 데이터의 요일 번호(일=0)로"""
    return (d.weekday() + 1) % 7


def hm(mins):
    return f"{mins // 60:02d}:{mins % 60:02d}"


def open_state(p, now):
    if p["hours"] is None:
        return {"known": False, "open": False}
    if p["closed_on"] and p["closed_on"](now):
        return {"known": True, "open": False, "off": True}
    m = now.hour * 60 + now.minute
    slots = p["hours"][js_day(now)]
    if not slots:
        return {"known": True, "open": False, "off": True}
    for a, b in slots:
        if a <= m < b:
            return {"known": True, "open": True, "until": b}
    nxt = next((a for a, _ in slots if a > m), None)
    return {"known": True, "open": False, "next": nxt}


def is_open_for_recommend(p, now):
    s = open_state(p, now)
    return s["open"] or (not s["known"] and INCLUDE_UNKNOWN_HOURS)


def status_text(p, now):
    s = open_state(p, now)
    if not s["known"]:
        return "영업시간 확인 필요"
    if s["open"]:
        return "영업 중"
    if s.get("off"):
        return "오늘 휴무"
    return f"{hm(s['next'])} 오픈" if s.get("next") is not None else "영업 종료"


def walk_text(p):
    return "교내" if p["walk"] == 0 else f"도보 {p['walk']}분"


# ---------- 학점 집계 ----------
def avg_of(reviews):
    return sum(GRADE_PT[r["grade"]] for r in reviews) / len(reviews) if reviews else -1


def grade_of(reviews):
    return to_grade(avg_of(reviews)) if reviews else None


def meta_line(p, reviews, now):
    parts = [grade_of(reviews) or "학점 없음"]
    if open_state(p, now)["open"]:
        parts.append("영업 중")
    parts.append(walk_text(p))
    return " · ".join(parts)


# ---------- 추천 규칙 ----------
def recommend(sel, now, reviews_by_place):
    """기획안 5장 추천 규칙 + Figma 화면의 예산·인원 조건"""
    results = []
    for p in PLACES:
        if p["type"] != sel["type"]:                       # 규칙 1: 고른 종류만
            continue
        if not is_open_for_recommend(p, now):              # 규칙 1: 영업 중인 곳만
            continue
        if sel["budget"] == "low" and p["price"] is not None and p["price"] > BUDGET_LIMIT:
            continue                                       # 예산: 1만원 넘는 곳 제외
        score, why = 0, []
        if WEATHER_TAG[sel["weather"]] in p["weather"]:    # 규칙 2: 날씨 +2
            score += 2
            why.append(WEATHER_REASON[sel["weather"]])
        if MOOD_TAG[sel["mood"]] in p["mood"]:             # 규칙 3: 기분 +2
            score += 2
            why.append(MOOD_REASON[sel["mood"]])
        if sel["exam"] == "yes" and p["fast"]:             # 규칙 4: 시험기간 + 10분 안에 나옴 +3
            score += 3
            why.append("빠른 식사")
        if sel["people"] == "solo" and p["solo"]:          # 인원: 혼밥 +1 (팀 확인 필요)
            score += 1
            why.append("혼밥 추천")
        if sel["budget"] == "low" and p["price"] is not None:
            why.append("부담 없는 가격")
        rv = reviews_by_place.get(p["id"], [])
        results.append({"p": p, "score": score, "why": why, "avg": avg_of(rv)})
    # 규칙 5: 점수 높은 순, 같으면 평균 학점 높은 순
    results.sort(key=lambda r: (-r["score"], -r["avg"], r["p"]["id"]))
    return results[:MAX_RESULTS]


def random_pick(now, exclude_id=None):
    pool = [p for p in PLACES if is_open_for_recommend(p, now)]
    if len(pool) > 1 and exclude_id is not None:
        pool = [p for p in pool if p["id"] != exclude_id]
    return random.choice(pool) if pool else None


def explore(params, now, reviews_by_place):
    q = "".join(params["q"].lower().split())
    out = []
    for p in PLACES:
        if params["kind"] != "전체" and p["kind"] != params["kind"]:
            continue
        if q and q not in "".join((p["name"] + p["menu"] + p["cat"]).lower().split()):
            continue
        if params["open"] and not open_state(p, now)["open"]:
            continue
        if params["budget"] and not (p["price"] is not None and p["price"] <= BUDGET_LIMIT):
            continue
        if params["solo"] and not p["solo"]:
            continue
        out.append(p)
    avg = lambda p: avg_of(reviews_by_place.get(p["id"], []))
    if params["sort"] == "walk":
        out.sort(key=lambda p: (p["walk"], -avg(p)))
    else:
        out.sort(key=lambda p: (-avg(p), p["walk"]))
    return out


def get_place(pid):
    return PLACE_BY_ID.get(pid)
