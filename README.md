# `vids-creator` — Google Vids Long-Form Video Production Suite

**Google Antigravity**에서 **Google Vids**로 10분~90분+ 장편 영상을 기획·예산 검증·슬라이드 자동 생성·마스터링 병합까지 끝내는 엔드투엔드 에이전트 스킬입니다.

Google Vids의 프로젝트당 하드 리밋(**최대 30분**, **비디오 오브젝트 50개**, **오디오 오브젝트 50개**, **AI 슬라이드 45장**)을 자동 관리하고, **발표자 노트가 채워진 16:9 `.pptx` 자동 생성**을 통해 40개 이상의 씬과 대본을 **클릭 3번** 만에 Google Vids 타임라인과 AI 보이스오버로 변환할 수 있습니다.

---

## 핵심 아키텍처 & 주요 기능

```mermaid
flowchart LR
  A["storyboard.json"] --> B["plan_budget.py<br/>TTS 린트 · --auto-optimize"]
  B --> C["part_XX_slides.pptx<br/>16:9 슬라이드 + 발표자 노트"]
  B --> D["storyboard_preview.html<br/>인터랙티브 컨트롤 룸"]
  B --> E["part_XX_gemini_doc.md<br/>Gemini '@Doc' 원고"]
  C --> F["Google Slides → Vids<br/>Convert to Video (3-Click)"]
  F --> G["part_01..N.mp4 (+ .srt/.vtt)"]
  G --> H["stitch_vids_parts.py<br/>-14 LUFS · 챕터 · 자막 마스터링"]
  H --> I["master_final.mp4"]
```

### 1. 스마트 예산 엔진 & TTS 발음 린터 (`scripts/plan_budget.py`)
- **자동 분기 (`Mode A` 단일 vs `Mode B` 멀티파트)**: 한·영 혼합 발화 속도(한국어 공백 제외 ~280자/분, 영어 ~145단어/분)를 정밀 추정해 안전 한도 초과 시 챕터 경계에서 자동 분할합니다.
- **`--auto-optimize` 씬 자동 최적화**:
  - 짧은 마이크로 씬(< 22초)을 동일 챕터 내에서 멀티 비트 씬으로 자동 통합해 **50 오디오 오브젝트 한도 초과를 방지**합니다.
  - 지나치게 긴 단독 내레이션 씬(> 95초)을 문장 경계에서 균등 분할합니다.
- **AI 보이스오버 / TTS 발음 해저드 린트**: URL, 어색한 기호/약어(`3x`, `->`, `&`, `/`), 호흡 없는 초장문, 한·영 혼용 비율 역전(Vids 언어 자동 감지 오류 원인)을 사전 검출합니다.

### 2. 3-Click Google Slides `.pptx` & Gemini `@Doc` 생성기 (`scripts/build_slides_pptx.py`)
- 외부 패키지 없이(Python 표준 라이브러리 100%) 와이드스크린(16:9) 다크 에디토리얼 디자인의 `part_XX_slides.pptx`를 생성합니다.
- 모든 슬라이드의 **발표자 노트(Speaker Notes)**에 마크다운이 제거된 순수 내레이션 대본을 자동 삽입합니다.
- Google Slides에서 열고 **`파일 → 동영상으로 변환(Convert to video)` → `발표자 노트로 대체(Replace with speaker notes)` → `모든 씬 보이스오버 생성`**만 누르면 수십 개의 씬과 내레이션이 한 번에 완성됩니다.

### 3. 인터랙티브 HTML 프로덕션 컨트롤 룸 (`scripts/render_storyboard_html.py`)
- 파트별 한도 게이지(시간, 비디오/오디오 오브젝트, 슬라이드), 시각 타입별 비례 타임라인 바, 파트·타입 필터 및 검색, 씬별 **원클릭 대본 복사 / `Veo 3.1`·`Gemini Omni` 프롬프트 복사** 대시보드(`storyboard_preview.html`)를 생성합니다.

