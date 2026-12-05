import shutil
import json
import subprocess
from pathlib import Path
import pytest
from backend import pipeline as p

def fixture_segments():
    return [{'id':i,'start':i*10.,'end':(i+1)*10.,'text':'Teste','words':[]} for i in range(10)]

def test_candidates():
    raw=[{'first':0,'last':2,'score':95,'title':'Título','reason':'Contexto','hashtags':['#teste']},{'first':1,'last':3,'score':90,'title':'Outro','reason':'Contexto','hashtags':[]},{'first':5,'last':7,'score':80,'title':'Segundo','reason':'Contexto','hashtags':[]},{'first':99,'last':100,'score':100,'title':'Inválido','reason':'','hashtags':[]}]
    out=p.validate_candidates(raw,fixture_segments(),20,40,3)
    assert [c['first'] for c in out]==[0,5]
    assert out[0]['hashtags']==['teste']

def test_chunks():
    blocks=list(p.chunks(fixture_segments(),30,15))
    assert blocks[0][0]['id']==0 and blocks[-1][-1]['id']==9
    assert set(s['id'] for b in blocks for s in b)==set(range(10))

def test_ass(tmp_path):
    p.make_ass(tmp_path/'test.ass',[{'start':0,'end':1,'text':'Olá','words':[{'start':0,'end':0.5,'text':'Olá'},{'start':.5,'end':1,'text':'mundo'}]}],{'start':0,'end':1})
    s=(tmp_path/'test.ass').read_text(encoding='utf-8-sig')
    assert 'Dialogue: 0,0:00:00.00,0:00:00.50' in s and 'mundo' in s

@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='FFmpeg ausente')
def test_render(tmp_path):
    source=tmp_path/'original.mp4'
    subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i','color=c=blue:s=320x180:r=12','-f','lavfi','-i','sine=frequency=440','-t','1','-c:v','libx264','-c:a','aac',str(source)],check=True)
    clip={'start':0,'end':1}
    p.make_ass(tmp_path/'short-01.ass',[{'start':0,'end':1,'text':'Teste','words':[]}],clip)
    for i,mode in enumerate(['fit','crop'],1):
        p.make_ass(tmp_path/f'short-{i:02}.ass',[{'start':0,'end':1,'text':'Teste','words':[]}],clip)
        output=p.render(source,tmp_path,clip,i,mode)
        streams=json.loads(p.run(['ffprobe','-v','error','-show_streams','-of','json',tmp_path/output]))['streams']
        assert (streams[0]['width'],streams[0]['height'])==(1080,1920)
        assert streams[1]['codec_type']=='audio'


def test_local_ranking_prefers_hook_and_complete_sentence():
    from backend import ranking
    segments=[
        {'id':0,'start':0.,'end':10.,'text':'tipo né tipo ahn tipo né tipo ahn','words':[]},
        {'id':1,'start':10.,'end':20.,'text':'tipo né tipo ahn tipo né tipo ahn','words':[]},
        {'id':2,'start':30.,'end':40.,'text':'Você sabia como descobri esse segredo? A experiência começou com um problema inesperado.','words':[],'energy':.1},
        {'id':3,'start':40.,'end':50.,'text':'No final, percebi que o resultado era incrível. Aprendi uma lição importante para resolver o problema.','words':[],'energy':.15},
    ]
    raw=ranking.candidates(segments,19,21,2)
    selected=p.validate_candidates(raw,segments,19,21,2)
    assert selected[0]['first']==2
    assert selected[0]['score']>selected[1]['score']
    assert selected[0]['title']=='Você sabia como descobri esse segredo?'
    assert 'shorts' in selected[0]['hashtags']
    assert 'pergunta na abertura' in selected[0]['reason']


def test_long_segment_splits_on_real_word_timestamps():
    from backend import ranking
    segment={'id':7,'start':0.,'end':30.,'text':'palavra '*30,'words':[{'start':float(i),'end':float(i+1),'text':'palavra.' if i%6==5 else 'palavra'} for i in range(30)]}
    parts=ranking.split_long_segments([segment],10)
    assert all(x['end']-x['start']<=10 for x in parts)
    assert [w for x in parts for w in x['words']]==segment['words']
    assert [x['id'] for x in parts]==list(range(len(parts)))
    assert p.validate_candidates(ranking.candidates(parts,5,10,3),parts,5,10,3)


def test_pipeline_without_llm(tmp_path,monkeypatch):
    segments=[{'id':i,'start':i*10.,'end':(i+1)*10.,'text':'Você sabia? Descobri uma história incrível.','words':[]} for i in range(6)]
    (tmp_path/'transcript.json').write_text(json.dumps(segments),encoding='utf-8')
    monkeypatch.setattr(p,'check_tools',lambda:None)
    monkeypatch.setattr(p,'probe',lambda source:60)
    monkeypatch.setattr(p,'render',lambda source,work,clip,index,mode,captions:f'short-{index:02}.mp4')
    clips=p.process(tmp_path/'original.mp4',tmp_path,{'language':'pt','minimum':20,'maximum':30,'count':2,'mode':'fit','captions':True},lambda *_:None)
    assert len(clips)==2
    assert all(20<=c['duration']<=30 for c in clips)
    assert (tmp_path/'short-01.ass').exists()
