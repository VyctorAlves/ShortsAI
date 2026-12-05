"""Importação local de vídeos com obtenção autorizada."""
import importlib.util
import re
import shutil
import subprocess
import sys
from urllib.parse import urlparse, parse_qs
from fastapi import HTTPException
from . import pipeline


def canonical_url(value):
    try:
        u=urlparse(value)
        if u.scheme not in ('http','https') or u.username or u.password or u.port is not None:
            raise ValueError()
        host=u.hostname
        if host=='youtu.be':
            video_id=u.path.strip('/')
        elif host in ('youtube.com','www.youtube.com','m.youtube.com'):
            if u.path=='/watch':
                video_id=parse_qs(u.query).get('v',[''])[0]
            elif re.fullmatch(r'/(shorts|live)/[^/]+/?',u.path):
                video_id=u.path.strip('/').split('/')[1]
            else:
                raise ValueError()
        else:
            raise ValueError()
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}',video_id):
            raise ValueError()
        return 'https://www.youtube.com/watch?v='+video_id
    except (ValueError,TypeError):
        raise HTTPException(400,'Informe um link de um vídeo individual do YouTube.')


def available():
    return importlib.util.find_spec('yt_dlp') is not None


def download(url,work):
    pipeline.check_tools()
    args=[sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--no-progress',
          '--no-simulate','--no-warnings','--retries','8','--fragment-retries','8',
          '--socket-timeout','30','--max-filesize','2G',
          '-f','bv*[height<=720]+ba/b[height<=720]', '--merge-output-format','mkv',
          '--ffmpeg-location',str(shutil.which(pipeline.FFMPEG)),
          '-o','imported.%(ext)s','--print','after_move:filepath']
    if shutil.which('node'):
        args.extend(['--js-runtimes','node'])
    args.extend(['--',canonical_url(url)])
    result=subprocess.run(args,cwd=work,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        raise RuntimeError('Não foi possível importar o vídeo. '+result.stderr[-1400:])
    candidates=[p for p in work.glob('imported.*') if p.suffix.lower() in ('.mp4','.mkv','.webm','.mov','.m4v') and p.is_file() and p.stat().st_size]
    if len(candidates)!=1:
        raise RuntimeError('Importação não produziu um vídeo válido. Verifique o link, conexão e limite de tamanho.')
    return candidates[0].resolve()
