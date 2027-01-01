# `vids-creator` — Cinema-Grade Google Vids & `/browser` Computer-Use Suite

**Google Antigravity**에서 **`/browser` (Computer-Use)**와 **Google Workspace (`gdrive`)**를 결합해, 실제 **Google Vids 네이티브 엔진(`Veo 3.1` / `Gemini Omni` Image-to-Video · 네이티브 한국어 AI 보이스오버 · `Veo 3.1` 아바타 · 스톡 HD 영상 & 스튜디오 BGM)**으로 최고 품질의 5분~90분+ 동영상을 제작하는 에이전트 스킬입니다.

정적인 슬라이드쇼(이미지+단순 줌+합성음)가 아니라, **일관된 16:9 키프레임 화보가 풀블리드(Full-Bleed)로 삽입된 Google Slides → `파일 → 동영상으로 변환` → `/browser`로 Google Vids 내부 `Image → Generate video (Veo 3.1 / Omni)` 자동 실행** 구조를 통해 인물·의상·조명이 흔들리지 않는 진짜 시네마급 모션 영상을 뽑아냅니다.

---

## v4 시네마급 하이브리드 아키텍처

```mermaid
flowchart LR
  A["storyboard.json<br/>veo_i2v · vids_stock · bgm_query"] --> B["plan_budget.py<br/>30분/50오브젝트 검증 · TTS 린트"]
  B --> C["generate_image (16:9)<br/>일관된 인물·조명 키프레임 생성"]
  C --> D["build_slides_pptx.py --images-dir<br/>풀블리드 키프레임 + 발표자 노트 .pptx"]
  D --> E["gdrive 업로드<br/>네이티브 Google Slides 자동 변환"]
  E --> F["generate_browser_runbook.py<br/>/browser Computer-Use 런북 컴파일"]
  F --> G["/browser (로컬 Antigravity App / Chrome)<br/>Convert to Video → AI 보이스오버 →<br/>Veo I2V 모션 생성 → 스톡/BGM → MP4 Export"]
  G --> H["stitch_vids_parts.py<br/>30분+ 멀티파트 -14 LUFS · 챕터 · 자막 마스터링"]
```

---

## 왜 이 방식이 최고 품질인가?

1. **키프레임 기반 `Veo 3.1` / `Gemini Omni` Image-to-Video**:
   - 순수 텍스트-투-비디오는 씬마다 인물 얼굴과 옷이 바뀌지만, `build_slides_pptx.py --images-dir`는 `veo_i2v` 씬에 **텍스트 없는 100% 풀블리드 16:9 키프레임 사진**을 슬라이드로 넣어 Google Slides로 변환합니다.
   - `/browser`가 Google Vids에서 각 키프레임 이미지를 클릭해 **`Generate video`**를 실행하면, 동일한 주인공과 조명이 유지된 채 자연스럽게 움직이는 진짜 시네마 영상 클립으로 업그레이드됩니다.
2. **네이티브 Google Vids 한국어 AI 보이스오버 & 실제 스튜디오 BGM**:
   - 모든 슬라이드의 발표자 노트(Speaker Notes)에 마크다운·발음 함정이 제거된 순수 구어체 대본이 들어가 있어, Vids에서 **`발표자 노트로 대체 → 모든 씬`** 한 번으로 전체 내레이션이 완성됩니다.
   - 합성 신스음이 아닌 Google Vids **Stock → Music**의 실제 스튜디오 음원(`bgm_query`, 볼륨 15~20% 덕킹)과 **Stock → Videos** HD B-roll(`stock_query`)을 사용합니다.
3. **Computer-Use 안정성 최적화**:
   - 40개 씬을 마우스 드래그로 하나씩 만드는 대신, Google Slides 변환으로 30초 만에 타임라인·키프레임·대본을 일괄 세팅하고, `/browser`는 오직 고부가가치 작업(Veo 모션 생성·스톡·BGM·트랜지션·MP4 내보내기)에만 집중합니다.

