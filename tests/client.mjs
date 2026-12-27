// Smoke test for the real studio module against a live disposable local server.
// Minimal DOM substitute, no visual or WebGL assertions.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const html=readFileSync('web/index.html','utf8')
const ctx=new Proxy({
  createLinearGradient:()=>({addColorStop(){}}),
  getImageData:()=>({data:new Uint8Array(560)}),
  createImageData:(w,h)=>({data:new Uint8Array(w*h*4)})
},{get:(o,k)=>o[k]||(()=>{})})
class Element {
  children=[];dataset={};classList={add(){},remove(){},toggle(){}}
  append(...children){this.children.push(...children)}
  replaceChildren(){this.children=[]}
  getContext(){return ctx}
  getBoundingClientRect(){return {left:0,top:0,width:960,height:640}}
  showModal(){this.open=true}
  close(){this.open=false}
  click(){return this.onclick?.({target:this})}
}
const nodes={}
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) nodes[id]=new Element()
const $=id=>nodes[id]
$('interval').value=1
$('layer').value='z'
global.document={
  getElementById:$, createElement:()=>new Element(),
  querySelectorAll:sel=>sel==='dialog[open]'?Object.values(nodes).filter(x=>x.open):[]
}
global.window={}
global.confirm=()=>true
const realFetch=fetch
global.fetch=(path,opts)=>realFetch('http://127.0.0.1:8765'+path,opts)
await import('../web/studio.js')
$('token').value=readFileSync(0,'utf8').trim()
await $('enter').click()
assert.equal($('connect').open,false,$('loginError').textContent)
assert.equal($('title').value,'Orchard terrace')
await $('tools').children[1].click()
for (const [clientX,clientY] of [[0,0],[30,0],[30,40]])
  $('map').onclick({clientX,clientY})
await $('apply').click()
assert.match($('status').textContent,/6.00 m²/)
await $('save').click()
assert.match($('status').textContent,/revision 1/)
await $('new').click()
assert.equal($('title').value,'New garden')
await $('list').children[0].children[0].click()
assert.equal($('title').value,'Orchard terrace')
await $('save').click()
assert.match($('status').textContent,/revision 2/)
await $('list').children[0].children[2].click()
assert.equal($('list').children.length,0)
console.log('Client + HTTP: connect, edit, area, save, reload, revise, delete passed')
