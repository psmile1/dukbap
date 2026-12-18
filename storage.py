"""리뷰·리워드·찜·쿠폰 저장소.

데이터베이스 대신 data.json 파일 하나에 저장한다 (MVP 범위).
- reviews: 모든 사용자가 함께 보는 리뷰 (식당 id별)
- users: 사용자(브라우저 세션)별 점수, 찜, 쿠폰
"""
import json
import os
import threading

DATA_FILE = os.environ.get("DUCKBAP_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"))
_lock = threading.Lock()


def _empty():
    return {"reviews": {}, "users": {}}


def _load():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("reviews", {})
        data.setdefault("users", {})
        return data
    except (FileNotFoundError, json.JSONDecodeError):
        return _empty()


def _save(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def _user(data, uid):
    return data["users"].setdefault(uid, {"points": 0, "favs": [], "coupons": []})


# ---------- 읽기 ----------
def reviews_by_place():
    """{식당 id(int): [리뷰, ...]} 오래된 순"""
    with _lock:
        data = _load()
    return {int(k): v for k, v in data["reviews"].items()}


def user(uid):
    with _lock:
        data = _load()
    u = data["users"].get(uid, {"points": 0, "favs": [], "coupons": []})
    return {"points": u["points"], "favs": list(u["favs"]), "coupons": list(u["coupons"])}


# ---------- 쓰기 ----------
def add_review(uid, pid, review, points):
    """같은 사용자가 같은 식당에 오늘 이미 썼으면 False"""
    with _lock:
        data = _load()
        lst = data["reviews"].setdefault(str(pid), [])
        if any(r["user"] == uid and r["date"] == review["date"] for r in lst):
            return False
        lst.append({**review, "user": uid})
        _user(data, uid)["points"] += points
        _save(data)
        return True


def toggle_fav(uid, pid):
    """찜 추가면 True, 빼기면 False"""
    with _lock:
        data = _load()
        favs = _user(data, uid)["favs"]
        if pid in favs:
            favs.remove(pid)
            added = False
        else:
            favs.append(pid)
            added = True
        _save(data)
        return added


def issue_coupon(uid, cost, coupon):
    """점수가 모자라면 None"""
    with _lock:
        data = _load()
        u = _user(data, uid)
        if u["points"] < cost:
            return None
        u["points"] -= cost
        u["coupons"].append(coupon)
        _save(data)
        return coupon


def add_points(uid, n):
    with _lock:
        data = _load()
        _user(data, uid)["points"] += n
        _save(data)


def reset_user(uid):
    """시연용: 이 사용자의 점수·찜·쿠폰과 이 사용자가 쓴 리뷰를 지운다"""
    with _lock:
        data = _load()
        data["users"].pop(uid, None)
        for k in list(data["reviews"]):
            data["reviews"][k] = [r for r in data["reviews"][k] if r["user"] != uid]
            if not data["reviews"][k]:
                del data["reviews"][k]
        _save(data)
