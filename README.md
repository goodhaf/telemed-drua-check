# 비대면 진료 처방금지 의약품 검색기 (자동 업데이트)

심평원 요양기관업무포털([비대면진료 처방금지 의약품 게시판](https://biz.hira.or.kr/indexS.ndo?PROGRAM_ID=MP00001801))에 매달 올라오는 최신 엑셀(`.xlsx`)을 **GitHub Actions**가 자동으로 수집하여 검색 웹페이지(`index.html`)로 빌드·배포하는 프로젝트입니다.

## 주요 기능
- **자동 업데이트**: 매월 1일·2일·15일·28일 오전 9시(KST)마다 심평원 최신 게시글의 `.xlsx`(급여 + 비급여 시트)를 자동 확인·반영 후 GitHub Pages로 배포
- **실시간 통합 검색**: 약품명, 영문 성분명(일반명), 약품코드, 일반명코드, 업체명 동시 검색
- **한글 초성 & 다중 키워드 검색**: `ㅈㄴㅍ`, `ㄹㅅㅅ` 같은 초성 검색 및 공백 구분 AND 검색
- **다중 품목 일괄 조회**: 여러 약품명·코드를 붙여넣어 처방금지 해당 여부 일괄 판별
- **상세 정보 & 동일 성분 품목 보기**: 품목 클릭 시 동일 일반명코드/성분의 다른 금지 품목 확인

---

## GitHub Pages 자동 배포 설정 방법 (최초 1회, 약 3분)

### 1. GitHub 저장소 생성 및 업로드
1. [GitHub](https://github.com/new)에서 새 저장소(예: `telemed-prohibited-drugs`)를 만듭니다. (**Public** 권장 — 무료 계정에서 GitHub Pages 사용 가능)
2. 이 폴더에서 터미널(PowerShell)을 열고 아래 명령어를 순서대로 실행합니다.
   ```powershell
   git init
   git add .
   git commit -m "feat: initial HIRA prohibited drug search app"
   git branch -M main
   git remote add origin https://github.com/<본인ID>/<저장소이름>.git
   git push -u origin main
   ```

### 2. GitHub Pages 활성화
1. GitHub 저장소 페이지에서 **Settings** → 왼쪽 메뉴 **Pages** 클릭
2. **Build and deployment → Source**를 **`GitHub Actions`**로 선택합니다.
3. **Settings → Actions → General → Workflow permissions**에서 **`Read and write permissions`**가 선택되어 있는지 확인 후 저장합니다.

### 3. 첫 배포 실행 및 접속 확인
1. 상단 **Actions** 탭 → **`Update HIRA Drug List & Deploy Pages`** 클릭 → **`Run workflow`** 버튼 클릭
2. 약 1~2분 후 완료되면 `https://<본인ID>.github.io/<저장소이름>/` 주소로 PC·모바일 어디서나 최신 검색기를 이용할 수 있습니다.

---

## 로컬에서 수동 업데이트/빌드하기
```powershell
pip install -r requirements.txt
playwright install chromium
python scripts/fetch_hira.py
python scripts/build_site.py
```
실행 후 `index.html` 또는 `비대면_처방금지_의약품_검색기.html`을 더블클릭해 열 수 있습니다.
