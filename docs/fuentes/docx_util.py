import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
TEAL=RGBColor(0x0F,0x76,0x6E); INK=RGBColor(0x1F,0x29,0x37); GREY=RGBColor(0x6B,0x72,0x80)
def nuevo(base_pt=10.5):
    d=Document()
    s=d.sections[0]; s.page_height=Cm(29.7); s.page_width=Cm(21); s.left_margin=s.right_margin=Cm(2.2); s.top_margin=Cm(2); s.bottom_margin=Cm(2)
    st=d.styles['Normal']; st.font.name='Calibri'; st.font.size=Pt(base_pt); st.element.rPr.rFonts.set(qn('w:eastAsia'),'Calibri')
    st.paragraph_format.space_after=Pt(4); st.paragraph_format.line_spacing=1.08
    for lvl,sz in ((1,15),(2,12.5),(3,11)):
        h=d.styles[f'Heading {lvl}']; h.font.name='Calibri'; h.font.size=Pt(sz); h.font.bold=True; h.font.color.rgb=TEAL if lvl<3 else INK
        h.element.rPr.rFonts.set(qn('w:asciiTheme'),'') if False else None
        rf=h.element.rPr.rFonts; rf.set(qn('w:ascii'),'Calibri'); rf.set(qn('w:hAnsi'),'Calibri')
        for a in ('w:asciiTheme','w:hAnsiTheme','w:eastAsiaTheme','w:cstheme'):
            if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
        h.paragraph_format.space_before=Pt(10 if lvl==1 else 7); h.paragraph_format.space_after=Pt(3)
    for nm in ('List Bullet','List Number'):
        d.styles[nm].font.size=Pt(base_pt); d.styles[nm].paragraph_format.space_after=Pt(2)
    # pie con número de página
    p=s.footer.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run(); f1=OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'),'begin'); it=OxmlElement('w:instrText'); it.text='PAGE'; f2=OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'),'end')
    r._r.append(f1); r._r.append(it); r._r.append(f2); r.font.size=Pt(9); r.font.color.rgb=GREY
    return d
def runs(p,txt,size=None,color=None):
    # **negrita**, *cursiva*, `código`
    for part in re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)',txt):
        if not part: continue
        if part.startswith('**'): r=p.add_run(part[2:-2]); r.bold=True
        elif part.startswith('`'): r=p.add_run(part[1:-1]); r.font.name='Consolas'; r.font.size=Pt((size or 10.5)-1)
        elif part.startswith('*'): r=p.add_run(part[1:-1]); r.italic=True
        else: r=p.add_run(part)
        if size and not part.startswith('`'): r.font.size=Pt(size)
        if color: r.font.color.rgb=color
    return p
def P(d,txt,**k):
    p=d.add_paragraph(); runs(p,txt,**k); return p
def B(d,txt,num=False):
    p=d.add_paragraph(style='List Number' if num else 'List Bullet'); runs(p,txt); return p
def H(d,txt,l=1): return d.add_heading(txt,l)
def sombrear(cell,hexc):
    tcPr=cell._tc.get_or_add_tcPr(); sh=OxmlElement('w:shd'); sh.set(qn('w:val'),'clear'); sh.set(qn('w:color'),'auto'); sh.set(qn('w:fill'),hexc); tcPr.append(sh)
def T(d,filas,anchos=None,size=9,cab=True):
    t=d.add_table(rows=len(filas),cols=len(filas[0])); t.style='Table Grid'; t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for i,f in enumerate(filas):
        for j,v in enumerate(f):
            c=t.cell(i,j); c.text=''; p=c.paragraphs[0]; p.paragraph_format.space_after=Pt(0)
            runs(p,str(v),size=size)
            if cab and i==0:
                for r in p.runs: r.bold=True; r.font.color.rgb=RGBColor(0xFF,0xFF,0xFF)
                sombrear(c,'0F766E')
            elif i%2==0: sombrear(c,'F1F5F4')
    if anchos:
        for row in t.rows:
            for j,w in enumerate(anchos): row.cells[j].width=Cm(w)
    d.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def F(d,ruta,ancho_cm,pie):
    d.add_picture(ruta,width=Cm(ancho_cm)); d.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    p=d.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; runs(p,pie,size=9,color=GREY); return p
def nota(d,txt):
    t=d.add_table(rows=1,cols=1); c=t.cell(0,0); sombrear(c,'FFF4EC'); c.text=''; runs(c.paragraphs[0],txt,size=9.5)
    d.add_paragraph().paragraph_format.space_after=Pt(0)
