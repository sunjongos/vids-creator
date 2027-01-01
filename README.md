# `vids-creator` — Autonomous & Google Vids Long-Form Video Production Suite

**Google Antigravity**에서 기획 · 대본 · 예산 검증 · Google Slides 자동 변환은 물론, **완성된 1080p MP4 영상 렌더링 및 Google Drive 업로드까지 원스톱으로 자동화**하는 에이전트 스킬입니다.

Google Vids의 프로젝트당 하드 리밋(**최대 30분**, **비디오 오브젝트 50개**, **오디오 오브젝트 50개**, **AI 슬라이드 45장**)을 자동 관리하며, 아래 **두 가지 트랙을 모두 지원**합니다:
- **Track A — 자율 완성 MP4 렌더링 (`render_autonomous_video.py`)**: 16:9 AI 비주얼 + 다국어 신경망 TTS(`edge-tts`) + 에디토리얼 오버레이 + 켄 번즈(Ken Burns) 모션 + 앰비언트 BGM + 자막(번인 & 소프트) + 챕터 + `-14 LUFS` 마스터링까지 클릭 없이 완성 MP4를 생성하고 Google Drive에 바로 업로드합니다 (완성 MP4는 바로 재생·유튜브 업로드하거나 Google Vids에서 `삽입 → 드라이브`로 이어 편집 가능).
- **Track B — Google Vids 네이티브 제작 & 멀티파트 마스터링**: 발표자 노트가 채워진 16:9 `.pptx`(클릭 3번으로 Slides → Vids 변환)와 Gemini `@Doc` 원고를 생성하고, 30분 초과 멀티파트 MP4를 무손실 MPEG-TS 또는 크로스페이드 정규화로 병합합니다.

---

## 전체 파이프라인 아키텍처

```mermaid
flowchart LR
  A["storyboard.json"] --> B["plan_budget.py<br/>TTS 린트 · --auto-optimize"]
  B --> C["render_autonomous_video.py<br/>16:9 비주얼 + Neural TTS + BGM + 자막"]
  B --> D["build_slides_pptx.py<br/>16:9 슬라이드 + 발표자 노트"]
  B --> E["render_storyboard_html.py<br/>인터랙티브 컨트롤 룸"]
  C --> F["master_final.mp4<br/>1080p · -14 LUFS · 챕터 · 0 오류 검증"]
  D --> G["Google Drive / Slides<br/>3-Click Convert to Video"]
  G --> H["stitch_vids_parts.py<br/>멀티파트 마스터링 병합"]
  F --> I["Google Drive 자동 업로드<br/>즉시 재생 · YouTube · Vids 임포트"]
```

---

## 주요 기능

### 1. 자율 1080p MP4 완성 렌더러 (`scripts/render_autonomous_video.py`) — NEW in v3
- **신경망 보이스오버 & 정밀 자막**: `edge-tts` 기반 한국어(`ko-KR-SunHiNeural`) · 영어(`en-US-AvaNeural`) · 일본어 등 다국어 TTS 합성과 문절 단위 `.srt`/`.vtt` 타임스탬프 자동 생성 (`--tts-mode silent`로 오프라인/CI 테스트도 지원).
- **에디토리얼 글래스모피즘 오버레이 & 켄 번즈 모션**: Pillow로 챕터 배지·세리프 제목·핵심 포인트 카드·하단 진행 바를 1920×1080 RGBA로 합성하고, FFmpeg `trunc()` 슈퍼샘플 크롭으로 떨림 없는 부드러운 카메라 팬/줌을 적용합니다.
- **초고속 앰비언트 BGM & 무손실 MPEG-TS 병합**: FFmpeg 네이티브 4코드 모닝 앰비언트 패드(`Cmaj9 → Am9 → Fmaj9 → G6`)를 1초 만에 합성해 `-14 LUFS`로 믹싱하며, `h264_mp4toannexb` MPEG-TS 무손실 비디오 병합으로 H.264 NAL 손상을 원천 차단합니다.
- **자동 품질 검수(Self-QA)**: 렌더링 직후 `ffmpeg -v error -i out.mp4 -f null -` 전체 프레임 디코딩 무결성 검증 및 3개 대표 구간 QA 프레임(`--qa-frames`) 자동 추출.

### 2. 스마트 예산 엔진 & TTS 발음 린터 (`scripts/plan_budget.py`)
- **자동 분기 (`Mode A` 단일 vs `Mode B` 멀티파트)**: 한·영 혼합 발화 속도(한국어 공백 제외 ~280자/분, 영어 ~145단어/분)를 추정해 안전 한도 초과 시 챕터 경계에서 자동 분할합니다.
- **`--auto-optimize`**: 짧은 마이크로 씬(< 22초) 자동 병합(50 오디오 오브젝트 초과 방지) 및 초장문 단독 씬(> 95초) 문장 경계 분할.
- **TTS 발음 해저드 린트**: URL, 어색한 기호/약어(`3x`, `->`, `&`, `/`), 초장문, 한·영 혼용 비율 역전 검출.

