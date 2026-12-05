import json
import os
import re
import shutil
import sqlite3
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from . import pipeline, youtube_import

ROOT = Path(__file__).resolve().parent.parent
STORAGE = Path(os.getenv('SHORTSAI_STORAGE', str(ROOT/'storage'))).expanduser().resolve()
JOBS = STORAGE/'jobs'
JOBS.mkdir(parents=True, exist_ok=True)
DB=STORAGE/'shorts.db'
app=FastAPI(title='ShortsAI')
worker=ThreadPoolExecutor(max_workers=1)

def db():
    return sqlite3.connect(DB,timeout=30)

with db() as c:
    c.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
    for id_,raw in c.execute('SELECT id,data FROM jobs').fetchall():
        data=json.loads(raw)
        if data['status'] in ('running','queued'):
            data.update(status='error',message='Processamento interrompido pelo encerramento do servidor.')
            c.execute('UPDATE jobs SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),id_))

def save(job):
    with db() as c:
        c.execute('INSERT OR REPLACE INTO jobs VALUES (?,?)',(job['id'],json.dumps(job,ensure_ascii=False)))

def get(id_):
    if not re.fullmatch('[a-f0-9]{32}',id_): raise HTTPException(404,'Projeto não encontrado')
    with db() as c: row=c.execute('SELECT data FROM jobs WHERE id=?',(id_,)).fetchone()
    if not row: raise HTTPException(404,'Projeto não encontrado')
    return json.loads(row[0])

@app.middleware('http')
async def restrict_local(request: Request, call_next):
    from starlette.responses import JSONResponse
    if request.headers.get('host','').split(':')[0] not in ('localhost','127.0.0.1','testserver'):
        return JSONResponse({'detail':'Acesso somente local.'},status_code=403)
    origin=request.headers.get('origin')
    if origin and urlparse(origin).hostname not in ('localhost','127.0.0.1','testserver'):
        return JSONResponse({'detail':'Origem não permitida.'},status_code=403)
    return await call_next(request)

@app.get('/api/health')
def health():
    from importlib.util import find_spec
    return {'ffmpeg':bool(shutil.which(pipeline.FFMPEG) and shutil.which(pipeline.FFPROBE)), 'whisper':find_spec('faster_whisper') is not None, 'model_name':pipeline.WHISPER, 'selection':'heuristic'}

@app.get('/api/jobs')
def list_jobs():
    with db() as c: return [json.loads(r[0]) for r in c.execute('SELECT data FROM jobs ORDER BY rowid DESC')]

@app.get('/api/jobs/{id_}')
def status(id_): return get(id_)

@app.post('/api/jobs',status_code=202)
def new_job(video:UploadFile | None=File(None), youtube:str=Form(''), count:int=Form(3), minimum:int=Form(20), maximum:int=Form(60), language:str=Form('auto'), mode:str=Form('fit'), captions:bool=Form(True), authorized:bool=Form(False)):
    if not authorized: raise HTTPException(400,'Confirme que possui direito de uso do vídeo.')
    if not (1<=count<=10 and 10<=minimum<=maximum<=180 and language in ('auto','pt','en') and mode in ('crop','fit')): raise HTTPException(400,'Configuração inválida.')
    youtube=youtube.strip()
    has_file=bool(video and video.filename)
    if youtube:
        youtube=youtube_import.canonical_url(youtube)
    if not has_file and not youtube:
        raise HTTPException(400,'Cole um link do YouTube ou selecione um arquivo.')
    if not has_file and not youtube_import.available():
        raise HTTPException(503,'Importador não instalado. Instale yt-dlp no ambiente virtual do ShortsAI.')
    id_=uuid.uuid4().hex
    work=JOBS/id_; work.mkdir()
    source=None
    if has_file:
        ext=Path(video.filename or '').suffix.lower()
        if ext not in ('.mp4','.mkv','.mov','.webm','.m4v'):
            shutil.rmtree(work,ignore_errors=True)
            video.file.close()
            raise HTTPException(400,'Formato de arquivo não aceito.')
        source=work/('original'+ext)
        try:
            total=0
            with source.open('wb') as f:
                while chunk:=video.file.read(1024*1024):
                    total+=len(chunk)
                    if total>8*1024**3: raise HTTPException(413,'Limite de 8 GiB por arquivo.')
                    f.write(chunk)
            if not total: raise HTTPException(400,'Arquivo vazio.')
        except Exception:
            shutil.rmtree(work,ignore_errors=True)
            raise
        finally: video.file.close()
    job={'id':id_,'name':Path(video.filename).name if has_file else youtube,'youtube':youtube,'status':'queued','progress':0,'message':'Aguardando fila','clips':[]}
    save(job)
    config={'count':count,'minimum':minimum,'maximum':maximum,'language':language,'mode':mode,'captions':captions}
    def execute():
        def update(progress,message):
            job.update(status='running',progress=progress,message=message); save(job)
        try:
            local_source=source
            if local_source is None:
                update(1,'Importando vídeo do YouTube (até 720p)')
                local_source=youtube_import.download(youtube,work)
            update(4,'Verificando vídeo')
            clips=pipeline.process(local_source,work,config,update)
            if source is None:
                local_source.unlink(missing_ok=True)
            job.update(status='done',progress=100,message=f'{len(clips)} corte(s) gerado(s).',clips=clips)
        except Exception as e:
            job.update(status='error',message=str(e)[:2000])
        save(job)
    worker.submit(execute)
    return job

@app.get('/api/jobs/{id_}/video/{filename}')
def video_file(id_,filename,download:bool=False):
    job=get(id_)
    if not any(c['file']==filename for c in job['clips']): raise HTTPException(404,'Short não encontrado')
    path=JOBS/id_/filename
    if not path.is_file(): raise HTTPException(404,'Arquivo ausente')
    return FileResponse(path,media_type='video/mp4',filename=filename if download else None)

@app.delete('/api/jobs/{id_}')
def delete_job(id_):
    job=get(id_)
    if job['status'] in ('queued','running'): raise HTTPException(409,'Aguarde o fim do processamento.')
    shutil.rmtree(JOBS/id_,ignore_errors=False)
    with db() as c: c.execute('DELETE FROM jobs WHERE id=?',(id_,))
    return {'ok':True}

app.mount('/',StaticFiles(directory=ROOT/'backend'/'static',html=True),name='static')
