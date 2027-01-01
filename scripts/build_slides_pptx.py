#!/usr/bin/env python3
"""
Zero-Dependency 16:9 PowerPoint (.pptx) Generator for Google Slides -> Google Vids (v4).

Now supports **Cinema Keyframe Mode** (`--images-dir`):
- Embeds full-bleed 16:9 high-resolution photographs/keyframes directly inside
  OpenXML (`ppt/media/imageN.jpg` + `<p:pic>`) so Google Slides imports the exact
  consistent visual for every scene!
- On `veo_i2v` / `ai_clip` scenes (with `--clean-keyframes`, enabled by default
  when `--images-dir` is supplied), keeps the keyframe slide 100% text-free and
  borderless so clicking `Image -> Generate video` (Veo 3.1 / Gemini Omni) inside
  Google Vids animates a completely clean cinematic photograph!
- Pre-populates clean spoken narration inside **Speaker Notes** (`ph type="body" idx="1"`)
  for instant `Replace with speaker notes` AI Voiceover generation in Google Vids.
- Automatically sub-chunks parts exceeding `--max-slides-per-deck` (default 45).
"""

import argparse
import html
import json
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

I2V_TYPES = {"ai_clip", "veo_i2v", "veo_t2v"}


def xml_escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def make_paragraphs_xml(
    lines: List[str],
    font_pt: int = 24,
    color_hex: str = "F8FAFC",
    bold: bool = False,
    bullet: bool = False,
) -> str:
    if not lines:
        return '<a:p><a:endParaRPr lang="ko-KR" sz="1800"/></a:p>'
    sz = font_pt * 100
    b_attr = ' b="1"' if bold else ""
    paras: List[str] = []
    for ln in lines:
        clean_ln = ln.strip()
        if not clean_ln:
            paras.append(f'<a:p><a:endParaRPr lang="ko-KR" sz="{sz}"/></a:p>')
            continue
        ppr = (
            '<a:pPr marL="342900" indent="-228600"><a:buChar char="•"/></a:pPr>'
            if bullet
            else '<a:pPr algn="l"/>'
        )
        paras.append(
            f"<a:p>{ppr}"
            f'<a:r><a:rPr lang="ko-KR" sz="{sz}"{b_attr} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>'
            f'<a:latin typeface="Pretendard"/><a:ea typeface="Pretendard"/>'
            f"</a:rPr><a:t>{xml_escape(clean_ln)}</a:t></a:r></a:p>"
        )
    return "".join(paras)


def resolve_scene_image(
    scene: Dict[str, Any], global_idx: int, images_dir: Optional[Path]
) -> Optional[Path]:
    if not images_dir or not images_dir.exists():
        return None
    sc_id = str(scene.get("id", f"S{global_idx:02d}")).lower()
    patterns = [
        f"*scene_{global_idx:02d}*.jpg",
        f"*scene_{global_idx:02d}*.jpeg",
        f"*scene_{global_idx:02d}*.png",
        f"{sc_id}.jpg",
        f"{sc_id}.jpeg",
        f"{sc_id}.png",
        f"{global_idx:02d}.jpg",
        f"{global_idx:02d}.png",
        f"{global_idx:02d}_*.jpg",
        f"{global_idx:02d}_*.png",
    ]
    for pat in patterns:
        matches = sorted(images_dir.glob(pat))
        if matches:
            return matches[-1]
    return None