### 3. 3-Click Google Slides `.pptx` & 인터랙티브 HTML 컨트롤 룸
- [build_slides_pptx.py](./scripts/build_slides_pptx.py): 외부 의존성 없이 16:9 `.pptx` + 발표자 노트 자동 생성 (45장 초과 시 `part_01a`/`part_01b` 자동 서브 분할).
- [render_storyboard_html.py](./scripts/render_storyboard_html.py): 파트별 한도 게이지, 비례 타임라인, 검색/필터, 1클릭 대본·`Veo 3.1`/`Gemini Omni` 프롬프트 복사 대시보드.

### 4. 방송급 멀티파트 마스터링 병합기 (`scripts/stitch_vids_parts.py`)
- `--mode normalize`: 1080p/30fps 통일, EBU R128 `-14 LUFS` (`48kHz Stereo AAC`), 안전한 크로스페이드(`--crossfade 0.5`), 비례 챕터 스케일링.
- `--mode fast`: **MPEG-TS (`h264_mp4toannexb`) 무손실 비디오 병합 + 클린 PCM 오디오 결합**으로 NAL/DTS 깨짐 없는 고속 병합.
- `.srt` / `.vtt` 양방향 자막 병합 + MP4 내부 토글형 `mov_text` 소프트 자막 삽입(`--embed-subs`).

---

## 디렉터리 구조

```text
vids-creator/
├── SKILL.md                                         # 에이전트 메인 워크플로우 지침 (v3)
├── README.md                                        # 설치 및 사용 가이드
├── references/
│   ├── vids-limits-and-architecture.md              # Google Vids 하드 리밋 및 멀티파트 연속성 규칙
│   ├── style-playbooks.md                           # 스토리텔링 / Slides / 아바타·화면녹화 플레이북
│   ├── ai-prompts-and-voiceover.md                  # TTS 대본 규칙 & Veo 3.1/Gemini Omni 프롬프트 공식
│   └── workspace-and-browser-automation.md          # 자율 MP4 · .pptx · @Doc · gdrive · /browser 가이드
├── scripts/
│   ├── plan_budget.py                               # 예산 검증 · TTS 린트 · --auto-optimize · 분할기
│   ├── build_slides_pptx.py                         # 16:9 .pptx + 발표자 노트 자동 생성기 (무의존성)
│   ├── render_storyboard_html.py                    # 인터랙티브 HTML 컨트롤 룸 렌더러
│   ├── render_autonomous_video.py                   # 자율 1080p MP4 완성 렌더러 (TTS+오버레이+BGM+QA)
│   └── stitch_vids_parts.py                         # 멀티파트 마스터링 · MPEG-TS 무손실 · 자막/챕터 통합
└── tests/
    └── run_tests.py                                 # 5단계 E2E 자동 검증 스위트 (실제 ffmpeg 렌더링 포함)
```

---

## 설치 방법 (Google Antigravity)

```bash
# 워크스페이스 스킬로 설치 (팀/프로젝트 공유)
git clone https://github.com/sunjongos/vids-creator.git .agents/skills/vids-creator

# 또는 글로벌 스킬로 설치 (머신 전체 적용)
git clone https://github.com/sunjongos/vids-creator.git ~/.gemini/config/skills/vids-creator
```

### 요구사항
- **Python 3.9+** (`plan_budget.py`, `build_slides_pptx.py`, `render_storyboard_html.py`, `stitch_vids_parts.py`는 외부 `pip` 의존성 **0개**)
- **자율 MP4 렌더링(`render_autonomous_video.py`) 사용 시**:
  - `ffmpeg` / `ffprobe` (`sudo apt-get install -y ffmpeg` 또는 `brew install ffmpeg`)
  - `pip install edge-tts pillow` (신경망 TTS 및 에디토리얼 오버레이)

---

## 빠른 시작 (CLI)

```bash
# 1. 스타터 스토리보드 생성 → 예산 검증 · 자동 최적화
python3 scripts/plan_budget.py --init-template storyboard.json
python3 scripts/plan_budget.py --plan storyboard.json --out vids_production_pack --auto-optimize

# 2. 16:9 Slides (.pptx) + HTML 컨트롤 룸 생성
python3 scripts/build_slides_pptx.py --pack-dir vids_production_pack
python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack

# 3A. (자율 완성 트랙) 1080p 완성 MP4 자동 렌더링 + QA 프레임 추출
python3 scripts/render_autonomous_video.py \
  --pack-dir vids_production_pack \
  --images-dir ./scene_images \
  --output ./master_final.mp4 \
  --qa-frames ./qa_frames

# 3B. (Google Vids 멀티파트 트랙) Vids에서 내보낸 MP4 파트 마스터링 병합
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### 전체 5단계 E2E 테스트 실행

```bash
python3 tests/run_tests.py
```

---

## License

MIT
