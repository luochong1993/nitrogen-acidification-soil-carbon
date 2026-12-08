#!/usr/bin/env python3
"""Structural Word/math/table/figure checks; not a substitute for Word PDF visual proof."""
from pathlib import Path
from lxml import etree as E
import zipfile,json,re,hashlib,pypandoc
ROOT=Path('/workspace/soil_microbe'); OUT=ROOT/'out/v24'
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'; M='http://schemas.openxmlformats.org/officeDocument/2006/math';NS={'w':W,'m':M}
report={}; problems=[]
for kind in ['MainText','SI']:
    p=ROOT/f'manuscript/NAcid_TwoPathways_{kind}_v24.docx'
    with zipfile.ZipFile(p) as z:
        r=E.fromstring(z.read('word/document.xml')); settings=E.fromstring(z.read('word/settings.xml'))
    paras=r.findall('.//w:p',NS); maths=r.findall('.//m:oMath',NS)
    displays={}
    for para in paras:
        if para.find('m:oMath',NS) is not None:
            n=re.search(r'\((\d+)\)$',''.join(para.itertext()).strip())
            if n: displays[int(n[1])]=para.find('m:oMath',NS)
    # Only plain w:t text can expose raw source; m:t contains rendered math text.
    raw='\n'.join((x.text or '') for x in r.findall('.//w:t',NS))
    forbidden=[r'\\(?:overline|mathrm|phi|tau|sum|begin|widehat)',r'φ_(?:ramp|step)',r'β_mid',r'phi_(?:ramp|step)',r'N_(?:loss|net)',r'mean_k',r'\$','Durnast','pHCa','pHH2O','Al3+','CaCl2','14C-CUE','18O-CUE','<<<OMML','&=','equation 12']
    bad=[pat for pat in forbidden if (re.search(pat,raw) if pat.startswith(('\\','r')) or pat.startswith('φ_') or pat.startswith('β_') or pat.startswith('phi_') or pat.startswith('N_') else pat in raw)]
    # Broad raw code character sweep, ignoring no intentional source file paths (none need exclusion here).
    extra=[t for t in raw.splitlines() if '\\' in t or '$' in t]
    if bad or extra: problems.append({kind:{'raw_notation':bad,'extra':extra}})
    om=set(displays)
    if kind=='MainText' and om!=set(range(1,17)): problems.append('display numbering not 1..16')
    details={}
    for n,math in displays.items():
        chars=math.xpath('.//m:naryPr/m:chr/@m:val',namespaces=NS)
        details[n]={'nary':chars,'fractions':len(math.findall('.//m:f',NS)),'delimiter_chars':math.xpath('.//m:dPr/m:begChr/@m:val',namespaces=NS)}
    if kind=='MainText':
        for n in [2,5,6,10,16]:
            assert '∑' in details[n]['nary'],(n,details[n])
        assert '∫' in details[12]['nary']
        for n in [3,12]: assert '{' in details[n]['delimiter_chars']
        for n in [13,15]: assert details[n]['fractions']>0
    # Inline definitions have fractions, sums, and overbars; true tau-set braces are math delimiters/text.
    inline=[math for math in maths if all(math is not x for x in displays.values())]
    tau_sets=[math for math in inline if '20,50,100' in ''.join(math.itertext())]
    for math in tau_sets:
        txt=''.join(math.itertext()); assert '{' in txt and '}' in txt,txt
    tbls=r.findall('.//w:tbl',NS)
    report[kind]={'numbered_displays':len(displays),'inline_math':len(maths)-len(displays),'tau_sets_in_OMML':len(tau_sets),'table_count':len(tbls),'table_inline_math':[len(t.findall('.//m:oMath',NS)) for t in tbls],'equation_structures':details,'raw_notation_flags':bad,'line_number_sections':len(r.findall('.//w:lnNumType',NS)),'page_size':[dict(x.attrib) for x in r.findall('.//w:pgSz',NS)],'inline_overbars':len(r.findall('.//m:bar',NS))}
    # Round-trip via pandoc independently recovers native equations, not screenshot text.
    pypandoc.convert_file(str(p),'markdown',outputfile=str(OUT/f'{kind}_pandoc_readback.md'))
    if kind=='SI':
        assert len(tbls)==4
        # No exposed plain isotopes/pH/cations in table cells; actual math sSup/sSub required.
        t4=tbls[3]
        report[kind]['S4_subscript_nodes']=len(t4.findall('.//m:sSub',NS))
        report[kind]['S4_superscript_nodes']=len(t4.findall('.//m:sSup',NS))
        assert report[kind]['S4_subscript_nodes']>=5
        assert report[kind]['S4_superscript_nodes']>=5
# No old Word/figure modification later than launch-turn edits; record immutable audit evidence.
manifest={}
for glob in ['manuscript/*_v22.docx','manuscript/*_v23.docx','figs/v22/Fig*.*','figs/v23/Fig*.*']:
    for p in ROOT.glob(glob):
        if p.is_file(): manifest[str(p.relative_to(ROOT))]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'mtime_ns':p.stat().st_mtime_ns}
(OUT/'preserved_v22_v23_manifest.json').write_text(json.dumps(manifest,indent=2))
report['problems']=problems
report['proof_limit']='Structural XML and Pandoc checks only. Microsoft Word and the PNAS-generated PDF require visual proof, especially equations 2,3,5,6,10,12,13,15,16 and inline/table math. No submission or upload performed.'
(OUT/'word_math_qa_v24.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
meta=ROOT/'manuscript/word_build_meta_v24.json';d=json.loads(meta.read_text());d['structural_math_qa']=report;d['word_count_method']='Whitespace count, numbered display equations excluded and each inline math object counted as one token; not a typeset page estimate.';d['source_v24_figures']='New pH-stratified diagnostic is Fig. S8; former necromass Fig. S8 is Fig. S9, preserving first-citation order.';meta.write_text(json.dumps(d,indent=2,ensure_ascii=False))
print(json.dumps({k:v for k,v in report.items() if k not in ['MainText','SI']},ensure_ascii=False));print('MAIN',report['MainText']);print('SI',report['SI'])
assert not problems,problems