def build_clean_keyframe_slide_xml(img_rid: str, scene_title: str) -> str:
    """100% pure full-bleed 16:9 image slide ready for Vids `Image -> Generate video` (Veo/Omni)."""
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg>
      <p:bgPr>
        <a:solidFill><a:srgbClr val="0B1120"/></a:solidFill>
        <a:effectLst/>
      </p:bgPr>
    </p:bg>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      <p:pic>
        <p:nvPicPr>
          <p:cNvPr id="2" name="Keyframe {xml_escape(scene_title)}"/>
          <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
          <p:nvPr/>
        </p:nvPicPr>
        <p:blipFill>
          <a:blip r:embed="{img_rid}"/>
          <a:stretch><a:fillRect/></a:stretch>
        </p:blipFill>
        <p:spPr>
          <a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
      </p:pic>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def build_cinema_overlay_slide_xml(
    scene: Dict[str, Any], img_rid: str
) -> str:
    """Full-bleed 16:9 photo background + sleek left-side translucent editorial card (native editable Vids shapes!)."""
    chapter = scene.get("chapter_title", "")
    title = scene.get("title", "")
    raw_bullets = scene.get("on_screen_text") or []
    bullets = [raw_bullets] if isinstance(raw_bullets, str) else [str(x) for x in raw_bullets if str(x).strip()]

    chapter_para = make_paragraphs_xml([chapter], font_pt=12, color_hex="F6E0B0", bold=True)
    title_para = make_paragraphs_xml([title], font_pt=28, color_hex="FAF8F2", bold=True)
    body_para = make_paragraphs_xml(bullets[:4], font_pt=17, color_hex="E2E8F0", bullet=True)

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      <p:pic>
        <p:nvPicPr>
          <p:cNvPr id="2" name="BackgroundPhoto"/>
          <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
          <p:nvPr/>
        </p:nvPicPr>
        <p:blipFill>
          <a:blip r:embed="{img_rid}"/>
          <a:stretch><a:fillRect/></a:stretch>
        </p:blipFill>
        <p:spPr>
          <a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
      </p:pic>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="3" name="EditorialScrimCard"/>
          <p:cNvSpPr/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="548640" y="640080"/><a:ext cx="5394960" cy="4846320"/></a:xfrm>
          <a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom>
          <a:solidFill><a:srgbClr val="0F172A"><a:alpha val="76000"/></a:srgbClr></a:solidFill>
          <a:ln w="12700"><a:solidFill><a:srgbClr val="D9B26C"><a:alpha val="55000"/></a:srgbClr></a:solidFill></a:ln>
        </p:spPr>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="4" name="ChapterLabel"/>
          <p:cNvSpPr txBox="1"/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="822960" y="883920"/><a:ext cx="4846320" cy="426720"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{chapter_para}</p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="5" name="Title"/>
          <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>
          <p:nvPr><p:ph type="title"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="822960" y="1371600"/><a:ext cx="4846320" cy="1158240"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{title_para}</p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="6" name="Body"/>
          <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>
          <p:nvPr><p:ph idx="1"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="822960" y="2651760"/><a:ext cx="4846320" cy="2590800"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{body_para}</p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def build_deck_slide_xml(scene: Dict[str, Any]) -> str:
    """Clean dark-editorial slide layout when no keyframe photograph is supplied."""
    chapter = scene.get("chapter_title", "")
    title = scene.get("title", "Scene")
    raw_bullets = scene.get("on_screen_text") or []
    bullets = [raw_bullets] if isinstance(raw_bullets, str) else [str(x) for x in raw_bullets if str(x).strip()]
    if not bullets and scene.get("script_clean"):
        sents = [s.strip() for s in scene["script_clean"].replace("\n", " ").split(".") if s.strip()]
        bullets = [s[:68] + ("…" if len(s) > 68 else "") for s in sents[:3]]

    chapter_para = make_paragraphs_xml([chapter], font_pt=14, color_hex="F6E0B0", bold=True)
    title_para = make_paragraphs_xml([title], font_pt=34, color_hex="F8FAFC", bold=True)
    body_para = make_paragraphs_xml(bullets, font_pt=22, color_hex="E2E8F0", bullet=True)

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg>
      <p:bgPr>
        <a:solidFill><a:srgbClr val="0F172A"/></a:solidFill>
        <a:effectLst/>
      </p:bgPr>
    </p:bg>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="2" name="ChapterPill"/>
          <p:cNvSpPr txBox="1"/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="838200" y="533400"/><a:ext cx="10515600" cy="457200"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{chapter_para}</p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="3" name="Title"/>
          <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>
          <p:nvPr><p:ph type="title"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="838200" y="1066800"/><a:ext cx="10515600" cy="1143000"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{title_para}</p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="4" name="Body"/>
          <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>
          <p:nvPr><p:ph idx="1"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="838200" y="2438400"/><a:ext cx="10515600" cy="3657600"/></a:xfrm>
          <a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom>
          <a:solidFill><a:srgbClr val="1E293B"/></a:solidFill>
        </p:spPr>
        <p:txBody>
          <a:bodyPr wrap="square" lIns="365760" tIns="320040" rIns="365760" bIns="320040"/>
          <a:lstStyle/>
          {body_para}
        </p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def build_notes_slide_xml(script_clean: str) -> str:
    """Pure spoken narration inside Speaker Notes so Google Vids reads clean voiceover."""
    lines = script_clean.split("\n") if script_clean else [""]
    paras = make_paragraphs_xml(lines, font_pt=12, color_hex="000000")
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
         xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
         xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="2" name="Slide Image Placeholder 1"/>
          <p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr>
          <p:nvPr><p:ph type="sldImg"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr/>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="3" name="Notes Placeholder 2"/>
          <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>
          <p:nvPr><p:ph type="body" idx="1"/></p:nvPr>
        </p:nvSpPr>
        <p:spPr/>
        <p:txBody>
          <a:bodyPr/>
          <a:lstStyle/>
          {paras}
        </p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:notes>
