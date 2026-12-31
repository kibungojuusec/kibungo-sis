import os
def compress_and_save_upload(f_obj, dest_path, max_pdf_mb=1.5):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    raw = dest_path + '.raw'
    f_obj.save(raw)
    ext = os.path.splitext(dest_path)[1].lower()
    try:
        if ext == '.pdf': _compress_pdf(raw, dest_path, max_pdf_mb)
        elif ext in ('.jpg','.jpeg','.png','.webp'): _compress_img(raw, dest_path)
        else: os.replace(raw, dest_path)
    except Exception:
        if os.path.exists(raw): os.replace(raw, dest_path)
    finally:
        if os.path.exists(raw):
            try: os.remove(raw)
            except Exception: pass
    return dest_path
def _compress_pdf(raw, dst, max_mb):
    try:
        from pypdf import PdfReader, PdfWriter
        rd, wr = PdfReader(raw), PdfWriter()
        for pg in rd.pages: wr.add_page(pg)
        for pg in wr.pages: pg.compress_content_streams()
        with open(dst, 'wb') as f: wr.write(f)
    except Exception:
        os.replace(raw, dst); return
    if os.path.getsize(dst) > max_mb * 1048576:
        txt = _extract_txt(dst)
        if len(txt.strip()) > 200: _txt_to_pdf(txt, dst)
def _extract_txt(p):
    out = []
    for mod in ('pypdf','pdfplumber'):
        try:
            if mod == 'pypdf':
                from pypdf import PdfReader
                out = [f"--- PAGE {i+1} ---\n{(pg.extract_text() or '').strip()}" for i,pg in enumerate(PdfReader(p).pages) if (pg.extract_text() or '').strip()]
            else:
                import pdfplumber
                with pdfplumber.open(p) as pdf: out = [f"--- PAGE {i+1} ---\n{(pg.extract_text() or '').strip()}" for i,pg in enumerate(pdf.pages) if (pg.extract_text() or '').strip()]
            if out: break
        except Exception: pass
    return '\n\n'.join(out)
def _txt_to_pdf(txt, dst):
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        c = canvas.Canvas(dst, pagesize=A4); y = 800; c.setFont('Helvetica', 9)
        for line in txt.splitlines():
            for seg in [line[i:i+95] for i in range(0, max(1,len(line)), 95)]:
                if y < 40: c.showPage(); c.setFont('Helvetica', 9); y = 800
                c.drawString(36, y, seg); y -= 12
        c.save()
    except Exception: pass
def _compress_img(raw, dst):
    from PIL import Image
    im = Image.open(raw).convert('RGB'); im.thumbnail((1024, 1024)); im.save(dst, format='JPEG', quality=75, optimize=True)
