'use strict'
let financeVersion=0,docVersion=0
const ft=(box,t)=>line(box,'small',t)
function sourceLink(box,name,url){
 if(!url?.startsWith('https://'))return line(box,'span',name)
 const a=line(box,'a',name+' ↗');a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a
}
async function finAPI(task,options={}){
 const r=await fetch('/finance',{method:'POST',headers:{'X-Local':'yes','Content-Type':'application/json'},body:JSON.stringify({task,symbol:chosen.symbol,...options})})
 if(!r.ok)throw Error(r.status===413?'文件超过 32 MB':'请求失败 '+r.status)
 const v=await r.json()
 if(v.error)throw Error(v.error)
 return v
}
async function loadDocs(selected){
 const id=++docVersion,box=$('docPick')
 box.replaceChildren(new Option('当前标的全部资料',''))
 try{
  const docs=await finAPI('docs')
  if(id!==docVersion)return
  for(const doc of docs)box.add(new Option(doc.title+' · '+doc.size+' 字符',doc.id))
  if(selected)box.value=selected
  $('scope').textContent=docs.length+' 篇资料 · 全文摘要限 3 万字符，长文请按问题检索。'
 }catch(e){if(id===docVersion)$('scope').textContent=e.message}
}
function resetFinance(){
 financeVersion++;docVersion++
 $('results').replaceChildren();$('reply').replaceChildren()
 for(const key of ['fileIn','rawText','docName','docAsk'])$(key).value=''
 $('issuerFeed').hidden=!['NVDA','AMZN'].includes(chosen?.symbol)
 $('filing').hidden=chosen?.symbol.includes('_')
 if(chosen&&document.body.dataset.page==='finance')loadDocs()
}
function factsBox(box,v){
 line(box,'h3',v.entity+' · '+v.source)
 if(v.warning)line(box,'p',v.warning).className='caution'
 const latest=v.rows.map(x=>x.end).sort().at(-1)
 if(Date.now()-Date.parse(latest)>120*86400000)line(box,'p','最新数据截至 '+latest+'，可能滞后，请核对公司公告。').className='caution'
 ft(box,'单位：百万美元，稀释 EPS 用美元，毛利率用百分比。空缺项不补零。')
 const wrap=line(box,'div','');wrap.className='scroll'
 const t=line(wrap,'table','')
 const head=t.createTHead().insertRow()
 for(const label of ['期间结束','营收','净利润','毛利率','EPS'])line(head,'th',label)
 const detail=line(box,'details','');line(detail,'summary','核对字段与申报编号')
 const body=t.createTBody()
 for(const x of v.rows){
  const r=body.insertRow()
  for(const z of [x.period+' '+x.end,...['revenue','profit','margin','eps'].map((k,i)=>x[k]==null?'—':i<2?(x[k]/1e6).toLocaleString('en-US',{maximumFractionDigits:2}):i===2?pct(x[k]):fmt(x[k]))])r.insertCell().textContent=z
  ft(detail,x.end+' · '+Object.values(x.details).map(m=>[m.tag,m.filed,m.accession].filter(Boolean).join(' ')).join(' / '))
 }
 sourceLink(box,'数据来源',v.url)
}
function calendarBox(box,v){
 line(box,'h3','未来 90 天 · 纽约时间')
 ft(box,'查询日 '+v.asof+' · 财报日期仅为第三方预估。未列出日期不代表没有财报。')
 for(const w of v.warnings)line(box,'p',w).className='caution'
 const found=v.events.filter(e=>e[1]==='财报预估').map(e=>e[2].split(' ')[0].replaceAll('.','-'))
 const absent=v.symbols.filter(s=>!s.includes('_')&&!found.includes(s))
 if(absent.length)ft(box,'未匹配财报预估：'+absent.join('、'))
 for(const [date,provider,title,url] of v.events){
  const item=line(box,'article','')
  line(item,'i',date);sourceLink(item,provider,url);line(item,'div',title)
 }
}
function moveBox(box,v){
 line(box,'h3',v.symbol+' · 最近完成日线')
 ft(box,day(v.start)+' — '+day(v.end)+' · 本地时间 · 美股按常规收盘窗口，提前收盘日可能含盘后事件。')
 line(box,'p',v.source+'　'+pct(v.change)+'　量比 '+(v.volume==null?'—':v.volume.toFixed(2)))
 if(v.spread!=null)line(box,'p',v.ref+'　'+pct(v.reference)+'　相差 '+v.spread.toFixed(2)+' 个百分点')
 for(const w of v.warnings)line(box,'p',w).className='caution'
 ft(box,'仅核对近 7 天最多 8 条标题中的同期事件。时间重叠不能证明因果。')
 for(const [t,u,d,tags] of v.events){sourceLink(box,t,u);ft(box,d+' · '+tags.join(' · '))}
 if(!v.events.length)line(box,'p','在有限的标题样本中未匹配到同期消息。')
}
function answerBox(box,v){
 if(v.warning)ft(box,v.warning)
 if(v.answer)line(box,'p',v.answer)
 if(!v.hits.length)line(box,'p','没有匹配段落。请检查资料范围，或改用原文关键词。')
 v.hits.forEach((h,i)=>{
  const d=line(box,'details','');d.open=i===0
  line(d,'summary','['+(i+1)+'] '+h.title+' · 第 '+h.seq+' 段')
  ft(d,h.stamp);line(d,'blockquote',h.body);if(h.uri)sourceLink(d,'打开原文',h.uri)
 })
}
async function perform(btn){
 if(!chosen)return
 const task=btn.dataset.job,top=['calendar','facts','move'].includes(task)
 const box=$(top?'results':'reply'),ver=financeVersion
 if($('mode').value==='demo'&&['calendar','facts','move','feed','filing'].includes(task)){
  box.textContent='当前为演示模式，请切换至联网行情。';return
 }
 const options={doc:$('docPick').value,question:$('docAsk').value.trim()}
 const group=Array.from(document.querySelectorAll('#fin button'))
 group.forEach(b=>b.disabled=true)
 box.textContent='正在处理 '+chosen.symbol+' …'
 try{
  if(task==='calendar')options.pool=($('symbols').value.toUpperCase().trim().split(/\s+/)).slice(0,30)
  if(['ask','search'].includes(task)&&!options.question)throw Error('请填写资料问题')
  if(task==='digest'&&!options.doc)throw Error('请先选择一篇资料')
  if(task==='import'){
   const f=$('fileIn').files[0]
   if(f&&f.size>31000000)throw Error('文件超过 31 MB')
   options.title=$('docName').value.trim()||f?.name
   options.text=f?await f.text():$('rawText').value
   options.html=!!f&&/\.html?$/i.test(f.name)
   if(!options.title||!options.text.trim())throw Error('请提供资料名称和正文')
  }
  if(ver!==financeVersion)return
  const v=await finAPI(task,options)
  if(ver!==financeVersion)return
  box.replaceChildren()
  if(task==='calendar')calendarBox(box,v)
  if(task==='move')moveBox(box,v)
  if(task==='facts'||v.rows)factsBox(box,v)
  if(['feed','filing','import','facts'].includes(task)){
   ft(box,'本地资料已更新。');await loadDocs(task==='feed'?v[0]:v.id)
   if(task==='import'&&ver===financeVersion)for(const k of ['fileIn','docName','rawText'])$(k).value=''
  }
  if(task==='ask'||task==='search')answerBox(box,v)
  if(task==='digest'){
   sourceLink(box,v.title,v.uri);ft(box,'已处理收录正文 '+v.size+' 字符 · '+v.count+' 段 · 本地模型摘要，请核对原文。')
   line(box,'p',v.summary)
   if(v.count>1)v.parts.forEach((p,i)=>{const d=line(box,'details','');line(d,'summary','第 '+(i+1)+' 段摘要');line(d,'p',p)})
  }
 }catch(e){if(ver===financeVersion)box.textContent=e.message}
 finally{group.forEach(b=>b.disabled=false)}
}
for(const btn of document.querySelectorAll('#fin button'))btn.onclick=()=>perform(btn)