### 4. 방송급 멀티파트 마스터링 파이프라인 (`scripts/stitch_vids_parts.py`)
- 해상도·프레임레이트 통일(`1920x1080 @ 30fps, yuv420p`) 및 **EBU R128 (`-14 LUFS`, `-1.5 dBTP`)** 음량 정규화로 AI 보이스오버·아바타·마이크 녹음 간 볼륨 편차를 제거합니다.
- 안전한 파트 간 오디오/비디오 크로스페이드(`--crossfade 0.5`, 짧은 클립 자동 클램핑)를 지원합니다.
- 실측 MP4 재생시간 비례 **챕터 타임스탬프 자동 스케일링** → MP4 내부 `[CHAPTER]` 마커 삽입 + 유튜브 `00:00` 규격 `master_final_chapters.txt` 출력.
- **`.srt` 및 `.vtt`(`WebVTT`) 자막 자동 병합** + MP4 내부 토글형 소프트 자막 트랙(`mov_text`) 삽입(`--embed-subs`).

---

## 디렉터리 구조

```text
vids-creator/
├── SKILL.md                                         # 에이전트 메인 워크플로우 지침
├── README.md                                        # 설치 및 사용 가이드
├── references/
│   ├── vids-limits-and-architecture.md              # Google Vids 하드 리밋 및 멀티파트 연속성 규칙
│   ├── style-playbooks.md                           # 스토리텔링 / Slides / 아바타·화면녹화 플레이북
│   ├── ai-prompts-and-voiceover.md                  # TTS 대본 규칙 & Veo 3.1/Gemini Omni 프롬프트 공식
│   └── workspace-and-browser-automation.md          # .pptx / @Doc / gdrive / 로컬 /browser 자동화 가이드
├── scripts/
│   ├── plan_budget.py                               # 예산 검증 · TTS 린트 · --auto-optimize · 분할기
│   ├── build_slides_pptx.py                         # 16:9 .pptx + 발표자 노트 자동 생성기 (무의존성)
│   ├── render_storyboard_html.py                    # 인터랙티브 HTML 컨트롤 룸 렌더러
│   └── stitch_vids_parts.py                         # ffmpeg 마스터링 · 크로스페이드 · 챕터 · SRT/VTT/소프트자막
└── tests/
    └── run_tests.py                                 # OpenXML 무결성 · XSS · 실제 ffmpeg 렌더링 E2E 테스트
```

---

## 설치 방법 (Google Antigravity)

```bash
# 워크스페이스 스킬로 설치 (팀/프로젝트 공유)
git clone https://github.com/<YOUR_USERNAME>/vids-creator.git .agents/skills/vids-creator

# 또는 글로벌 스킬로 설치 (머신 전체 적용)
git clone https://github.com/<YOUR_USERNAME>/vids-creator.git ~/.gemini/config/skills/vids-creator
```

### 요구사항
- **Python 3.9+** (외부 `pip` 의존성 **0개** — 100% 표준 라이브러리)
- **`ffmpeg` / `ffprobe`** (MP4 마스터링 렌더링 시 필요; 기획·`.pptx`·`.html`·`--dry-run`은 `ffmpeg` 없이 동작)
  - Ubuntu / Debian: `sudo apt-get update && sudo apt-get install -y ffmpeg`
  - macOS: `brew install ffmpeg`

---

## 빠른 시작 (CLI)

```bash
# 1. 스타터 스토리보드 템플릿 생성
python3 scripts/plan_budget.py --init-template storyboard.json

# 2. 예산 검증 + 씬 자동 최적화 + 가이드/매니페스트 생성
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack \
  --auto-optimize

# 3. Google Slides 변환용 16:9 .pptx (발표자 노트 포함) & HTML 컨트롤 룸 생성
python3 scripts/build_slides_pptx.py --pack-dir vids_production_pack
python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack

# 4. Google Vids에서 내보낸 part_01.mp4, part_02.mp4 마스터링 병합
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### 자동화 테스트 스위트 실행

```bash
python3 tests/run_tests.py
```

---

## Google Vids 핵심 제한 요약 (2026–2027)

| 리소스 | 프로젝트당 하드 리밋 | `vids-creator` 안전 목표 |
| :--- | :---: | :---: |
| 프로젝트 총 길이 | **30분** (초과 시 길이 단축 외 편집 잠금) | 파트당 **≤ 26분** |
| Recording Studio 단일 테이크 | **30분** | 테이크당 **≤ 20분** |
| 비디오 오브젝트 | **50개** | 파트당 **≤ 45개** |
| 오디오 오브젝트 (음성 + BGM + 효과음) | **50개** | 파트당 **≤ 42개** |
| Google Slides 가져오기 (AI 보이스오버 포함) | **45장** | 파트당 **≤ 40장** |

---

## License

MIT
