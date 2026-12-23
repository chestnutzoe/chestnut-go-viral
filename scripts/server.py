"""Local newline-delimited MCP stdio transport. No remote listener."""
import sys,json
from research import research,MODES
DESCRIPTIONS=['主题异常视频及跨频道标题词','单频道往期基线与异常作品','细分领域频道与视频对照','与上次同条件报告比较',
'搜索视频和频道，不补取历史','列出频道视频','单条视频与同频道比较','公开热门评论','公开时间码字幕',
'列出本地报告','按编号读取含对照样本的报告','保存或修改本地监测条件，不启动定时器','停止指定监测，保留报告','查看监测列表','手动执行到期监测']
def schema(mode,description):
    props={'q':dict(type='string',description='关键词、@频道、视频 ID 或报告编号')}
    if mode in ('history','tracking','run-due'):props={}
    required=list(props)
    if mode not in ('tracking','run-due','report','transcript','untrack'):
        props['limit']=dict(type='integer',minimum=1,maximum=50)
    if mode in ('track','untrack'):props['kind']=dict(type='string',enum=['search','video','channel'])
    if mode=='track':props['interval']=dict(type='integer',minimum=1,description='监测间隔天数')
    if mode in MODES[:7]+['track']:
        for k in ('minimum','maximum','channels','days','max_subs'):props[k]=dict(type='integer')
        props['threshold']=dict(type='number')
        props['region']=dict(type='string')
    return dict(name=mode,description=description,inputSchema=dict(type='object',properties=props,required=required,additionalProperties=False))
TOOLS={m:schema(m,d) for m,d in zip(MODES,DESCRIPTIONS)}
def reply(req):
    method=req.get('method')
    if 'id' not in req:return
    base=dict(jsonrpc='2.0',id=req['id'])
    p=req.get('params',{})
    if method=='initialize':
        ver=p.get('protocolVersion')
        result=dict(protocolVersion=ver if ver in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25'] else '2025-06-18',
            capabilities={'tools':{}},serverInfo=dict(name='chestnut-go-viral',version='0.1.0'))
    elif method=='ping':result={}
    elif method=='tools/list':result={'tools':list(TOOLS.values())}
    elif method=='tools/call':
        try:
            m=p['name']
            args={'q':'',**p.get('arguments',{})}
            if set(args)-{'q'}-TOOLS[m]['inputSchema']['properties'].keys():raise ValueError('未知参数')
            data=research(m,**args)
            result=dict(content=[dict(type='text',text=json.dumps(data,ensure_ascii=False))])
        except Exception as e:result=dict(isError=True,content=[dict(type='text',text=str(e)[:400])])
    else:return dict(**base,error=dict(code=-32601,message='Method not found'))
    return dict(**base,result=result)
if __name__=='__main__':
    for line in sys.stdin:
        try:r=reply(json.loads(line))
        except Exception:r=dict(jsonrpc='2.0',id=None,error=dict(code=-32600,message='Invalid request'))
        if r is not None:print(json.dumps(r,ensure_ascii=False),flush=True)
