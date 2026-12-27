import {walker} from './walk.js'
const $ = id=>document.getElementById(id)
const el = (tag, text) => {const n=document.createElement(tag); n.textContent=text; return n}
let token='', project, result, saved=null, tool='distance', draft=[], walk, dirty=false, busy=false
const names={distance:'Distance', area:'Area', grade:'Grade', swale:'Swale', plant:'Plant', zone:'Zone', sector:'Sector', drip:'Drip line'}
const settings={
  grade:[['radius','Radius m',5],['delta','Raise / lower m',.5]],
  swale:[['width','Channel width m',4],['depth','Depth m',.45],['bank','Bank height m',.1]],
  drip:[['spacing','Spacing m',.5],['rate','Emitter L/h',2]],
  zone:[['number','Zone 0–5',1]],
  sector:[['bearing','Bearing °',225],['spread','Spread °',45],['radius','Radius m',20]]
}
const messages={401:'Invalid or disabled access key.',409:'Revision conflict or storage limit. Reopen the project or save a copy.',413:'Project exceeds 512 KiB.',422:'Check the grid, coordinates, parameters and output requirements.',429:'Usage limit reached or fewer than 8 seconds available.',503:'Both workers are busy. Retry shortly.',504:'Compute time limit reached.'}
function status(text, error=false){$('status').textContent=text;$('status').classList.toggle('error',error)}
function action(fn){
  return async e=>{
    if(busy)return
    busy=true
    document.querySelectorAll('button').forEach(b=>b.disabled=true)
    try{await fn(e)}
    catch(err){status(err.message,true);if($('connect').open)$('loginError').textContent=err.message}
    finally{busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false)}
  }
}
async function request(path,method='GET',data,revision){
  const headers={Authorization:'Bearer '+token}
  if(data)headers['Content-Type']='application/json'
  if(revision)headers['If-Match']='"'+revision+'"'
  const r=await fetch('/api/'+path,{method,headers,body:data?JSON.stringify(data):undefined,redirect:'error'})
  if(!r.ok){
    const error=Error(messages[r.status] || 'Server request failed ('+r.status+').')
    error.code=r.status
    throw error
  }
  return r
}
async function sync(){
  const d=await (await request('projects')).json()
  $('usage').textContent=d.period+' · '+(d.used_ms/1000).toFixed(1)+' / '+d.quota_ms/1000+' s'
  $('list').replaceChildren()
  for(const p of d.projects){
    const row=el('div',''), load=el('button',p.title), del=el('button','Delete')
    row.className='entry'
    load.onclick=action(async()=>{
      if(!discard())return
      const response=await request('projects/'+p.id)
      await openSite(await response.json(),{id:p.id,version:Number(response.headers.get('etag').replaceAll('"',''))})
    })
    del.onclick=action(async()=>{
      if(!confirm('Permanently delete “'+p.title+'” from this server?'))return
      await request('projects/'+p.id,'DELETE',null,p.version)
      if(saved?.id===p.id){saved=null;dirty=true}
      await sync()
    })
    const get=el('button','JSON')
    get.onclick=action(async()=>{
      const file=await (await request('projects/'+p.id)).blob()
      download(file,'json')
    })
    row.append(load,get,del);$('list').append(row)
  }
}
const map=$('map'), c=map.getContext('2d')
const palettes={
  z:['#477974','#759c78','#afc58a','#d8d596','#e8d1a1','#eee4cc'],
  slope:['#ebeed1','#e5c37a','#c36745','#813b35'],flow:['#edf0d9','#8bb9ae','#387c98','#0c4065'],
  sun:['#3d595d','#80a792','#e6d477','#ffedab'],change:['#266c92','#efe9d8','#c96738'],
  aspect:['#458591','#b8ce84','#e7bc67','#ba7260','#458591'],basin:['#598958','#cccfa6','#78a5a5','#d8b679']
}
function paint(){
  if(!result)return
  const {z,grid:g,objects,contours}=result, h=z.length,w=z[0].length, mode=$('layer').value
  const a=result[mode], vals=a.flat(), unit={z:' m',slope:'°',aspect:'°',sun:'',change:' m',flow:' m²',basin:''}[mode]
  const max=Math.max(...vals),min=Math.min(...vals), bound=Math.max(Math.abs(min),Math.abs(max),.01)
  const lo=mode==='change'?-bound:mode==='aspect'?0:min, hi=mode==='change'?bound:mode==='aspect'?360:max
  map.width=Math.max(2,Math.round(1440*Math.min(1,(w-1)/(h-1))))
  map.height=Math.max(2,Math.round(map.width*(h-1)/(w-1)))
  const scale=map.width/(w-1)/g.step
  const pt=([x,y])=>[(x-g.west)*scale,(g.north-y)*scale]
  const key=$('key').getContext('2d'), colors=palettes[mode], grad=key.createLinearGradient(0,0,140,0)
  colors.forEach((v,i)=>grad.addColorStop(i/(colors.length-1),v))
  key.fillStyle=grad;key.fillRect(0,0,140,8)
  const lut=key.getImageData(0,0,140,1).data
  const base=document.createElement('canvas');base.width=w;base.height=h
  const ctx=base.getContext('2d'), image=ctx.createImageData(w,h)
  vals.forEach((v,i)=>{
    let t=(v-lo)/(hi-lo||1)
    if(mode==='flow')t=Math.log1p(v/g.step**2)/Math.log1p(hi/g.step**2)
    if(mode==='basin')t=(v*.61803399)%1
    const x=i%w,y=Math.floor(i/w)
    const shade=mode==='z'?1+.22*Math.tanh((z[y][Math.min(w-1,x+1)]-z[y][Math.max(0,x-1)]+z[Math.min(h-1,y+1)][x]-z[Math.max(0,y-1)][x])/g.step):1
    for(let j=0;j<3;j++)image.data[4*i+j]=lut[4*Math.round(Math.max(0,Math.min(1,t))*139)+j]*shade
    image.data[4*i+3]=255
  })
  ctx.putImageData(image,0,0)
  const px=map.width/(w-1),py=map.height/(h-1)
  c.imageSmoothingEnabled=true
  c.drawImage(base,-px/2,-py/2,w*px,h*py)
  function path(points,stroke,width,fill){
    c.beginPath()
    points.forEach(p=>c.lineTo(...pt(p)))
    if(fill){c.closePath();c.fillStyle=fill;c.fill()}
    c.lineWidth=width;c.strokeStyle=stroke;c.stroke()
  }
  c.lineJoin='round'
  if(+$('interval').value)for(const [level,points] of contours){
    const major=Math.abs(level/project.interval%5)<.001
    path(points,major?'#263e39b8':'#38493572',major?2.3:1.35)
    if(points.length>22){
      const [x,y]=pt(points[Math.floor(points.length*.6)])
      c.font='bold 19px system-ui';c.fillStyle='#183e35';c.strokeStyle='#fffef9bf';c.lineWidth=5
      const t=+level.toFixed(2)+' m';c.strokeText(t,x,y);c.fillText(t,x,y)
    }
  }
  for(const o of objects){
    const p=o.points,k=o.kind
    if(k==='grade')continue
    if(k==='plant'){
      const [x,y]=pt(p[0]),r=o.radius*scale
      c.beginPath();c.arc(x,y,r,0,Math.PI*2)
      c.fillStyle=o.layer==='Orchard'?'#366e42df':'#4a8366ed';c.fill()
      c.lineWidth=2.5;c.strokeStyle=o.overlaps.length?'#e49548':'#e4f5bd';c.stroke()
      c.fillStyle='#eef8d5';c.beginPath();c.arc(x,y,3.5,0,7);c.fill()
    }else if(k==='zone'||k==='sector'||k==='area'){
      path(p,'#864924',3,k==='zone'?'#f8e3a955':'#fcfed04a')
      if(k==='zone'){c.fillStyle='#56391d';c.font='bold 20px system-ui';const [x,y]=pt(p[0]);c.fillText('Zone '+o.number,x+6,y-7)}
    }else if(k==='swale'){path(p,'#173f42aa',9);path(p,'#90d6ca',5)}
    else path(p,k==='drip'?'#1c6496':'#673737',4)
  }
  path(draft,'#7c351c',4)
  for(const p of draft){c.beginPath();c.arc(...pt(p),8,0,7);c.fillStyle='#fffbdf';c.fill();c.stroke()}
  $('low').textContent=mode==='basin'?'Catchment IDs':+lo.toFixed(2)+unit
  $('high').textContent=mode==='basin'?result.outlets+' sinks':+hi.toFixed(2)+unit
  $('scale').textContent=+((w-1)*g.step).toFixed(2)+' × '+ +((h-1)*g.step).toFixed(2)+' m'
  if(walk)startWalk()
}
function select(name){
  tool=name;draft=[]
  for(const b of $('tools').children)b.classList.toggle('active',b.dataset.name===tool)
  $('params').replaceChildren()
  if(name==='plant'){
    const select=el('select','');select.id='species'
    Object.keys(result.plants).forEach(n=>select.append(new Option(n,n)))
    $('params').append(select)
  }
  for(const [id,title,value] of settings[name]||[]){
    const input=el('input',''),label=el('label',title)
    input.type='number';input.id='param-'+id;input.step='any';input.value=value
    label.append(input);$('params').append(label)
  }
  status('Tap '+({plant:'a planting location',grade:'the brush centre',sector:'a sector origin',area:'at least three corners',zone:'at least three corners'}[tool]||'two or more points')+' on the plan, then Apply.')
  paint()
}
for(const [name,title] of Object.entries(names)){
  const button=el('button',title);button.dataset.name=name
  button.onclick=()=>{stopWalk();select(name)}
  $('tools').append(button)
}
function totals(){
  const q=result.schedule,v=result.volume
  $('totals').replaceChildren()
  for(const [label,n] of [['Cut · m³',v.cut_m3],['Fill · m³',v.fill_m3],['Pipe · m',q.pipe_m],['Demand · L/h',q.demand_lph]]){
    const card=el('div',label);card.append(el('strong',String(+n.toFixed(2))));$('totals').append(card)
  }
  $('plants').textContent=Object.entries(q.plants).map(([n,v])=>v+' × '+n).concat(q.emitters+' emitters').join('  ·  ')
  if(q.over_capacity)$('plants').append(el('div','Demand exceeds supply.'))
  $('plants').classList.toggle('warning',q.over_capacity)
}
const discard=()=>!dirty||confirm('Discard unsaved work?')
async function calculate(p){
  status('Calculating terrain…')
  const next=await (await request('run/json','POST',p)).json()
  project=p;result=next;draft=[];dirty=true
  totals();paint();await sync()
}
async function openSite(p,revision=null){
  stopWalk()
  p={interval:1,scale:500,supply:600,bearing:225,altitude:30,operations:[],...p}
  await calculate(p)
  saved=revision;dirty=false
  $('title').value=p.title;$('source').textContent=p.grid?'IMPORTED GRID':'ILLUSTRATIVE SITE'
  for(const id of ['bearing','altitude','supply','interval'])$(id).value=p[id]
  if(!$('interval').value)$('interval').append(new Option(p.interval,p.interval,true,true))
  $('ratio').value=p.scale
  select('distance')
  document.querySelectorAll('dialog[open]').forEach(d=>d.close())
}
async function example(){await openSite(await (await fetch('/example.json')).json())}
$('connect').showModal()
$('connect').oncancel=e=>e.preventDefault()
$('enter').onclick=action(async()=>{
  token=$('token').value.trim();$('token').value=''
  await sync()
  try{await example()}
  catch(err){
    if(err.code!==429)throw err
    $('connect').close()
    $('library').showModal()
    $('accountNote').textContent='Compute limit reached. You can still download a saved project using JSON.'
    $('library').oncancel=e=>e.preventDefault()
    for(const n of $('library').querySelectorAll('[data-close], #open, #new, #example, #copy'))n.hidden=true
  }
})
$('token').onkeydown=e=>{if(e.key==='Enter')$('enter').click()}
$('title').oninput=()=>{project.title=$('title').value;dirty=true}
$('projects').onclick=action(async()=>{await sync();$('library').showModal()})
$('example').onclick=action(async()=>{if(discard())await example()})
$('new').onclick=action(async()=>{if(discard())await openSite({title:'New garden',version:1})})
$('logout').onclick=()=>{if(discard()){dirty=false;location.reload()}}
$('open').onchange=action(async e=>{
  const file=e.target.files[0];e.target.value=''
  if(!file||!discard())return
  $('library').close()
  if(file.size>524288)throw Error(messages[413])
  await openSite(JSON.parse(await file.text()))
})
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close())
async function save(copy){
  $('library').close()
  const update=!copy&&saved
  const r=await request('projects'+(update?'/'+saved.id:''),update?'PUT':'POST',project,update?saved.version:null)
  saved=await r.json();dirty=false;await sync();status('Saved on this server · revision '+saved.version)
}
$('save').onclick=action(()=>save(false));$('copy').onclick=action(()=>save(true))
$('layer').onchange=paint
$('interval').onchange=action(async()=>{
  if(!+$('interval').value)return paint()
  await calculate({...project,interval:+$('interval').value});status('Contours updated.')
})
$('refresh').onclick=action(async()=>{
  const p={...project}
  for(const id of ['bearing','altitude','supply'])p[id]=+$(id).value
  await calculate(p);status('Sun and supply settings updated.')
})
function locate(e){
  const r=map.getBoundingClientRect(),g=result.grid
  const f=(v,n)=>Math.max(0,Math.min(1,v/n))
  return [g.west+f(e.clientX-r.left,r.width)*((result.z[0].length-1)*g.step),
          g.north-f(e.clientY-r.top,r.height)*((result.z.length-1)*g.step)]
}
map.onpointermove=e=>{if(result)$('position').textContent=locate(e).map(x=>x.toFixed(1)).join(' , ')+' m'}
map.onclick=e=>{
  if(!result||busy)return
  if(['grade','plant','sector'].includes(tool))draft=[]
  draft.push(locate(e));paint();status(names[tool]+' · '+draft.length+' point(s) selected. Apply to commit the edit.')
}
$('clear').onclick=()=>select(tool)
$('apply').onclick=action(async()=>{
  const op={kind:tool,points:draft}
  const min={zone:3,area:3,plant:1,grade:1,sector:1}[tool]||2
  if(draft.length<min)throw Error('Select at least '+min+' point(s) first.')
  for(const [id] of settings[tool]||[])op[id]=+$('param-'+id).value
  if(tool==='plant')op.name=$('species').value
  await calculate({...project,operations:[...project.operations,op]})
  const o=result.objects.at(-1)
  const info=[names[tool],o.name,o.length_m&&o.length_m.toFixed(2)+' m',o.area_m2&&o.area_m2.toFixed(2)+' m²',o.overlaps?.length&&'Canopy overlap']
  status(info.filter(Boolean).join(' · '))
})
$('undo').onclick=action(async()=>{
  if(draft.length){draft.pop();paint();status('Point removed.');return}
  if(!project.operations.length)return status('No edits to undo.')
  await calculate({...project,operations:project.operations.slice(0,-1)})
  status('Last edit removed.')
})
$('export').onclick=()=>$('downloads').showModal()
document.querySelectorAll('[data-export]').forEach(b=>b.onclick=action(async()=>{
  const fmt=b.dataset.export
  $('downloads').close()
  const p={...project,scale:+$('ratio').value}
  if(p.scale<10||p.scale>100000)throw Error('Choose a scale denominator from 10 to 100000.')
  const file=fmt==='project'?new Blob([JSON.stringify(p)]):await (await request('run/'+fmt,'POST',p)).blob()
  download(file,fmt==='project'?'json':fmt)
  status('Export created.');await sync()
}))
function download(file,extension){
  const link=el('a','')
  link.href=URL.createObjectURL(file)
  link.download='site.'+extension
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
function stopWalk(){
  walk?.dispose();walk=null
  $('view').hidden=$('pad').hidden=true;map.hidden=$('compass').hidden=false
  $('plan').classList.add('active');$('walk').classList.remove('active')
}
function startWalk(){
  stopWalk()
  $('view').hidden=$('pad').hidden=false;map.hidden=$('compass').hidden=true
  try{walk=walker($('view'),result,map)}catch(err){stopWalk();throw err}
  $('plan').classList.remove('active');$('walk').classList.add('active')
  status('Drag to look around. Move with the buttons or arrow keys.')
}
$('walk').onclick=action(startWalk);$('plan').onclick=()=>{stopWalk();status('Plan view.')}
document.querySelectorAll('#pad button').forEach(b=>b.onclick=()=>walk.draw(+b.dataset.step||0,+b.dataset.turn||0))
let last
$('view').onpointerdown=e=>{last=[e.clientX,e.clientY];$('view').setPointerCapture(e.pointerId)}
$('view').onpointermove=e=>{
  if(!last||!walk)return
  walk.draw(0,(e.clientX-last[0])*.006,(last[1]-e.clientY)*.005);last=[e.clientX,e.clientY]
}
$('view').onlostpointercapture=()=>{last=null}
window.onkeydown=e=>{
  if(!walk||document.querySelector('dialog[open]')||/INPUT|SELECT/.test(e.target.tagName))return
  const motion={ArrowUp:[1,0],ArrowDown:[-1,0],ArrowLeft:[0,-.12],ArrowRight:[0,.12]}[e.key]
  if(motion){e.preventDefault();walk.draw(...motion)}
}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}}
