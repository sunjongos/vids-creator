# `vids-creator` — Google Vids Long-Form Video Agent Skill

**Google Antigravity**에서 **Google Vids**로 10분~90분+ 긴 영상을 안정적으로 기획·분할·제작·병합하기 위한 에이전트 스킬입니다.

Google Vids의 프로젝트당 하드 리밋(**최대 30분**, **비디오 오브젝트 50개**, **오디오 오브젝트 50개**, **AI 슬라이드 45장**)을 넘지 않도록 자동으로 예산을 검증하고, 길이에 따라 **단일 프로젝트(Mode A)** 또는 **멀티파트 분할 후 `ffmpeg` 자동 병합(Mode B)**으로 워크플로우를 자동 분기합니다.

---

## 주요 기능

- **자동 아키텍처 분기 (`Mode A` vs `Mode B`)**
  - **Mode A (단일 프로젝트)**: 예상 길이 ≤ 26분, 비디오 오브젝트 ≤ 45개, 오디오 오브젝트 ≤ 42개, AI 슬라이드 ≤ 40장
  - **Mode B (멀티파트 분할 & 병합)**: 위 안전 한도를 초과하면 챕터 단위로 자동 분할 → Vids 파트별 제작/내보내기 → `ffmpeg`로 마스터 MP4 자동 병합
- **3가지 영상 스타일 플레이북 지원 (혼합 가능)**
  1. 문서/아이디어 기반 **스토리텔링 · 유튜브 정보 영상**
  2. **Google Slides 발표 · 강의 영상** (발표자 노트 → Vids AI 보이스오버 변환)
  3. **AI 아바타 · 화면 녹화(Recording Studio) 튜토리얼/교육 영상**
- **한국어/다국어 AI 보이스오버 & `Veo 3.1` / `Gemini Omni` 프롬프트 최적화**
  - 한·영 혼합 발화 속도 자동 계산(한국어 공백 제외 ~280자/분, 영어 ~145단어/분)
  - 마크다운 기호 자동 제거로 Vids 보이스오버/발표자 노트 복사-붙여넣기 즉시 가능
  - 프로젝트 공통 **Visual Style Anchor**를 모든 AI B-roll 프롬프트에 자동 병합
- **마스터 MP4 자동 후처리 (`scripts/stitch_vids_parts.py`)**
  - 1080p / 30fps / H.264 / AAC 48kHz 통일 및 **EBU R128 (`-14 LUFS`)** 음량 정규화
  - 선택적 크로스페이드(`--crossfade 0.5`) 및 무손실 고속 병합(`--mode fast`) 지원
  - 실측 길이 기반 **MP4 챕터 메타데이터 삽입** + **`youtube_chapters.txt` 자동 생성**
  - 파트별 `.srt` 자막 타임스탬프 오프셋 자동 보정 및 통합(`--merge-srt`)

---

## 디렉터리 구조

```text
vids-creator/
├── SKILL.md                                   # 에이전트 메인 워크플로우 지침
├── README.md                                  # 설치 및 사용 안내
├── references/
│   ├── vids-limits-and-architecture.md        # Google Vids 한도 및 멀티파트 연속성 규칙
│   ├── style-playbooks.md                     # 3가지 제작 스타일별 플레이북
│   └── ai-prompts-and-voiceover.md            # 보이스오버 대본 규칙 & Veo/Omni 프롬프트 공식
└── scripts/
    ├── plan_budget.py                         # 스토리보드 예산 검증 · 자동 분할 · 가이드 생성기
    └── stitch_vids_parts.py                   # 파트별 MP4 병합 · 음량 정규화 · 챕터/SRT 통합기
```

---

## 설치 방법 (Google Antigravity)

### 방법 1: 워크스페이스 스킬로 설치 (팀 공유 권장)

프로젝트 루트에서 `.agents/skills/vids-creator`로 클론합니다:

```bash
git clone https://github.com/<YOUR_USERNAME>/vids-creator.git .agents/skills/vids-creator
```

### 방법 2: 글로벌 스킬로 설치 (모든 프로젝트에서 사용)

```bash
git clone https://github.com/<YOUR_USERNAME>/vids-creator.git ~/.gemini/config/skills/vids-creator
```

### 필수/선택 요구사항

- **Python 3.9+** (외부 pip 패키지 불필요, 표준 라이브러리만 사용)
- **`ffmpeg` / `ffprobe`** (멀티파트 MP4 실제 렌더링 시 필요; `--dry-run`은 `ffmpeg` 없이도 동작)
  - Ubuntu / Debian: `sudo apt-get update && sudo apt-get install -y ffmpeg`
  - macOS: `brew install ffmpeg`

---

## 사용 예시

### 1. Antigravity 채팅에서 바로 호출

- *"Google Vids로 45분짜리 AI 에이전트 입문 유튜브 영상 기획하고 파트별 대본 만들어줘"*
- *"슬라이드 60장짜리 강의 자료를 Google Vids 영상으로 변환할 수 있게 분할하고 가이드 만들어줘"*
- *"Vids에서 내보낸 `part_01.mp4`~`part_03.mp4`를 음량 정규화하고 챕터·자막까지 하나로 합쳐줘"*

### 2. CLI 스크립트 직접 실행

#### (1) 스토리보드 템플릿 생성 및 예산 검증 / 파트 자동 분할

```bash
# 스타터 스토리보드 JSON 생성
python3 scripts/plan_budget.py --init-template storyboard.json

# 예산 검증 및 제작 패키지(vids_production_pack/) 생성
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack
```

생성 결과물:
- `vids_production_pack/budget_report.md` — 한도 사용률 요약 및 경고 리포트
- `vids_production_pack/part_XX_vids_guide.md` — 파트별 Vids 복사-붙여넣기용 대본/프롬프트 가이드
- `vids_production_pack/parts_manifest.json` — 병합 스크립트 입력 매니페스트
- `vids_production_pack/estimated_chapters.txt` — 예상 유튜브 챕터 목록

#### (2) Google Vids에서 내보낸 파트별 MP4 병합

Google Vids에서 각 파트를 MP4로 내보내(`Share > Download / Export as MP4`) `./exports/part_01.mp4`, `part_02.mp4`, ... 로 저장한 뒤 실행합니다:

```bash
# 1단계: Dry-run으로 스트림 정보·챕터 타임스탬프·ffmpeg 명령 미리 확인
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --merge-srt --dry-run

# 2단계: 실제 렌더링 (1080p/30fps + -14 LUFS 음량 정규화 + 챕터 + SRT 통합)
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --merge-srt
```

---

## Google Vids 핵심 제한 참고 (2026–2027 기준)

| 항목 | 프로젝트당 하드 리밋 | `vids-creator` 기본 안전 목표 |
| :--- | :---: | :---: |
| 프로젝트 최대 길이 | 30분 (초과 시 단축 외 편집 잠금) | 파트당 ≤ 26분 |
| Recording Studio 단일 녹화 | 30분 | 테이크당 ≤ 20분 |
| 비디오 오브젝트 | 50개 | 파트당 ≤ 45개 |
| 오디오 오브젝트 (음성+BGM+효과음) | 50개 | 파트당 ≤ 42개 |
| Google Slides 변환 (AI 음성 포함) | 45장 | 파트당 ≤ 40장 |

---

## License

MIT
