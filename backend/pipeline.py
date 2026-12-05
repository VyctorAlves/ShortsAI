import gc
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from . import ranking

FFMPEG = os.getenv('SHORTSAI_FFMPEG', 'ffmpeg')
FFPROBE = os.getenv('SHORTSAI_FFPROBE', 'ffprobe')
WHISPER = os.getenv('SHORTSAI_WHISPER', 'base')


def run(args, cwd=None):
    result = subprocess.run([str(x) for x in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(f'{Path(str(args[0])).name}: {result.stderr[-1800:]}')
    return result.stdout


def check_tools():
    for tool in (FFMPEG, FFPROBE):
        if not shutil.which(tool):
            raise RuntimeError(f'{tool} não encontrado. Instale o FFmpeg e abra um novo terminal.')


def probe(source):
    data = json.loads(run([FFPROBE, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', source]))
    kinds = {s.get('codec_type') for s in data['streams']}
    if not {'video', 'audio'} <= kinds:
        raise RuntimeError('O arquivo precisa conter vídeo e áudio.')
    duration = float(data['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError('Duração inválida.')
    return duration


def transcribe(source, work, duration, language, update):
    from faster_whisper import WhisperModel
    audio = work / 'audio.wav'
    run([FFMPEG, '-nostdin', '-y', '-v', 'error', '-i', source, '-vn', '-ac', '1', '-ar', '16000', audio])
    model = None
    try:
        model = WhisperModel(WHISPER, device='cpu', compute_type='int8', cpu_threads=min(6, os.cpu_count() or 4), download_root=str(work.parent.parent / 'models'))
        segments, _ = model.transcribe(str(audio), language=None if language == 'auto' else language, word_timestamps=True, vad_filter=False, beam_size=5)
        result = []
        for s in segments:
            if s.text.strip():
                result.append({'id': len(result), 'start': s.start, 'end': s.end, 'text': s.text.strip(), 'words': [{'start': w.start, 'end': w.end, 'text': w.word.strip()} for w in (s.words or []) if w.start is not None and w.end is not None and w.word.strip()]})
            update(10 + min(40, int(s.end / duration * 40)), 'Transcrevendo áudio')
        # The same extracted PCM audio is used to measure RMS per segment.
        # A relative energy signal is not a detector of emotion or laughter.
        import wave
        import array
        with wave.open(str(audio), 'rb') as wav:
            rate=wav.getframerate()
            for segment in result:
                a=max(0,min(wav.getnframes(),int(segment['start']*rate)))
                b=max(a,min(wav.getnframes(),int(segment['end']*rate)))
                wav.setpos(a)
                samples=array.array('h',wav.readframes(b-a))
                if samples:
                    segment['energy']=math.sqrt(sum(x*x for x in samples)/len(samples))/32768
        return result
    finally:
        del model
        gc.collect()
        audio.unlink(missing_ok=True)


def chunks(segments, seconds=240, overlap=45):
    i = 0
    while i < len(segments):
        j = i + 1
        while j < len(segments) and segments[j]['start'] - segments[i]['start'] < seconds:
            j += 1
        yield segments[i:j]
        if j == len(segments):
            break
        k = j - 1
        while k > i and segments[k]['start'] > segments[j-1]['end'] - overlap:
            k -= 1
        i = max(i+1, k)


def validate_candidates(raw, segments, minimum, maximum, count):
    ids = {s['id']:s for s in segments}
    valid = []
    for c in raw:
        if not isinstance(c, dict): continue
        try:
            a, b = c['first'], c['last']
            if type(a) is not int or type(b) is not int or a not in ids or b not in ids or b < a: continue
            start, end = ids[a]['start'], ids[b]['end']
            if not minimum <= end-start <= maximum: continue
            score = int(c['score'])
            tags = c.get('hashtags', [])
            if not isinstance(tags, list): tags = []
            valid.append({'first':a,'last':b,'start':start,'end':end,'score':max(0,min(100,score)), 'title':str(c['title'])[:100], 'reason':str(c['reason'])[:600], 'hashtags':[re.sub(r'[^\w]', '', t)[:40] for t in tags[:8] if isinstance(t,str) and re.sub(r'[^\w]','',t)]})
        except (KeyError, ValueError, TypeError, OverflowError): continue
    selected = []
    for c in sorted(valid, key=lambda x:x['score'], reverse=True):
        if all(max(0,min(c['end'], s['end'])-max(c['start'], s['start'])) < .2 * min(c['end']-c['start'],s['end']-s['start']) for s in selected):
            selected.append(c)
        if len(selected) >= count: break
    return selected


def ass_time(value):
    n = max(0, round(value*100))
    return f'{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}'


def escape_ass(text):
    return str(text).replace('\\','／').replace('{','（').replace('}','）').replace('\n',' ').replace('\r',' ')


def make_ass(path, segments, clip):
    start, end = clip['start'], clip['end']
    head = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,68,&H00FFFFFF,&H0000E8FF,&H00101010,&H70000000,-1,0,0,0,100,100,0,0,1,5,2,2,95,95,420,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    events=[]
    def add(a,b,txt):
        a,b=max(start,a)-start,min(end,b)-start
        if b-a>=.01 and ass_time(a)!=ass_time(b): events.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},Default,,0,0,0,,{txt}')
    for seg in segments:
        if seg['end'] <= start or seg['start'] >= end: continue
        words = seg['words']
        if not words:
            add(seg['start'],seg['end'],escape_ass(seg['text']))
            continue
        for i in range(0,len(words),4):
            group=words[i:i+4]
            for j,w in enumerate(group):
                pieces=[(r'{\c&H00E8FF&}'+escape_ass(x['text'])+r'{\r}') if k==j else escape_ass(x['text']) for k,x in enumerate(group)]
                stop = min(w['end']+.12,group[j+1]['start']) if j+1<len(group) else w['end']
                add(w['start'],stop,' '.join(pieces))
    path.write_text(head+'\n'.join(events)+'\n',encoding='utf-8-sig')


def render(source, work, clip, index, mode, captions=True):
    name=f'short-{index:02}.mp4'
    ass=f'short-{index:02}.ass'
    if mode=='crop':
        vf='scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2,crop=1080:1920,setsar=1'
    else:
        vf='scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1'
    if captions: vf+=f',ass={ass}'
    run([FFMPEG,'-nostdin','-y','-v','error','-ss',f"{clip['start']:.3f}",'-i',source,'-t',f"{clip['end']-clip['start']:.3f}",'-map','0:v:0','-map','0:a:0','-vf',vf,'-c:v','libx264','-threads','4','-preset','veryfast','-crf','22','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',name],cwd=work)
    return name

def process(source, work, config, update):
    check_tools()
    duration = probe(source)
    update(5, 'Preparando áudio')

    cache = work / 'transcript.json'
    segments = []

    if cache.exists():
        segments = json.loads(cache.read_text(encoding='utf-8'))

    if not segments:
        segments = transcribe(
            source, work, duration, config['language'], update
        )

        if segments:
            cache.write_text(
                json.dumps(segments, ensure_ascii=False),
                encoding='utf-8'
            )

    if not segments:
        raise RuntimeError('Nenhuma fala reconhecida.')

    segments = ranking.split_long_segments(
        segments, config['maximum']
    )

    update(51, 'Selecionando cortes com algoritmo local')

    raw = ranking.candidates(
        segments,
        config['minimum'],
        config['maximum'],
        config['count'],
        update
    )

    clips = validate_candidates(
        raw,
        segments,
        config['minimum'],
        config['maximum'],
        config['count']
    )

    if not clips:
        raise RuntimeError(
            'Nenhum corte encontrado. Tente alterar a duração.'
        )

    for i, c in enumerate(clips, 1):
        update(
            72 + int((i - 1) / len(clips) * 27),
            f'Renderizando {i}/{len(clips)}'
        )

        make_ass(work / f'short-{i:02}.ass', segments, c)

        c['file'] = render(
            source, work, c, i,
            config['mode'], config['captions']
        )

        c['duration'] = round(c['end'] - c['start'], 1)

    return clips