"""


THEME_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="VidsCreatorTheme">
  <a:themeElements>
    <a:clrScheme name="VidsCreator">
      <a:dk1><a:srgbClr val="0F172A"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="1E293B"/></a:dk2>
      <a:lt2><a:srgbClr val="F1F5F9"/></a:lt2>
      <a:accent1><a:srgbClr val="D9B26C"/></a:accent1>
      <a:accent2><a:srgbClr val="38BDF8"/></a:accent2>
      <a:accent3><a:srgbClr val="34D399"/></a:accent3>
      <a:accent4><a:srgbClr val="FBBF24"/></a:accent4>
      <a:accent5><a:srgbClr val="F87171"/></a:accent5>
      <a:accent6><a:srgbClr val="A78BFA"/></a:accent6>
      <a:hlink><a:srgbClr val="38BDF8"/></a:hlink>
      <a:folHlink><a:srgbClr val="818CF8"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="VidsCreatorFonts">
      <a:majorFont><a:latin typeface="Arial"/><a:ea typeface="Pretendard"/><a:cs typeface="Arial"/></a:majorFont>
      <a:minorFont><a:latin typeface="Arial"/><a:ea typeface="Pretendard"/><a:cs typeface="Arial"/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="VidsCreatorFmt">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>
"""

SLIDE_MASTER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>
"""

SLIDE_LAYOUT_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
             type="TitleAndContent" preserve="1">
  <p:cSld name="Title and Content">
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>
"""

NOTES_MASTER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:notesMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
               xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
               xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
