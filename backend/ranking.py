"""Local editorial heuristics. No LLM, network calls or extra dependencies."""
import math
import re
from collections import Counter
from statistics import median

TOKEN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
END = re.compile(r'[.!?…][\s\"”’\')\]]*$')
HOOKS = {'como','por que','porque','imagina','imagine','sabia','segredo','descobri','descobriu','verdade','mentira','incrível','absurdo','problema','erro','atenção','nunca','sempre','aconteceu','surpresa','cuidado','dica','aprendi','why','how','imagine','secret','truth','mistake','never','always','surprise','problem','learned','warning','remember','actually','did you know'}
STORY = {'então','de repente','finalmente','resultado','aconteceu','descobri','percebi','consegui','aprendi','conclusão','por isso','no final','then','suddenly','finally','result','realized','learned','because','therefore','in the end'}
EMOTION = {'risos','risadas','engraçado','engraçada','medo','feliz','triste','impressionante','chocante','inacreditável','surpreendente','incrível','hilarious','funny','laugh','laughter','scared','happy','sad','amazing','shocking','unbelievable'}
FILLERS = {'né','tipo','ahn','aham','uh','um','hum','éé','hmm','like','okay','ok','right'}
CONTINUATION = {'e','mas','porque','então','aí','também','isso','assim','and','but','so','because','also','it','that'}
STOP = set('a o os as um uma uns umas de da do das dos em no na nos nas para por com sem sobre que quem qual quais como quando onde isso isto aquilo eu tu ele ela nós vocês eles elas me te se lhe meu minha seu sua seus suas este esta esse essa estes essas muito mais menos bem mal não sim já só até foi era ser estar está são tem tinha ter vai vou fazer fez faz gente coisa coisas aqui lá hoje agora mesmo mesmo então também porque the a an of to in on at by for with from is are was were be been being it its this that these those i you he she we they me my your his her our their and or but so as if not do does did have has had will would can could should there here what when where which who how just very really like about then than all some any more most one two get got say said says'.split()) | FILLERS | CONTINUATION


def words(text):
    return TOKEN.findall(text.casefold())


def hits(text, tokens, vocabulary):
    return sum(t in vocabulary for t in tokens) + sum(phrase in text for phrase in vocabulary if ' ' in phrase)


def split_long_segments(segments, maximum):
    """Use real word timestamps if one transcript segment exceeds the clip limit."""
    out = []
    for segment in segments:
        timed = segment.get('words') or []
        if segment['end'] - segment['start'] <= maximum or not timed:
            out.append(dict(segment))
            continue
        group = []
        # Split at punctuation after roughly 12 seconds where possible, and
        # always before exceeding the configured maximum.
        target = min(12, maximum * .65)
        for word in timed:
            if group and (word['end']-group[0]['start'] > maximum or
                          (group[-1]['end']-group[0]['start'] >= target and END.search(group[-1]['text']))):
                out.append({**segment, 'start':group[0]['start'], 'end':group[-1]['end'], 'text':' '.join(w['text'] for w in group), 'words':group})
                group = []
            group.append(word)
        if group:
            out.append({**segment, 'start':group[0]['start'], 'end':group[-1]['end'], 'text':' '.join(w['text'] for w in group), 'words':group})
    return [{**s,'id':i} for i,s in enumerate(out)]


def title_for(text):
    text = ' '.join(text.split())
    sentence = re.split(r'(?<=[.!?])\s+', text, maxsplit=1)[0]
    if len(sentence) <= 90:
        return sentence or 'Trecho do vídeo'
    return sentence[:87].rsplit(' ',1)[0] + '…' if ' ' in sentence[:87] else sentence[:87]+'…'


