#!/usr/bin/env python3
"""
Zero-Dependency 16:9 PowerPoint (.pptx) Generator for Google Slides -> Google Vids.

Reads `normalized_storyboard.json` produced by `plan_budget.py` and builds one
16:9 `.pptx` deck per Vids part (`part_01_slides.pptx`, `part_02_slides.pptx`, ...)
with:
- Clean dark/modern 16:9 slide layouts (chapter header, scene title, key bullets,
  and subtle visual placeholder guide when an AI clip / screen recording will replace it)
- Pre-populated **Speaker Notes** (`<p:ph type="body" idx="1"/>`) containing the
  exact cleaned narration script for every scene!

Workflow in Google Workspace:
1. Upload `part_XX_slides.pptx` to Google Drive & open in Google Slides.
2. Click `File -> Convert to video` (Google Vids).
3. Choose `Replace with speaker notes` & generate AI Voiceovers across `All scenes`.
"""

import argparse
import html
import json
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List


def xml_escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def make_paragraphs_xml(lines: List[str], font_pt: int = 24, color_hex: str = "F8FAFC", bold: bool = False, bullet: bool = False) -> str:
    if not lines:
        return "<a:p><a:endParaRPr lang=\"ko-KR\" sz=\"1800\"/></a:p>"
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
            f"<a:r><a:rPr lang=\"ko-KR\" sz=\"{sz}\"{b_attr} dirty=\"0\">"
            f"<a:solidFill><a:srgbClr val=\"{color_hex}\"/></a:solidFill>"
            f"<a:latin typeface=\"Pretendard\"/><a:ea typeface=\"Pretendard\"/>"
            f"</a:rPr><a:t>{xml_escape(clean_ln)}</a:t></a:r></a:p>"
        )
    return "".join(paras)


def build_slide_xml(scene: Dict[str, Any], index_in_part: int, total_in_part: int) -> str:
    chapter = scene.get("chapter_title", "")
    title = scene.get("title", f"Scene {index_in_part}")
    vtype = scene.get("visual_type", "slide").upper()
    dur = scene.get("duration_sec", 0)

    raw_bullets = scene.get("on_screen_text") or []
    if isinstance(raw_bullets, str):
        bullets = [raw_bullets]
    else:
        bullets = [str(x) for x in raw_bullets if str(x).strip()]

    if not bullets and scene.get("script_clean"):
        # Derive 2-3 concise key phrases from sentences if explicit bullets weren't provided
        sents = [s.strip() for s in scene["script_clean"].replace("\n", " ").split(".") if s.strip()]
        bullets = [s[:68] + ("…" if len(s) > 68 else "") for s in sents[:3]]

    cue_parts = [f"Scene {index_in_part}/{total_in_part}  |  Type: {vtype}  |  Est. {dur:.0f}s"]
    if scene.get("visual_notes"):
        cue_parts.append(f"Visual Cue: {scene['visual_notes']}")
    if scene.get("ai_prompt_resolved"):
        cue_parts.append(f"Veo/Omni Prompt in Speaker Notes / Guide")

    chapter_para = make_paragraphs_xml([chapter], font_pt=14, color_hex="38BDF8", bold=True)
    title_para = make_paragraphs_xml([title], font_pt=34, color_hex="F8FAFC", bold=True)
    body_para = make_paragraphs_xml(bullets, font_pt=22, color_hex="E2E8F0", bullet=True)
    footer_para = make_paragraphs_xml(["  •  ".join(cue_parts[:2])], font_pt=11, color_hex="64748B")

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
          <a:xfrm><a:off x="838200" y="2438400"/><a:ext cx="10515600" cy="3505200"/></a:xfrm>
          <a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom>
          <a:solidFill><a:srgbClr val="1E293B"/></a:solidFill>
        </p:spPr>
        <p:txBody>
          <a:bodyPr wrap="square" lIns="365760" tIns="320040" rIns="365760" bIns="320040"/>
          <a:lstStyle/>
          {body_para}
        </p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="5" name="ProductionCueFooter"/>
          <p:cNvSpPr txBox="1"/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="838200" y="6172200"/><a:ext cx="10515600" cy="381000"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
        <p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{footer_para}</p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def build_notes_slide_xml(script_clean: str) -> str:
    """
    Put ONLY the clean narration script inside Speaker Notes (`ph type="body" idx="1"`)
    so Google Vids 'Replace with speaker notes' reads pure spoken narration without metadata clutter.
    """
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
      <a:accent1><a:srgbClr val="38BDF8"/></a:accent1>
      <a:accent2><a:srgbClr val="818CF8"/></a:accent2>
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
  <p:sldLayoutIdLst>
    <p:sldLayoutId id="2147483649" r:id="rId1"/>
  </p:sldLayoutIdLst>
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


def write_pptx_for_part(part: Dict[str, Any], out_pptx: Path) -> None:
    scenes = part.get("scenes", [])
    n = len(scenes)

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
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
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

        for i, sc in enumerate(scenes, start=1):
            zf.writestr(f"ppt/slides/slide{i}.xml", build_slide_xml(sc, i, n))
            zf.writestr(
                f"ppt/slides/_rels/slide{i}.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{i}.xml"/>'
                "</Relationships>\n",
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate 16:9 .pptx decks with pre-populated Speaker Notes for Google Slides -> Vids import."
    )
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=Path("vids_production_pack"),
        help="Production pack directory containing normalized_storyboard.json.",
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
        print(
            f"Error: {norm_path} not found. Run scripts/plan_budget.py first.",
            file=sys.stderr,
        )
        return 1

    data = json.loads(norm_path.read_text(encoding="utf-8"))
    parts = data.get("parts", [])
    if not parts:
        print("Error: No parts found in normalized_storyboard.json.", file=sys.stderr)
        return 1

    cap = max(1, args.max_slides_per_deck)
    for p in parts:
        idx = p["part_number"]
        scenes = p.get("scenes", [])
        if len(scenes) <= cap:
            out_pptx = args.pack_dir / f"part_{idx:02d}_slides.pptx"
            write_pptx_for_part(p, out_pptx)
            print(f"Created {out_pptx} ({len(scenes)} slides + Speaker Notes, <= {cap} AI Slides cap OK)")
        else:
            chunks = [scenes[i : i + cap] for i in range(0, len(scenes), cap)]
            for c_idx, chunk in enumerate(chunks):
                suffix = chr(ord("a") + c_idx)
                out_pptx = args.pack_dir / f"part_{idx:02d}{suffix}_slides.pptx"
                write_pptx_for_part({**p, "scenes": chunk}, out_pptx)
                print(
                    f"Created {out_pptx} ({len(chunk)} slides + Speaker Notes, sub-chunk {c_idx + 1}/{len(chunks)})"
                )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