</p:notesMaster>
"""


def write_pptx_for_part(
    scenes: List[Tuple[int, Dict[str, Any]]],
    out_pptx: Path,
    images_dir: Optional[Path] = None,
    clean_keyframes: bool = True,
) -> int:
    """Write a 16:9 PPTX with optional embedded full-bleed images & Speaker Notes. Returns embedded image count."""
    n = len(scenes)
    media_files: List[Tuple[str, bytes]] = []
    slide_images: Dict[int, str] = {}
    used_exts = set()

    for slide_i, (global_idx, sc) in enumerate(scenes, start=1):
        img_path = resolve_scene_image(sc, global_idx, images_dir)
        if img_path and img_path.exists():
            ext = img_path.suffix.lower().lstrip(".")
            if ext == "jpeg":
                ext = "jpg"
            used_exts.add(ext)
            media_name = f"image{slide_i}.{ext}"
            media_files.append((media_name, img_path.read_bytes()))
            slide_images[slide_i] = media_name

    content_defaults = [
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
    ]
    if "jpg" in used_exts:
        content_defaults.append('<Default Extension="jpg" ContentType="image/jpeg"/>')
    if "png" in used_exts:
        content_defaults.append('<Default Extension="png" ContentType="image/png"/>')

    content_overrides = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/notesMasters/notesMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.theme+xml"/>',
    ]
    pres_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="notesMasters/notesMaster1.xml"/>',
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
    ]
    sld_ids = []

    for i in range(1, n + 1):
        rid = f"rId{i + 3}"
        sld_id = 255 + i
        content_overrides.append(
            f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        content_overrides.append(
            f'<Override PartName="/ppt/notesSlides/notesSlide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
        )
        pres_rels.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        )
        sld_ids.append(f'<p:sldId id="{sld_id}" r:id="{rid}"/>')

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        + "".join(content_defaults)
        + "".join(content_overrides)
        + "</Types>\n"
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>\n"
    )
    pres_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(pres_rels)
        + "</Relationships>\n"
    )
    presentation_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
  <p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>
  <p:sldIdLst>{"".join(sld_ids)}</p:sldIdLst>
  <p:sldSz cx="12192000" cy="6858000"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>
"""
    master_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>\n"
    )
    layout_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>\n"
    )
    notes_master_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>\n"
    )

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_pptx, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels_xml)
        zf.writestr("ppt/theme/theme1.xml", THEME_XML)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", SLIDE_MASTER_XML)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels_xml)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", SLIDE_LAYOUT_XML)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels_xml)
        zf.writestr("ppt/notesMasters/notesMaster1.xml", NOTES_MASTER_XML)
        zf.writestr("ppt/notesMasters/_rels/notesMaster1.xml.rels", notes_master_rels_xml)

        for media_name, blob in media_files:
            zf.writestr(f"ppt/media/{media_name}", blob)

        for i, (_, sc) in enumerate(scenes, start=1):
            vtype = str(sc.get("visual_type", "slide")).lower()
            media_name = slide_images.get(i)
            slide_rels = [
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>',
                f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{i}.xml"/>',
            ]
            if media_name:
                slide_rels.append(
                    f'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{media_name}"/>'
                )
                if clean_keyframes and vtype in I2V_TYPES:
                    sld_xml = build_clean_keyframe_slide_xml("rId3", sc.get("title", f"Scene {i}"))
                else:
                    sld_xml = build_cinema_overlay_slide_xml(sc, "rId3")
            else:
                sld_xml = build_deck_slide_xml(sc)

            zf.writestr(f"ppt/slides/slide{i}.xml", sld_xml)
            zf.writestr(
                f"ppt/slides/_rels/slide{i}.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join(slide_rels)
                + "</Relationships>\n",
            )
            zf.writestr(
                f"ppt/notesSlides/notesSlide{i}.xml",
                build_notes_slide_xml(sc.get("script_clean", "")),
            )
            zf.writestr(
                f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="../notesMasters/notesMaster1.xml"/>'
                f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{i}.xml"/>'
                "</Relationships>\n",
            )
    return len(media_files)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate 16:9 .pptx decks (with optional embedded keyframe images + Speaker Notes) for Google Slides -> Vids."
    )
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=Path("vids_production_pack"),
        help="Production pack directory containing normalized_storyboard.json.",
    )
    parser.add_argument(
        "--images-dir",
        type=Path,
        help="Optional directory with 16:9 keyframe visuals (scene_01.jpg..scene_NN.jpg) to embed full-bleed into slides.",
    )
    parser.add_argument(
        "--overlay-all",
        action="store_true",
        help="Put title/bullet overlay on AI clip scenes too (default keeps ai_clip/veo_i2v slides pure full-bleed for Vids Veo Image-to-Video).",
    )
    parser.add_argument(
        "--max-slides-per-deck",
        type=int,
        default=45,
        help="Max slides per .pptx deck to respect Google Vids 45-slide AI import cap (45 default).",
    )
    args = parser.parse_args()

    norm_path = args.pack_dir / "normalized_storyboard.json"
    if not norm_path.exists():
        print(f"Error: {norm_path} not found. Run scripts/plan_budget.py first.", file=sys.stderr)
        return 1

    data = json.loads(norm_path.read_text(encoding="utf-8"))
    parts = data.get("parts", [])
    if not parts:
        print("Error: No parts found in normalized_storyboard.json.", file=sys.stderr)
        return 1

    cap = max(1, args.max_slides_per_deck)
    global_counter = 0
    for p in parts:
        idx = p["part_number"]
        indexed_scenes: List[Tuple[int, Dict[str, Any]]] = []
        for sc in p.get("scenes", []):
            global_counter += 1
            indexed_scenes.append((global_counter, sc))

        if len(indexed_scenes) <= cap:
            out_pptx = args.pack_dir / f"part_{idx:02d}_slides.pptx"
            img_cnt = write_pptx_for_part(
                indexed_scenes, out_pptx, args.images_dir, clean_keyframes=not args.overlay_all
            )
            print(
                f"Created {out_pptx} ({len(indexed_scenes)} slides, {img_cnt} full-bleed images + Speaker Notes, <= {cap} cap OK)"
            )
        else:
            chunks = [indexed_scenes[i : i + cap] for i in range(0, len(indexed_scenes), cap)]
            for c_idx, chunk in enumerate(chunks):
                suffix = chr(ord("a") + c_idx)
                out_pptx = args.pack_dir / f"part_{idx:02d}{suffix}_slides.pptx"
                img_cnt = write_pptx_for_part(
                    chunk, out_pptx, args.images_dir, clean_keyframes=not args.overlay_all
                )
                print(
                    f"Created {out_pptx} ({len(chunk)} slides, {img_cnt} full-bleed images + Speaker Notes, sub-chunk {c_idx + 1}/{len(chunks)})"
                )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
