"""Read-only public YouTube sources. All network targets are fixed."""
import os, sys, re, json, urllib.request, urllib.parse, datetime as dt
from pathlib import Path
ROOT=Path.home()/'.chestnut-go-viral'
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'.deps'))
KEY=os.getenv('YOUTUBE_API_KEY')
UTC=dt.timezone.utc

def channel_id(value):
    value=value.rstrip('/').removesuffix('/videos')
    value=re.sub(r'^https://(?:www\.)?youtube\.com/(?:channel/)?','',value)
    if not re.fullmatch(r'UC[\w-]{22}|@[\w.-]{1,100}',value):
        raise ValueError('需要 @频道名 或 UC 频道 ID')
    return value

def video_id(value):
    if value.startswith('https://'):
        u=urllib.parse.urlparse(value)
        if u.hostname in ('www.youtube.com','youtube.com','m.youtube.com'):
            value=urllib.parse.parse_qs(u.query).get('v',[''])[0]
        elif u.hostname=='youtu.be': value=u.path.strip('/')
    if not re.fullmatch('[a-zA-Z0-9_-]{11}',value): raise ValueError('需要 YouTube 视频 ID 或链接')
    return value

def api(method,**params):
    from urllib.error import HTTPError
    url='https://www.googleapis.com/youtube/v3/'+method+'?'+urllib.parse.urlencode(params)
    try:
        import certifi,ssl
        with urllib.request.urlopen(urllib.request.Request(url,headers={'X-Goog-Api-Key':KEY}),
                context=ssl.create_default_context(cafile=certifi.where()),timeout=18) as r:
            return json.load(r)['items']
    except HTTPError as e: raise RuntimeError(f'YouTube {method} HTTP {e.code}') from None

def official(ids):
    if not ids: return []
    rows=[]
    for v in api('videos',part='snippet,statistics,contentDetails,liveStreamingDetails',id=','.join(ids)):
        s=v['snippet']
        if 'liveStreamingDetails' in v or s['liveBroadcastContent']!='none': continue
        d=sum(int(n)*{'D':86400,'H':3600,'M':60,'S':1}[u] for n,u in re.findall(r'(\d+)([DHMS])',v['contentDetails']['duration']))
        st=v['statistics']
        rows.append(dict(id=v['id'],title=s['title'],channel=s['channelId'],author=s['channelTitle'],
            duration=d,date=s['publishedAt'][:10],description=s['description'],source='youtube-api',
            **{k:int(st[k]) for k in ('viewCount','likeCount','commentCount') if k in st}))
    return rows

def public(target,n,detail=False,comments=False):
    import yt_dlp
    opts=dict(quiet=True,no_warnings=True,skip_download=True,extract_flat=not detail,
        playlistend=n,socket_timeout=12,retries=0,extractor_retries=0,cachedir=False,
        getcomments=comments,extractor_args={'youtubetab':{'approximate_date':['true']},
        'youtube':{'max_comments':[str(n)]}})
    with yt_dlp.YoutubeDL(opts) as client:
        data=client.extract_info(target,download=False)
    if detail: return data
    rows=[]
    for v in data.get('entries',[]):
        if not v or v.get('live_status') in ('is_live','is_upcoming','was_live','post_live'):continue
        ts=v.get('timestamp')
        cid=v.get('channel_id') or data.get('channel_id') or v.get('uploader_id')
        rows.append(dict(id=video_id(v['id']),title=v.get('title') or '',channel=cid,
            author=v.get('channel') or data.get('channel'),duration=v.get('duration'),
            date=dt.datetime.fromtimestamp(ts,UTC).date().isoformat() if ts else None,
            viewCount=v.get('view_count'),source='youtube-public-approx'))
    if '/videos' in target:
        for i,row in enumerate(rows):
            row['position']=i
            row['subscribers']=data.get('channel_follower_count')
    return rows

def fetch(kind,q,n,region=None):
    if kind=='channel': q=channel_id(q)
    if kind in ('video','comments','transcript'):
        q=video_id(q)
        if kind=='video' and KEY:return official([q])
        if kind=='comments' and KEY:
            return [x['snippet']['topLevelComment']['snippet']['textDisplay'] for x in
                api('commentThreads',part='snippet',videoId=q,maxResults=n,textFormat='plainText',order='relevance')]
        v=public('https://www.youtube.com/watch?v='+q,n,True,kind=='comments')
        if kind=='comments':return [x['text'] for x in v.get('comments') or []][:n]
        if kind=='transcript':return captions(v)
        return [dict(id=q,title=v['title'],channel=v.get('channel_id'),author=v.get('channel'),
            duration=v.get('duration'),date=v.get('upload_date') and dt.datetime.strptime(v['upload_date'],'%Y%m%d').date().isoformat(),
            subscribers=v.get('channel_follower_count'),description=v.get('description'),viewCount=v.get('view_count'),likeCount=v.get('like_count'),
            commentCount=v.get('comment_count'),source='youtube-public',live=v.get('live_status'))]
    if not KEY:
        if region: raise ValueError('地区筛选需要 YOUTUBE_API_KEY')
        if kind=='search':return public(f'ytsearch{n}:'+q,n)
        return public('https://www.youtube.com/'+('' if q.startswith('@') else 'channel/')+q+'/videos',n)
    if kind=='search':
        return official([x['id']['videoId'] for x in api('search',part='snippet',type='video',q=q,
            maxResults=n,**({'regionCode':region} if region else {}))])
    c=api('channels',part='contentDetails,statistics',**{'forHandle' if q.startswith('@') else 'id':q})[0]
    playlist=c['contentDetails']['relatedPlaylists']['uploads']
    rows=official([x['contentDetails']['videoId'] for x in api('playlistItems',part='contentDetails',playlistId=playlist,maxResults=n)])
    for row in rows:row['subscribers']=c['statistics'].get('subscriberCount')
    return rows

def captions(v):
    for field in ('subtitles','automatic_captions'):
        tracks=v.get(field) or {}
        for lang in dict.fromkeys([v.get('language'),'en-orig','zh-Hans','zh','en',*tracks]):
            if not lang or lang=='live_chat':continue
            for item in tracks.get(lang,[]):
                if item.get('ext')!='json3':continue
                u=urllib.parse.urlparse(item['url'])
                if u.scheme!='https' or u.hostname not in ('www.youtube.com','youtube.com'):continue
                import ssl,certifi
                with urllib.request.urlopen(item['url'],context=ssl.create_default_context(cafile=certifi.where()),timeout=20) as r:
                    events=json.load(r)['events']
                lines=[[x['tStartMs']/1000,''.join(y.get('utf8','') for y in x['segs']).strip()] for x in events if x.get('segs')]
                if lines:return dict(type=field,language=lang,lines=lines)
    raise ValueError('未取得字幕，可提供有权使用的字幕文件')
