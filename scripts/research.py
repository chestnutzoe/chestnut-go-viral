import argparse, collections, datetime as dt, json, re, sqlite3, statistics, os
from source import ROOT,fetch,UTC,channel_id,video_id,KEY

HOME=ROOT
MODES=['trend-scout','creator-deep-dive','niche-analysis','genre-monitor','search','channel','video','comments','transcript','history','report','track','untrack','tracking','run-due']
def database():
    HOME.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(HOME/'research.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, stamp TEXT,mode TEXT, query TEXT, body TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS jobs(name TEXT PRIMARY KEY, settings TEXT, due TEXT)')
    return db

def eligible(rows,lo,hi):
    return list({v['id']:v for v in rows if lo*60<=(v.get('duration') or 0)<=hi*60 and
        v.get('live') not in ('was_live','is_live','is_upcoming','post_live')}.values())

def score(v,history,threshold):
    # Only earlier uploads from the same channel. Never use search hits as baseline.
    pos=next((x.get('position') for x in history if x['id']==v['id']),None)
    prior={x['id']:x for x in history if v.get('channel') and x.get('channel')==v['channel']
        and x['id']!=v['id'] and x.get('viewCount') is not None and
        (x.get('position',-1)>pos if pos is not None else
         (x.get('date') and v.get('date') and x['date']<v['date']))}
    peers=(list(prior.values()) if pos is not None else sorted(prior.values(),key=lambda x:x['date'],reverse=True))[:20]
    out={**v,'url':'https://youtu.be/'+v['id'],'n':len(peers),'multiple':None,'outlier':None,
         'baselineIds':[x['id'] for x in peers]}
    out['baselineOrder']='channel-list' if pos is not None else 'date'
    out['subscribers']=v.get('subscribers') or next((x.get('subscribers') for x in history if x.get('subscribers') is not None),None)
    if v.get('viewCount') and v.get('likeCount') is not None and v.get('commentCount') is not None:
        out['interactionPerView']=(v['likeCount']+v['commentCount'])/v['viewCount']
    if len(peers)>=5 and v.get('viewCount') is not None:
        med=statistics.median(x['viewCount'] for x in peers)
        out['median']=med
        if med>0:
            ratio=v['viewCount']/med
            out.update(multiple=round(ratio,3),outlier=ratio>=threshold)
    return out

def signals(rows):
    counts=collections.defaultdict(set)
    for v in rows:
        if not v['outlier'] or not v.get('channel'): continue
        for word in re.findall(r'#[\w]+|[a-z]{4,}|[\u4e00-\u9fff]{2,}',v['title'].lower()):
            if word not in {'this','that','with','from','your','have','what','about','into','they','will'}:
                counts[word].add(v['channel'])
    return {k:len(v) for k,v in counts.items() if len(v)>1}

