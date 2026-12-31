// Exercise the offline UI and all bar offsets with a simulated media clock.
const fs=require("fs"),vm=require("vm"),assert=require("assert/strict");
const html=fs.readFileSync("index.html","utf8");
const entries=JSON.parse(fs.readFileSync("manifest.json","utf8")).lessons;
const els={};
class Element{
 constructor(tagName){this.tagName=tagName;this.children=[];this.paused=true;this.currentTime=0}
 replaceChildren(...a){this.children=a;this.selectedIndex=0}
 set selectedIndex(k){this.value=this.children[k].value}
 setAttribute(key,val){this[key]=val}
 add(el){this.children.push(el)}
 append(el){this.add(el)}
 querySelectorAll(tag){return this.children.filter(x=>x.tagName===tag)}
 scrollIntoView(){}
 play(){this.paused=false;return Promise.resolve()}
 pause(){this.paused=true}
 set src(s){this._src=s;this.currentTime=0}
 get src(){return this._src}
}
for(const [,tag,id] of html.matchAll(/<(\w+) [^>]*?id="(\w+)"/g))els[id]=new Element(tag)
let tick;
const context={window:{},location:{hash:''},document:{getElementById:id=>els[id],createElement:tag=>new Element(tag)},Option:class{constructor(text,value){Object.assign(this,{text,value})}},requestAnimationFrame:f=>tick=f};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],context);
const {v,pick,list,block,focus,loop,go,whole,movie,audio,sheet}=els;
assert.equal(pick.children.length,30);
assert.equal(list.querySelectorAll('button').length,30);
let loops=0;
for(const [k,p] of entries.entries()){
 pick.value=k;pick.onchange();
 for(const file of [movie.href,audio.href,v.poster,sheet.href.split('#')[0]])assert.ok(fs.existsSync(file),file);
 assert.ok(movie.href.endsWith(String(k+1).padStart(3,'0')+'.mp4'));
 assert.ok(sheet.href.endsWith('#page='+(k+2)));
 assert.ok(block.children.length>=1+p.bars/4);
 focus.onclick();assert.equal(loop['aria-pressed'],'true');
 for(const [j,el] of block.children.entries()){
  if(j){block.selectedIndex=j;block.onchange();go.onclick();loop.onclick()}
  const [a,b]=el.value.split(',').map(Number);
  assert.ok(1<=a&&a<=b&&b<=p.bars);const start=(a-1)*p.secondsPerBar+.002;
  assert.ok(Math.abs(v.currentTime-start)<1e-5);
  v.currentTime=b*p.secondsPerBar-.04;tick();assert.ok(v.currentTime>start);
  v.currentTime=b*p.secondsPerBar+.001;tick();assert.ok(Math.abs(v.currentTime-start)<1e-5);loops++;
 }
 whole.onclick();assert.equal(loop['aria-pressed'],'false');assert.ok(v.currentTime<.01)
}
console.log('PASS: 30 lessons, audio, video, posters, PDF targets and',loops,'bar loops');

const routeButtons=els.route.querySelectorAll('button');
assert.equal(routeButtons.length,6);
for(const [j,n] of [6,14,19,21,26,30].entries()){
 v.readyState=0;routeButtons[j].onclick();
 assert.equal(loop['aria-pressed'],'true');assert.equal(pick.value,n-1);
 v.currentTime=0;v.onloadedmetadata();const e=entries[n-1];
 assert.ok(Math.abs(v.currentTime-(e.goal[0]-1)*e.secondsPerBar)<.01);
 assert.ok(!v.paused);assert.ok(v.src.endsWith('pop-'+String(n).padStart(3,'0')+'.mp4'));
}
console.log('PASS: left hand practice shortcuts');