def candidates(segments, minimum, maximum, count, update=lambda *_:None):
    if not segments:
        return []
    features = []
    for s in segments:
        text=s['text'].casefold()
        tokens=words(text)
        features.append((tokens, hits(text,tokens,HOOKS), hits(text,tokens,STORY), hits(text,tokens,EMOTION),sum(t in FILLERS for t in tokens)))
    energies = [s['energy'] for s in segments if isinstance(s.get('energy'),(float,int)) and s['energy']>0]
    typical_energy = median(energies) if energies else None
    global_terms = Counter(t for f in features for t in f[0] if len(t)>=4 and t not in STOP)
    ideal = minimum + (maximum-minimum)*.45
    raw = []
    n = len(segments)
    for i, first in enumerate(segments):
        if i % 50 == 0:
            update(51+int(19*i/n),f'Analisando trechos localmente ({i+1}/{n})')
        tokens=[]; hooks=story=emotion=fillers=0; speech=0.; power=0.; power_time=0.
        last_end=first['start']; best=[]
        opening = features[i][0][:8]
        hook = min(3, hits(first['text'].casefold(),opening,HOOKS))
        question = '?' in first['text'][:180]
        opening_complete = i==0 or bool(END.search(segments[i-1]['text'])) or first['start']-segments[i-1]['end']>=.65
        for j in range(i,n):
            s=segments[j]; duration=s['end']-first['start']
            if duration>maximum: break
            f=features[j]; tokens.extend(f[0]); hooks+=f[1]; story+=f[2]; emotion+=f[3]; fillers+=f[4]
            active=max(0,s['end']-max(last_end,s['start'])); speech+=active; last_end=max(last_end,s['end'])
            if isinstance(s.get('energy'),(float,int)) and s['energy']>0:
                power+=s['energy']*active; power_time+=active
            if duration<minimum or not tokens: continue
            coverage=min(1,speech/duration)
            rate=len(tokens)/duration
            ending=bool(END.search(s['text']))
            next_pause=j==n-1 or segments[j+1]['start']-s['end']>=.65
            score=28 + 12*coverage + 9*max(0,1-abs(rate-2.5)/2.5)
            score+=min(12,hook*4)+(5 if question else 0)+min(5,hooks)
            score+=min(7,story*2)+min(5,emotion*2)
            score+=5 if opening_complete else 0
            score+=7 if ending else (3 if next_pause else -4)
            score+=4*max(0,1-abs(duration-ideal)/max(ideal-minimum,maximum-ideal,1))
            score+=4*len(set(tokens))/len(tokens)
            score-=min(10,fillers/max(1,len(tokens))*50)
            if opening and opening[0] in CONTINUATION and not opening_complete: score-=5
            if rate<.75: score-=10
            energetic=False
            if typical_energy and power_time:
                ratio=(power/power_time)/typical_energy
                score+=max(-3,min(5,4*math.log2(max(.1,ratio))))
                energetic=ratio>=1.4
            score=max(0,min(100,round(score)))
            best.append((score,j,question,hook,story,emotion,ending,coverage,energetic))
        # Keep several alternative end points per beginning; final selection
        # handles overlapping time ranges across the entire video.
        for score,j,question,hook,story,emotion,ending,coverage,energetic in sorted(best,key=lambda x:x[0],reverse=True)[:max(3,min(count,10))]:
            text=' '.join(s['text'] for s in segments[i:j+1])
            terms=Counter(t for t in words(text) if len(t)>=4 and t not in STOP)
            tags=sorted(terms,key=lambda t:(terms[t]/math.sqrt(global_terms[t]),terms[t],t),reverse=True)[:3]
            signals=[]
            if question: signals.append('pergunta na abertura')
            if hook: signals.append('palavras de gancho')
            if story: signals.append('marcadores narrativos')
            if emotion: signals.append('vocabulário emocional')
            if ending: signals.append('final pontuado')
            if coverage>=.85: signals.append('fala contínua')
            if energetic: signals.append('energia sonora acima da mediana')
            raw.append({'first':first['id'],'last':segments[j]['id'],'score':score,'title':title_for(text),'reason':'Heurística local: '+(', '.join(signals) if signals else 'duração e densidade de fala')+'. Não prevê viralização.','hashtags':['shorts']+[t for t in tags if t!='shorts']})
    return raw
