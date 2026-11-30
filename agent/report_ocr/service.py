"""Loopback-only report OCR. No external model API and no medical diagnosis."""
import io
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image, ImageOps
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from rapidocr import ModelType, OCRVersion, RapidOCR
from .metrics import metrics_from_lines

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / '.test-tools' / 'report-ocr-models'
TOKEN_FILE = ROOT / '.test-tools' / 'report-ocr-token'
MODEL = 'PP-OCRv5 mobile / RapidOCR 3.10.0 / ONNX CPU'
engine = RapidOCR(params={
    'Global.model_root_dir': str(MODEL_DIR),
    'Global.log_level': 'warning',
    'Det.ocr_version': OCRVersion.PPOCRV5,
    'Det.model_type': ModelType.MOBILE,
    'Rec.ocr_version': OCRVersion.PPOCRV5,
    'Rec.model_type': ModelType.MOBILE,
    'EngineConfig.onnxruntime.intra_op_num_threads': 4,
    'EngineConfig.onnxruntime.inter_op_num_threads': 1,
})
gate = threading.Lock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
ready = False
Image.MAX_IMAGE_PIXELS = 20_000_000


def recognize(image, page):
    image = ImageOps.exif_transpose(image).convert('RGB')
    if image.width * image.height > 20_000_000:
        raise ValueError('图片像素过大')
    image.thumbnail((2000, 2400))
    result = engine(np.asarray(image))
    if result.txts is None:
        return []
    cells = []
    for box, text, score in zip(result.boxes, result.txts, result.scores):
        cells.append({'text': str(text), 'confidence': round(float(score), 4),
                      'x': float(np.min(box[:, 0])), 'y': float(np.mean(box[:, 1])),
                      'height': max(1., float(np.max(box[:, 1]) - np.min(box[:, 1])))})
    rows = []
    for cell in sorted(cells, key=lambda c: (c['y'], c['x'])):
        target = next((r for r in rows if abs(r[0]['y']-cell['y']) < max(r[0]['height'], cell['height'])*.65), None)
        if target is None:
            rows.append([cell])
        else:
            target.append(cell)
    return [{'page': page, 'text': ' '.join(c['text'] for c in sorted(row, key=lambda c:c['x'])),
             'confidence': min(c['confidence'] for c in row)} for row in rows]


def parse_bytes(data, mime):
    start = time.monotonic()
    lines = []
    pages = 1
    if mime == 'application/pdf':
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(data) as doc:
            pages = len(doc)
            if pages < 1:
                raise ValueError('PDF 没有可读取的页面')
            for i in range(pages):
                page = doc[i]
                if page.get_width()*page.get_height() > 10_000_000:
                    raise ValueError('PDF 页面过大')
                bitmap = page.render(scale=min(2., 2000/max(page.get_width(),page.get_height())))
                lines.extend(recognize(bitmap.to_pil(), i+1))
                bitmap.close()
                page.close()
    else:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ('PNG', 'JPEG'):
                raise ValueError('图片格式无效')
            lines = recognize(image, 1)
    if not lines:
        raise ValueError('未识别到文字，请上传更清晰的报告')
    if sum(len(line['text']) for line in lines) > 50000:
        raise ValueError('报告文字过多，请拆分文件')
    metrics = metrics_from_lines(lines)
    return {'version': 1, 'parserVersion': 3, 'model': MODEL, 'pages': pages, 'lines': lines,
            'metrics': metrics, 'elapsedMs': round((time.monotonic()-start)*1000),
            'summary': {'recognizedLines': len(lines), 'metrics': len(metrics),
                        'outsideReference': sum(m['flag'] in ('HIGH','LOW') for m in metrics)},
            'verification': 'document_extracted_unverified'}


@app.get('/health')
def health():
    return {'ready': ready, 'model': MODEL, 'localOnly': True}


@app.post('/parse')
async def parse(file: UploadFile = File(...), x_medicare_token: Optional[str] = Header(None)):
    token = TOKEN_FILE.read_text().strip() if TOKEN_FILE.exists() else ''
    if not token or not secrets.compare_digest(token, x_medicare_token or ''):
        raise HTTPException(403, 'Forbidden')
    if not ready:
        raise HTTPException(503, '模型尚未就绪')
    if not gate.acquire(blocking=False):
        raise HTTPException(429, '正在处理另一份报告，请稍后重试')
    try:
        data = await file.read(5*1024*1024+1)
        if not 0 < len(data) <= 5*1024*1024 or file.content_type not in ('image/png','image/jpeg','application/pdf'):
            raise HTTPException(400, '仅支持 5 MB 内 PDF、PNG、JPEG')
        # The small local MVP serializes inference. No upload data is logged.
        return parse_bytes(data, file.content_type)
    except HTTPException:
        raise
    except (ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, str(exc))
    except Exception:
        raise HTTPException(422, '文件无法解析，请检查内容或更换图片')
    finally:
        gate.release()
        await file.close()


def warm():
    global ready
    from PIL import ImageDraw, ImageFont
    image = Image.new('RGB', (900, 430), 'white')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 30)
    for i, text in enumerate(['虚构测试报告', '项目   结果   单位   参考范围', '白细胞  12.3  10^9/L  3.5-9.5', '葡萄糖  5.2  mmol/L  3.9-6.1']):
        draw.text((35, 35+i*85), text, fill='black', font=font)
    fixture = ROOT / 'docs' / 'test-fixtures' / 'synthetic-report-ocr.png'
    fixture.parent.mkdir(parents=True, exist_ok=True)
    image.save(fixture)
    recognize(image, 1)
    ready = True


@app.on_event('startup')
def startup():
    warm()


if __name__ == '__main__':
    warm()
    print('OCR warm-up ready; models cached locally')
