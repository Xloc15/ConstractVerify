import hashlib
import json
import secrets
import time
from io import BytesIO
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from PIL import Image, ImageFilter, ImageStat
import pymupdf
from .models import LoanInfo, Report
from .extraction import extract
from .reporting import build_report

app = FastAPI(title='ConstractVerify MVP')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173','http://127.0.0.1:5173'], allow_methods=['*'], allow_headers=['*'])
SESSIONS: dict[str,dict] = {}
TTL = 1800
MAX_BYTES = 10*1024*1024
MAX_PAGES = 5

def session(token: str) -> dict:
    item = SESSIONS.get(token)
    if not item or time.time()-item['updated'] > TTL:
        SESSIONS.pop(token,None)
        raise HTTPException(404,'Phiên không tồn tại hoặc đã hết hạn.')
    item['updated'] = time.time()
    return item

def image_pages(data: bytes) -> list[bytes]:
    if data.startswith(b'%PDF'):
        try:
            doc = pymupdf.open(stream=data,filetype='pdf')
            if doc.page_count > MAX_PAGES: raise HTTPException(400,'PDF vượt quá 5 trang.')
            return [p.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).tobytes('png') for p in doc]
        except HTTPException: raise
        except Exception as e: raise HTTPException(400,'PDF không hợp lệ.') from e
    try:
        image = Image.open(BytesIO(data))
        image.verify()
        image = Image.open(BytesIO(data))
        if image.width*image.height > 25_000_000: raise HTTPException(400,'Ảnh có quá nhiều pixel.')
        output = BytesIO()
        image.convert('RGB').save(output,format='PNG')
        return [output.getvalue()]
    except HTTPException: raise
    except Exception as e: raise HTTPException(400,'File không phải ảnh/PDF hợp lệ.') from e

def quality(data: bytes) -> list[str]:
    image = Image.open(BytesIO(data)).convert('L')
    small = image.resize((min(image.width,900),min(image.height,900)))
    warnings=[]
    if min(image.size)<800: warnings.append('Ảnh có độ phân giải thấp.')
    if ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES)).var[0]<100: warnings.append('Ảnh có thể bị mờ.')
    near_white = sum(small.histogram()[250:]) / (small.width * small.height)
    if near_white > 0.985: warnings.append('Ảnh có thể bị lóa hoặc quá sáng; hãy kiểm tra lại.')
    return warnings

@app.post('/api/sessions')
def create_session():
    token=secrets.token_urlsafe(32)
    SESSIONS[token]={'pages':[],'loan':None,'version':0,'updated':time.time()}
    return {'token':token,'ttl_seconds':TTL}

@app.post('/api/sessions/{token}/upload')
async def upload(token:str,file:UploadFile=File(...)):
    item=session(token)
    data=await file.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise HTTPException(400,'File vượt quá 10 MB.')
    pages=image_pages(data)
    if len(pages)+len(item['pages'])>MAX_PAGES: raise HTTPException(400,'Tối đa 5 trang.')
    item['pages'].extend(pages)
    return {'pages':[{'number':i+1,'warnings':quality(p)} for i,p in enumerate(item['pages'])]}

@app.get('/api/sessions/{token}/pages/{number}')
def get_page(token:str,number:int):
    pages=session(token)['pages']
    if number<1 or number>len(pages): raise HTTPException(404,'Không có trang.')
    return Response(pages[number-1],media_type='image/png')

@app.post('/api/sessions/{token}/pages/{number}/move')
def move_page(token:str,number:int,direction:str):
    pages=session(token)['pages']
    target=number-2 if direction=='up' else number if direction=='down' else -1
    if number<1 or number>len(pages) or target<0 or target>=len(pages): raise HTTPException(400,'Không thể di chuyển trang.')
    pages[number-1],pages[target]=pages[target],pages[number-1]
    return {'count':len(pages)}

@app.delete('/api/sessions/{token}/pages/{number}')
def delete_page(token:str,number:int):
    pages=session(token)['pages']
    if number<1 or number>len(pages): raise HTTPException(404,'Không có trang.')
    pages.pop(number-1)
    return {'count':len(pages)}

@app.post('/api/sessions/{token}/extract',response_model=LoanInfo)
async def extract_session(token:str):
    item=session(token)
    if not item['pages']: raise HTTPException(400,'Chưa có trang hợp đồng.')
    try: loan=await extract(item['pages'])
    except Exception as e: raise HTTPException(502,str(e)) from e
    if loan.amount_received is not None and loan.principal_stated is not None and loan.amount_received > loan.principal_stated:
        loan.warnings.append('Tiền thực nhận lớn hơn gốc ghi trên hợp đồng; cần xác nhận lại.')
    item['loan']=loan
    item.pop('input_hash',None)
    return loan

@app.put('/api/sessions/{token}/confirm')
def confirm(token:str,loan:LoanInfo):
    item=session(token)
    if item['loan'] is None: raise HTTPException(409,'Cần trích xuất trước.')
    item['loan']=loan
    item['version']+=1
    raw=json.dumps(loan.model_dump(mode='json'),sort_keys=True,ensure_ascii=False)
    digest=hashlib.sha256(raw.encode()).hexdigest()
    item['input_hash']=digest
    return {'version':item['version'],'input_hash':digest}

@app.post('/api/sessions/{token}/report',response_model=Report)
def report(token:str):
    item=session(token)
    if 'input_hash' not in item: raise HTTPException(409,'Cần xác nhận dữ liệu trước.')
    return build_report(item['loan'],item['input_hash'])

@app.delete('/api/sessions/{token}')
def delete_session(token:str):
    SESSIONS.pop(token,None)
    return {'deleted':True}