> **실행 환경 참고**: `/browser`로 Google Vids 웹 편집기를 직접 조작하려면 Google 계정에 로그인된 **로컬 Antigravity Desktop App (내장 브라우저)** 또는 **로컬 Antigravity CLI/IDE + Chrome**에서 실행해야 합니다. 원격(클라우드) 대화에서는 키프레임 풀블리드 Google Slides 업로드와 `/browser` 실행 런북(`part_XX_browser_prompt.md`) 생성까지 자동으로 완료해 드립니다.

---

## 디렉터리 구조

```text
vids-creator/
├── SKILL.md                                         # 에이전트 메인 워크플로우 지침 (v4)
├── README.md                                        # 설치 및 사용 가이드
├── references/
│   ├── vids-computer-use-playbook.md                # Google Vids /browser Computer-Use 시네마 플레이북
│   ├── vids-limits-and-architecture.md              # Google Vids 30분/50오브젝트/45슬라이드 한도 & 연속성 규칙
│   ├── style-playbooks.md                           # 스토리텔링 / Slides / 아바타·화면녹화 플레이북
│   ├── ai-prompts-and-voiceover.md                  # TTS 대본 규칙 & Veo 3.1/Gemini Omni 프롬프트 공식
│   └── workspace-and-browser-automation.md          # gdrive 업로드 & /browser 자동화 가이드
├── scripts/
│   ├── plan_budget.py                               # 예산 검증 · TTS 린트 · --auto-optimize · 샷 메타데이터
│   ├── build_slides_pptx.py                         # 풀블리드 16:9 키프레임 이미지 + 발표자 노트 .pptx 생성기
│   ├── generate_browser_runbook.py                  # Google Vids /browser Computer-Use 런북 & 슈퍼프롬프트 생성기
│   ├── render_storyboard_html.py                    # 인터랙티브 HTML 컨트롤 룸 렌더러
│   ├── stitch_vids_parts.py                         # 30분+ 멀티파트 마스터링 (MPEG-TS 무손실 / -14 LUFS / 챕터 / SRT·VTT)
│   └── render_autonomous_video.py                   # (선택) 오프라인 러프컷 미리보기 렌더러
└── tests/
    └── run_tests.py                                 # 6단계 E2E 자동 검증 스위트
```

---

## 설치 방법 (Google Antigravity)

```bash
# 워크스페이스 스킬로 설치 (팀/프로젝트 공유)
git clone https://github.com/sunjongos/vids-creator.git .agents/skills/vids-creator

# 또는 글로벌 스킬로 설치 (머신 전체 적용)
git clone https://github.com/sunjongos/vids-creator.git ~/.gemini/config/skills/vids-creator
```

---

## 빠른 시작 (CLI + `/browser`)

```bash
# 1. 스토리보드 예산 검증 & 자동 최적화
python3 scripts/plan_budget.py --plan storyboard.json --out vids_production_pack --auto-optimize

# 2. 풀블리드 16:9 키프레임 이미지가 내장된 Slides (.pptx) & HTML 컨트롤 룸 생성
python3 scripts/build_slides_pptx.py \
  --pack-dir vids_production_pack \
  --images-dir ./scene_images
python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack

# 3. Google Drive에 네이티브 Google Slides로 업로드 후, /browser Computer-Use 런북 컴파일
python3 scripts/generate_browser_runbook.py \
  --pack-dir vids_production_pack \
  --slides-url "https://docs.google.com/presentation/d/<SLIDES_ID>/edit"

# 4. 로컬 Antigravity App / CLI에서 part_01_browser_prompt.md 의 /browser 명령 실행!

# 5. (30분 초과 멀티파트인 경우) Vids에서 내보낸 MP4 파트 마스터링 병합
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### 전체 6단계 E2E 검증 실행

```bash
python3 tests/run_tests.py
```

---

## License

MIT
