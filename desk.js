'use strict'
const pages={finance:'财报与事件',market:'行情',screen:'选股',research:'研究',test:'回测',journal:'简报与记录'}
function route(){
 const hash=location.hash.slice(1)
 const key=({quotes:'market',study:'research',records:'journal'})[hash]||hash
 const p=Object.hasOwn(pages,key)?key:'market'
 document.body.dataset.page=p
 for(const a of $('tabs').children)a.toggleAttribute('aria-current',a.hash==='#'+(hash||'quotes'))
 $('pageTitle').textContent=pages[p]
 if(p!=='screen')paused=true
 $('journal').hidden=p!=='journal';$('workspace').hidden=p==='journal'
 $('indexTools').hidden=p!=='screen'
 $('graph').hidden=!['market','screen'].includes(p)
 $('fin').hidden=p!=='finance'
 if(chosen&&p==='finance')loadDocs()
 $('lab').hidden=p!=='test'
 $('assistant').hidden=$('reader').hidden=p!=='research'
 if(p==='journal'){settings();archive()}
}
let span=65,end=0,drag=null
function draw(x){
 end=x.bars.length;span=Math.min(65,end);paint()
}
function paint(){
 if(!chosen)return
 const rows=chosen.bars,seq=rows.slice(end-span,end),hi=Math.max(...seq.map(b=>b[2])),lo=Math.min(...seq.map(b=>b[3]))
 const y=v=>18+228*(hi-v)/(hi-lo||1),dx=610/span,X=i=>(i+.5)*dx,maxV=Math.max(1,...seq.map(b=>b[5]))
 let s='<svg viewBox="0 0 710 350" role="img" aria-label="价格和成交量"><defs><clipPath id="priceArea"><rect width="610" height="250"/></clipPath></defs>'
 for(let i=0;i<=4;i++){let v=lo+(hi-lo)*i/4;s+='<path stroke="#263645" d="M0 '+y(v)+'H610"/><text x="618" y="'+(4+y(v))+'" fill="#aabed0" font-size="13">'+fmt(v)+'</text>'}
 seq.forEach(([t,o,h,l,c,v],i)=>{
  const color=c>=o?'#63e9bb':'#ff889c',a=X(i)
  s+='<g stroke="'+color+'"><path d="M'+a+' '+y(h)+'V'+y(l)+'"/><path stroke-width="'+dx*.68+'" d="M'+a+' '+y(o)+'V'+(y(c)+(c===o?.8:0))+'"/><path opacity=".55" stroke-width="'+dx*.7+'" d="M'+a+' 315V'+(315-48*v/maxV)+'"/></g>'
 })
 for(const [n,col] of [[5,'#63e9bb'],[20,'#f6c56b'],[60,'#b9a7fe']]){
  const points=[]
  for(let i=0;i<span;i++){
   const k=end-span+i+1
   if(k<n)continue
   const avg=rows.slice(k-n,k).reduce((a,b)=>a+b[4],0)/n
   points.push(X(i)+','+y(avg))
  }
  s+='<polyline clip-path="url(#priceArea)" points="'+points.join(' ')+'" stroke="'+col+'" fill="none" stroke-width="1.4"/>'
 }
 for(let i=0;i<4;i++){
  const a=new Date(seq[Math.floor((span-1)*i/3)][0]*1000)
  s+='<text x="'+i*172+'" y="339" font-size="13" fill="#aabed0">'+a.toLocaleDateString()+'</text>'
 }
 $('plot').innerHTML=s+'<path id="hair" stroke="#dce7fb" stroke-dasharray="4 4" opacity=".7"/></svg>'
 inspect(span-1)
}
function inspect(i){
 const [t,o,h,l,c,v]=chosen.bars[end-span+i],a=(i+.5)*610/span
 $('ohlc').textContent=day(t)+' · 开 '+fmt(o)+' 高 '+fmt(h)+' 低 '+fmt(l)+' 收 '+fmt(c)+' 量 '+fmt(v)
 $('hair').setAttribute('d','M'+a+' 10V315')
}
function zoom(factor){
 span=Math.max(10,Math.min(chosen.bars.length,Math.round(span*factor)))
 end=Math.max(span,end);paint()
}
$('zoomIn').onclick=()=>zoom(.7);$('zoomOut').onclick=()=>zoom(1.4);$('latest').onclick=()=>draw(chosen)
$('plot').onwheel=e=>{e.preventDefault();zoom(e.deltaY>0?1.18:.85)}
$('plot').onpointerdown=e=>{drag=[e.clientX,end];$('plot').setPointerCapture(e.pointerId)}
$('plot').onlostpointercapture=()=>drag=null
$('plot').onpointermove=e=>{
 if(!chosen)return
 const rect=$('plot').getBoundingClientRect(),step=rect.width*610/710/span
 if(drag){end=Math.max(span,Math.min(chosen.bars.length,drag[1]+Math.round((drag[0]-e.clientX)/step)));paint()}
 inspect(Math.max(0,Math.min(span-1,Math.floor((e.clientX-rect.left)/step))))
}

