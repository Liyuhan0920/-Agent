# coding: utf-8
"""Bounded local document text extraction; never execute embedded content."""
import io, sys, zipfile, xml.etree.ElementTree as ET

raw = sys.stdin.buffer.read(5 * 1024 * 1024 + 1)
if not raw or len(raw) > 5 * 1024 * 1024:
    raise ValueError('size')
kind = sys.argv[1]
if kind == '.docx':
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entry = archive.getinfo('word/document.xml')
        if entry.file_size > 4 * 1024 * 1024:
            raise ValueError('expanded size')
        root = ET.fromstring(archive.read(entry))
        text = '\n'.join(''.join(p.itertext()) for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'))
elif kind == '.pdf':
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(raw) as document:
        if len(document) > 20:
            raise ValueError('pages')
        text = '\n'.join(document[i].get_textpage().get_text_range() for i in range(len(document)))
else:
    text = raw.decode('utf-8-sig')
if len(text) > 10000:
    raise ValueError('text too long')
sys.stdout.buffer.write(text.encode('utf-8'))