def research(mode,q,limit=20,minimum=5,maximum=30,channels=5,threshold=10,region=None,days=0,interval=7,kind='search',max_subs=0):
    if mode not in MODES or not 1<=limit<=50 or not 4<=minimum<maximum<=1440 or not 1<=channels<=15 or threshold<=0 or max_subs<0 or days<0 or interval<1:
        raise ValueError('检查命令及筛选范围')
    if kind not in ('search','video','channel'):raise ValueError('追踪类型错误')
    db=database()
    now=dt.datetime.now(UTC)
    if mode=='history':return db.execute('SELECT id,stamp,mode,query FROM reports ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    if mode=='report':
        item=db.execute('SELECT body FROM reports WHERE id=?',(int(q),)).fetchone()
        if not item:raise ValueError('找不到该报告')
        return json.loads(item[0])
    if mode=='tracking':return db.execute('SELECT * FROM jobs').fetchall()
    if mode=='run-due':
        results={}
        for name,settings,due in db.execute('SELECT * FROM jobs').fetchall():
            if due>now.isoformat():continue
            config=json.loads(settings)
            try:
                data=research(**config)
                if not data['videos']:raise ValueError('无匹配视频')
                results[name]=data['report']
                with db:db.execute('UPDATE jobs SET due=? WHERE name=? AND settings=?',((now+dt.timedelta(days=config['interval'])).isoformat(),name,settings))
            except Exception as e:results[name]=dict(error=str(e)[:300])
        return results
    if not q.strip():raise ValueError('需要关键词、频道或视频')
    filters=dict(limit=limit,minimum=minimum,maximum=maximum,channels=channels,threshold=threshold,region=region,days=days,max_subs=max_subs)
    if mode in ('track','untrack'):
        name=kind+':'+q
        if kind=='video':video_id(q)
        if kind=='channel':channel_id(q)
        with db:
            if mode=='untrack':return dict(removed=db.execute('DELETE FROM jobs WHERE name=?',(name,)).rowcount)
            config=dict(mode={'search':'genre-monitor','video':'video','channel':'creator-deep-dive'}[kind],q=q,interval=interval,**filters)
            db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?)',(name,json.dumps(config),now.isoformat()))
        return dict(saved=name,interval=interval,scheduler='manual run-due')
    if mode in ('transcript','comments'):return fetch(mode,q,limit)
    by_channel=mode in ('channel','creator-deep-dive')
    source='channel' if by_channel else 'video' if mode=='video' else 'search'
    raw=fetch(source,q,50 if mode=='creator-deep-dive' else limit,region)
    items=eligible(raw,minimum,maximum)
    cutoff=(now.date()-dt.timedelta(days=days)).isoformat()
    candidates=[x for x in items if not days or (x.get('date') or '')>=cutoff][:limit]
    pools={}
    errors={}
    if by_channel:
        pools={v['channel']:items for v in candidates}
    elif mode!='search':
        for cid in list(dict.fromkeys(v['channel'] for v in candidates if v.get('channel')))[:channels]:
            try:pools[cid]=eligible(fetch('channel',cid,50),minimum,maximum)
            except Exception as e:errors[cid]=str(e)[:250]
    rows=[score(v,pools.get(v['channel'],[]),threshold) for v in candidates]
    unknown=[]
    excluded=[]
    if max_subs:
        counts={}
        for row in rows:
            cid=row['channel']
            if cid not in counts and len(counts)<channels and cid:
                counts[cid]=row.get('subscribers')
                if counts[cid] is None and not KEY:
                    try:
                        info=fetch('video',row['id'],1)[0]
                        if info['channel']==cid:counts[cid]=info.get('subscribers')
                    except Exception as e:errors['subscribers:'+cid]=str(e)[:250]
            row['subscribers']=counts.get(cid)
            if row['subscribers'] is None:unknown.append(row['url'])
            elif int(row['subscribers'])>=max_subs:excluded.append(row['url'])
        rows=[v for v in rows if v['subscribers'] is not None and int(v['subscribers'])<max_subs]
    rows.sort(key=lambda v:v['multiple'] if v['multiple'] is not None else -1,reverse=True)
    previous=db.execute('SELECT body FROM reports WHERE mode=? AND query=? ORDER BY id DESC LIMIT 1',(mode,q)).fetchone()
    if previous:
        old=json.loads(previous[0])
        if old['filters']==filters and old['backend']==('api' if KEY else 'public-approx'):
            views={v['id']:v.get('viewCount') for v in old['videos']}
            for v in rows:
                if views.get(v['id']) is not None and v.get('viewCount') is not None:
                    v.update(viewDelta=v['viewCount']-views[v['id']],since=old['stamp'])
    result=dict(mode=mode,query=q,stamp=now.isoformat(),backend='api' if KEY else 'public-approx',
        unknownSubscribers=unknown,aboveCap=excluded,filters=filters,scanned=len(raw),videos=rows,errors=errors,sharedTerms=signals(rows),
        creators=collections.Counter(v['channel'] for v in rows if v.get('channel')))
    with db:
        result['report']=db.execute('INSERT INTO reports(stamp,mode,query) VALUES (?,?,?)',(result['stamp'],mode,q)).lastrowid
        db.execute('UPDATE reports SET body=? WHERE id=?',(json.dumps(dict(**result,baselines=pools)),result['report']))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=MODES)
    p.add_argument('q',nargs='?',default='')
    for k,d in dict(limit=20,minimum=5,maximum=30,channels=5,days=0,interval=7).items():
        p.add_argument('--'+k,type=int,default=d)
    p.add_argument('--threshold',type=float,default=10)
    p.add_argument('--max-subs',type=int,default=0)
    p.add_argument('--region')
    p.add_argument('--kind',default='search')
    try:print(json.dumps(research(**vars(p.parse_args())),ensure_ascii=False,indent=2))
    except Exception as e:p.exit(1,str(e)[:500]+'\n')
