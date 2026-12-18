# 덕밥 (Streamlit 버전)

덕성여대 주변 식당·학식 추천 서비스 MVP. 화면은 Figma "덕밥 wireframe 수정" 13개, 추천 규칙은 기획안 5장.

## 내 컴퓨터에서 실행
```
pip install -r requirements.txt
streamlit run streamlit_app.py
```
브라우저에서 http://localhost:8501 이 열린다. (`python`이 안 되는 윈도우는 `py -m streamlit run streamlit_app.py`)

## 링크로 공유하기 (Streamlit Community Cloud, 무료)
1. GitHub에 새 저장소를 만들고 이 폴더의 파일을 **폴더째가 아니라 안의 파일들**(streamlit_app.py가 맨 위에 오도록) 올린다.
2. https://share.streamlit.io 에 GitHub 계정으로 로그인 → **Create app**
3. 저장소 / 브랜치(main) / Main file path(`streamlit_app.py`) 선택 → **Deploy**
4. 몇 분 뒤 `https://○○○.streamlit.app` 주소가 생긴다. 이 주소를 공유하면 된다.

## 파일 구성
| 파일 | 역할 |
|---|---|
| `streamlit_app.py` | 화면 13개와 화면 이동 |
| `logic.py` | 추천 규칙, 영업 상태, 학점 계산 (Flask 버전과 같은 파일) |
| `places.py` | 식당 23곳 데이터 |
| `storage.py` | 리뷰·점수·찜·쿠폰 저장 (`data.json`) |
| `style.css` | Figma 디자인 토큰 기반 스타일 |
| `assets/` | 캐릭터 이미지 |

## 알아둘 점
- 영업 여부는 서버가 해외에 있어도 **한국 시각(KST)** 기준으로 계산한다.
- 사용자 구분은 주소의 `u=` 값이다. 이 값이 있는 주소를 남에게 보내면 내 점수·찜을 같이 쓰게 되니, 공유할 때는 `○○.streamlit.app` 앞부분만 보낸다.
- 리뷰는 모든 사용자가 같이 보고, 점수·찜·쿠폰은 사용자마다 따로다.
- Streamlit Cloud는 앱이 재시작되면 `data.json`이 비워진다. 발표용 데모에는 충분하지만, 오래 보관하려면 DB(Supabase, Google Sheets 등)가 필요하다.
- 한 줄 리뷰는 입력창 밖을 누르거나 Ctrl+Enter를 눌러야 글자 수가 반영된다. 10자 미만이면 등록할 때 안내 문구가 나온다.
