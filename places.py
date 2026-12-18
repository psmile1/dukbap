"""덕밥 식당·학식 데이터 23곳 (기획안 5장, 2026년 12월 17일 온라인 조사 기준).

- hours: 요일별 영업 구간. 요일 번호는 0=일, 1=월, ... 6=토
- hours가 None이면 "영업시간 확인 필요"
- weather / mood / fast: 추천용 태그 (기획안 표, 팀이 먹어보고 고치는 초안)
- kind: 식당 탐색 화면의 분류 칩(한식/일식/카페)에 쓰는 값
- price: 대표 메뉴 가격(원). 모르면 None
- solo: 혼밥하기 좋은지. 기획안에 없어서 넣은 초안이니 팀이 확인해서 고칠 것
- walk: 정문에서 도보 분. 0이면 교내
"""

ALL = [0, 1, 2, 3, 4, 5, 6]
WEEKDAY = [1, 2, 3, 4, 5]
WEEKEND = [0, 6]


def _t(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def week(*specs):
    """week(([요일들], "11:00", "20:00"), ...) -> {요일: [(시작분, 끝분), ...]}"""
    hours = {d: [] for d in ALL}
    for days, open_, close in specs:
        for d in days:
            hours[d].append((_t(open_), _t(close)))
    return hours


def daily(open_, close):
    return week((ALL, open_, close))


def except_days(*off):
    return [d for d in ALL if d not in off]


def first_third_friday(d):
    """맛자랑 소머리국밥: 첫째·셋째 금요일 휴무"""
    return d.weekday() == 4 and (d.day - 1) // 7 + 1 in (1, 3)


PLACES = [
    dict(id=1, name="산책", type="meal", kind="한식", cat="알밥, 우동", menu="치즈알밥 8,500원", price=8500, walk=1,
         hours_text="매일 10:00~21:00", hours=daily("10:00", "21:00"),
         weather=["맑음", "추움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=2, name="도레미분식", type="meal", kind="한식", cat="분식", menu="즉석떡볶이", price=None, walk=1,
         hours_text="매일 10:00~21:00", hours=daily("10:00", "21:00"),
         weather=["비", "추움"], mood=["신남", "우울"], fast=False, solo=True),
    dict(id=3, name="미뇨리", type="meal", kind="일식", cat="돈까스", menu="매콤로제돈까스 9,900원", price=9900, walk=1,
         hours_text="11:00~21:00, 토요일 휴무", hours=week((except_days(6), "11:00", "21:00")),
         weather=["맑음"], mood=["신남", "우울"], fast=False, solo=True),
    dict(id=4, name="한솥도시락 덕성여대점", type="meal", kind="한식", cat="도시락", menu="치킨마요 5,100원", price=5100, walk=1,
         hours_text="평일 09:00~19:00, 주말 09:00~14:00",
         hours=week((WEEKDAY, "09:00", "19:00"), (WEEKEND, "09:00", "14:00")),
         weather=["맑음", "더움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=5, name="엘수애뇨부리또하우스", type="meal", kind="양식", cat="부리또", menu="치킨 부리또 7,000원", price=7000, walk=3,
         hours_text="월~목 10:30~20:00, 금 10:30~19:00, 주말 휴무",
         hours=week(([1, 2, 3, 4], "10:30", "20:00"), ([5], "10:30", "19:00")),
         weather=["맑음", "더움"], mood=["신남", "평온"], fast=True, solo=True),
    dict(id=6, name="포36거리 덕성여대점", type="meal", kind="아시안", cat="쌀국수", menu="소고기쌀국수 10,000원", price=10000, walk=3,
         hours_text="평일 11:00~20:30, 토 11:00~20:00, 일요일 휴무",
         hours=week((WEEKDAY, "11:00", "20:30"), ([6], "11:00", "20:00")),
         weather=["비", "추움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=7, name="쎄쎄", type="meal", kind="중식", cat="중식", menu="간짜장 9,000원", price=9000, walk=3,
         hours_text="11:00~21:00, 월요일 휴무(추정)", hours=week((except_days(1), "11:00", "21:00")),
         weather=["비"], mood=["신남", "우울"], fast=False, solo=False),
    dict(id=8, name="황금성", type="meal", kind="중식", cat="중식", menu="짜장면 9,000원", price=9000, walk=3,
         hours_text="매일 11:00~20:30", hours=daily("11:00", "20:30"),
         weather=["비", "추움"], mood=["신남", "지침"], fast=False, solo=False),
    dict(id=9, name="미태리 덕성여대점", type="meal", kind="양식", cat="파스타", menu="까르보나라", price=None, walk=4,
         hours_text="매일 10:00~21:00", hours=daily("10:00", "21:00"),
         weather=["맑음"], mood=["신남", "평온"], fast=True, solo=True),
    dict(id=10, name="춘천막국수", type="meal", kind="한식", cat="막국수", menu="물막국수 10,000원", price=10000, walk=4,
         hours_text="11:00~20:00, 브레이크타임 15:00~16:00, 월요일 휴무",
         hours=week((except_days(1), "11:00", "15:00"), (except_days(1), "16:00", "20:00")),
         weather=["맑음", "더움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=11, name="그고기집", type="meal", kind="한식", cat="한식", menu="김치찌개 8,000원", price=8000, walk=4,
         hours_text="11:00~22:00, 일요일 휴무", hours=week((except_days(0), "11:00", "22:00")),
         weather=["비", "추움"], mood=["지침", "우울"], fast=False, solo=False),
    dict(id=12, name="미아리우동집 덕성여대점", type="meal", kind="일식", cat="우동, 김밥", menu="우동 8,000원", price=8000, walk=3,
         hours_text="영업시간 확인 필요", hours=None,
         weather=["비", "추움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=13, name="맛자랑 소머리국밥", type="meal", kind="한식", cat="국밥", menu="소머리국밥 10,000원", price=10000, walk=10,
         hours_text="07:00~20:30, 첫째·셋째 금요일 휴무", hours=daily("07:00", "20:30"), closed_on=first_third_friday,
         weather=["비", "추움"], mood=["지침", "우울"], fast=True, solo=True),
    dict(id=14, name="콩블랑제리", type="cafe", kind="카페", cat="디저트", menu="마카롱 2,500원", price=2500, walk=1,
         hours_text="화~토 12:00~19:00, 일·월요일 휴무", hours=week(([2, 3, 4, 5, 6], "12:00", "19:00")),
         weather=["맑음"], mood=["신남", "우울"], fast=True, solo=True),
    dict(id=15, name="카페크레프리", type="cafe", kind="카페", cat="카페", menu="커피, 디저트", price=None, walk=1,
         hours_text="10:00~21:00, 토요일 휴무", hours=week((except_days(6), "10:00", "21:00")),
         weather=["비", "추움"], mood=["평온", "우울"], fast=True, solo=True),
    dict(id=16, name="커피배우다", type="cafe", kind="카페", cat="카페", menu="커피, 디저트", price=None, walk=3,
         hours_text="평일 10:00~23:00, 주말 11:00~23:00",
         hours=week((WEEKDAY, "10:00", "23:00"), (WEEKEND, "11:00", "23:00")),
         weather=["비", "추움"], mood=["평온", "우울"], fast=True, solo=True),
    dict(id=17, name="이디야커피 덕성여대점", type="cafe", kind="카페", cat="카페", menu="감귤레몬에이드 4,700원", price=4700, walk=3,
         hours_text="영업시간 확인 필요", hours=None,
         weather=["맑음", "더움"], mood=["신남", "지침"], fast=True, solo=True),
    dict(id=18, name="할리스 덕성여대점", type="cafe", kind="카페", cat="카페", menu="커피, 디저트", price=None, walk=4,
         hours_text="매일 08:00~23:00", hours=daily("08:00", "23:00"),
         weather=["더움", "추움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=19, name="숲오(Sup-O)", type="cafe", kind="카페", cat="카페", menu="커피, 디저트", price=None, walk=10,
         hours_text="평일 11:00~22:00, 주말 10:00~21:00",
         hours=week((WEEKDAY, "11:00", "22:00"), (WEEKEND, "10:00", "21:00")),
         weather=["맑음"], mood=["평온", "우울"], fast=True, solo=True),
    dict(id=20, name="학식 중국집", type="meal", kind="중식", school=True, cat="학식 · 중식", menu="마라탕, 마라샹궈", price=None, walk=0,
         hours_text="10:30~17:00", hours=daily("10:30", "17:00"),
         weather=["비", "추움"], mood=["신남", "지침"], fast=True, solo=True),
    dict(id=21, name="학식 오늘의 메뉴", type="meal", kind="한식", school=True, daily_menu=True, cat="학식", menu="메뉴는 매일 바뀌어요",
         price=None, walk=0, hours_text="10:30~17:00", hours=daily("10:30", "17:00"),
         weather=[], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=22, name="학식 베트남음식집", type="meal", kind="아시안", school=True, cat="학식 · 베트남 음식", menu="쌀국수", price=None, walk=0,
         hours_text="10:30~17:00", hours=daily("10:30", "17:00"),
         weather=["비", "추움"], mood=["평온", "지침"], fast=True, solo=True),
    dict(id=23, name="학식 일식집", type="meal", kind="일식", school=True, cat="학식 · 일식", menu="마제소바, 라멘", price=None, walk=0,
         hours_text="10:30~17:00", hours=daily("10:30", "17:00"),
         weather=["맑음", "추움"], mood=["평온", "우울"], fast=True, solo=True),
]

for _p in PLACES:
    _p.setdefault("school", False)
    _p.setdefault("daily_menu", False)
    _p.setdefault("closed_on", None)

PLACE_BY_ID = {p["id"]: p for p in PLACES}