let batch=0,pool=[],cursor=0,paused=false
function resetIndex(){
 batch++;pool=[];cursor=0;paused=true
 $('more').disabled=$('all').disabled=false;$('pause').disabled=true
 $('progress').textContent='每批 25 只 · 成分表来自 yfiua 社区镜像，可能滞后 · 不覆盖自选池'
}
async function batches(continuous){
 const id=++batch
 ++gen;paused=false;$('pause').disabled=false;$('more').disabled=$('all').disabled=true
 try{
  if(!pool.length){
   $('progress').textContent='读取成分表…'
   const res=await fetch('/members?index='+$('universe').value,{headers:{'X-Local':'yes'}}),v=await res.json()
   if(id!==batch)return
   if(v.error)throw Error(v.error)
   pool=v;data=[];render()
   $('info').textContent='指数扫描 · '+$('universe').selectedOptions[0].text
   $('errors').textContent=''
  }
  do{
   const slice=pool.slice(cursor,cursor+25)
   if(!slice.length)break
   $('progress').textContent='正在读取 '+(cursor+1)+'–'+(cursor+slice.length)+' / '+pool.length
   const rows=await get('scan',slice.join(' '))
   if(id!==batch)return
   data.push(...rows);data.sort((a,b)=>(b.score??-1)-(a.score??-1));cursor+=slice.length
   const bad=data.filter(x=>x.error)
   $('errors').textContent=bad.map(x=>x.symbol+' '+x.error).join(' / ')
   $('progress').textContent='成功 '+(cursor-bad.length)+' · 失败 '+bad.length+' · 未扫描 '+(pool.length-cursor)+' · 成分共 '+pool.length
   render()
   if(rows.some(r=>r.error?.includes('429'))){$('progress').textContent+=' · 遇到限流，已暂停';break}
   if(continuous&&!paused&&cursor<pool.length)await new Promise(resolve=>setTimeout(resolve,1000))
  }while(continuous&&!paused&&cursor<pool.length&&id===batch)
 }catch(e){if(id===batch)$('progress').textContent='扫描中断 · '+e.message}
 finally{if(id===batch){$('more').disabled=$('all').disabled=pool.length>0&&cursor>=pool.length;$('pause').disabled=true}}
}
$('more').onclick=()=>batches(false);$('all').onclick=()=>batches(true);$('pause').onclick=()=>paused=true
$('restore').onclick=$('universe').onchange=run
async function settings(change){
 try{
  if(change){
   const res=await fetch('/settings',{method:'POST',headers:{'X-Local':'yes'},body:JSON.stringify(change)})
   if(!res.ok)throw Error('清单要求 1–30 个有效代码')
  }
  const v=await get('settings','')
  $('enabled').checked=v.enabled;$('poolNote').textContent='简报清单 · '+v.pool.join('  ')
  $('schedule').textContent=v.enabled?'已启用 · 本地服务运行时自动生成':'已暂停自动生成'
 }catch(e){$('schedule').textContent=e.message}
}
$('syncPool').onclick=()=>settings({pool:$('symbols').value.trim().toUpperCase().split(/\s+/)})
$('enabled').onchange=()=>settings({enabled:$('enabled').checked})
function displayRecord(v,id,rating){
 const box=$('saved');box.replaceChildren()
 if(v.type==='research'){
  line(box,'h2',v.request.symbols+' · '+v.request.source+' · '+v.request.period)
  line(box,'small',day(+v.request.asof)+' · '+(v.request.agent==='1'?v.model:'固定工作流'))
  line(box,'p',v.request.question)
  const form=line(box,'div','');form.className='row'
  const status=line(form,'small',rating||'未评价')
  for(const name of ['有帮助','待核实','有错误','未评价']){
   const b=line(form,'button',name)
   b.onclick=async()=>{
    try{
     const response=await fetch('/settings',{method:'POST',headers:{'X-Local':'yes'},body:JSON.stringify({record:id,rating:name})})
     if(!response.ok)throw Error('未保存')
     status.textContent=name;await archive()
    }catch(e){status.textContent=e.message}
   }
  }
  evidence(box,v.result)
  return
 }
 line(box,'h2',v.scheduled?'美股盘前简报':'日线研究快照')
 line(box,'small',v.created+' · 个股按纽约日期，加密按 UTC · 仅标题关键词标签，非全文核实')
 const ok=v.rows.filter(x=>!x.error)
 line(box,'p','已读取 '+ok.length+' / '+v.rows.length+' · 评分靠前且未过期的前五项附新闻')
 for(const x of v.rows){
  const item=line(box,'article','')
  line(item,'h3',x.symbol+(x.error?'':'　'+x.score+' 分'))
  if(x.error){line(item,'p',x.error);continue}
  line(item,'small',x.source+' · '+x.date+(x.old?' · 数据较旧，请核实':''))
  line(item,'p','收盘 '+fmt(x.price)+' · 变动 '+pct(x.change)+' · RSI '+fmt(x.rsi)+' · 量比 '+fmt(x.vol))
  if(x.news===null)line(item,'small','新闻源不可用')
  if(x.news?.length===0)line(item,'small','未找到相关新闻')
  for(const [t,url,d,tags] of x.news||[]){
   const a=line(item,'a',t);a.href=url;a.target='_blank';a.rel='noopener'
   line(item,'small',tags.join(' · ')+' / '+d)
  }
 }
}
async function archive(){
 const box=$('history');box.replaceChildren()
 line(box,'h2','最近记录')
 try{
  const [rows,m]=await Promise.all([get('archive',''),get('metrics','')])
  $('quality').textContent='最近 '+m.runs+' 次研究 · 工具失败 '+m.failed+'/'+m.calls+' · 规划回退 '+m.fallback+' 次 · 已评价 '+m.reviewed+' 次，其中 '+m.useful+' 次有帮助'
  if(!rows.length)line(box,'small','尚未保存研究或简报')
  for(const [id,t,kind,label,rating] of rows){
   const b=line(box,'button',(kind==='brief'?'简报':'研究')+' · '+label+(rating?' · '+rating:''));line(b,'small',day(t))
   b.onclick=async()=>{try{
    const v=await fetch('/archive?id='+id,{headers:{'X-Local':'yes'}}).then(r=>r.json())
    if(v.error)throw Error(v.error)
    displayRecord(v,id,rating)
   }catch(e){$('saved').textContent=e.message}}
  }
 }catch(e){line(box,'small',e.message)}
}
$('make').onclick=async()=>{
 $('make').disabled=true;$('saved').textContent='正在读取联网行情与新闻…'
 try{displayRecord(await get('brief',''));await archive()}
 catch(e){$('saved').textContent=e.message}
 finally{$('make').disabled=false}
}
window.onhashchange=route
route()
run()
