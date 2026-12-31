// A title page with the actual first system from each score.
const {createCanvas,loadImage,GlobalFonts} = require('@napi-rs/canvas')
const fs = require('node:fs'), path = require('node:path'), cp = require('node:child_process')
const root=path.join(__dirname,'..'), out=path.join(root,'covers')
const select=(names)=>names.find(s=>GlobalFonts.has(s))
const sans=select(['Microsoft YaHei','PingFang SC','Noto Sans CJK SC'])
const song=select(['STSong','Songti SC','Noto Serif CJK SC','SimSun'])||sans
const numeral=select(['Baskerville Old Face','Baskerville','Times New Roman'])||song
if(!sans)throw Error('Install a Chinese typeface (Microsoft YaHei, PingFang SC or Noto Sans CJK SC)')
const ink='#182c36',green='#087f82',paper='#faf8f1',rule='#abc0ba'
function layout(art,n,title,w,h,pop) {
  const page=createCanvas(w,h), g=page.getContext('2d')
  const v=w<h, small=w===1440, u=v?.84:small?.84:1, edge=v?80:small?102:144
  g.fillStyle=paper;g.fillRect(0,0,w,h)
  function label(s,x,y,size,fill,face=sans,stroke=0,weight=400){
    g.font=weight+' '+size+'px "'+face+'"'
    g.textBaseline='alphabetic';g.textAlign='left';g.fillStyle=fill
    const m=g.measureText(s),ox=x+(m.actualBoundingBoxLeft-m.actualBoundingBoxRight)/2,oy=y+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2
    if(stroke){g.lineJoin='round';g.lineWidth=stroke;g.strokeStyle=fill;g.strokeText(s,ox,oy)}
    g.fillText(s,ox,oy)
  }
  function line(a,b,y,width=2,color=rule) {
    g.beginPath();g.moveTo(a,y);g.lineTo(b,y);g.strokeStyle=color;g.lineWidth=width;g.stroke()
  }
  function spaced(s,cx,y,sz,k,color,face,stroke=0){
    for(const [i,c] of Array.from(s).entries())label(c,cx+(i-(s.length-1)/2)*k,y,sz,color,face,stroke)
  }
  function circle(x,y,r,color){
    g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=color;g.fill()
  }
  const top=v?118:110
  circle(edge+29,top,29,green);circle(edge+40,top-10,24,paper)
  spaced('晚上学音乐',edge+200,top,40,49,ink,sans,1)
  spaced(pop?'流行钢琴30练 · 2.1':'钢琴跟弹',w-edge-(pop?247:98),top,40,pop?39:51,green,sans,1)
  line(edge,w-edge,top+65)
  g.save();g.translate(w/2,v?441:385);g.scale(u,u)
  if(pop){
    spaced('第',-293,5,152,160,ink,song,4)
    label(String(n).padStart(2,'0'),0,0,304,green,numeral,4)
    label('练',293,5,152,ink,song,4)
  } else {
  const wid=n<10?0:60
  label('拜厄',-264-wid,0,238,ink,song,8)
  label('第',87-wid,24,110,ink,song,3)
  label(String(n),260,0,304,green,numeral,4)
  label('条',425+wid,24,110,ink,song,3)
  }
  g.restore()
  const mid=v?692:612,space=(v?111:108)*u, xs=(title.length/2+.32)*space
  spaced(title,w/2,mid,94*u,space,green,song,3)
  line(w/2-xs-102,w/2-xs,mid);line(w/2+xs,w/2+xs+102,mid)
  const factor=Math.min((w-2*edge)/art.width,(v?400:256)/art.height)
  const mw=Math.round(art.width*factor), mh=Math.round(art.height*factor)
  g.imageSmoothingQuality='high'
  g.drawImage(art,Math.round((w-mw)/2),Math.round((v?1002:844)-mh/2),mw,mh)
  return page.toBuffer('image/jpeg',96)
}
async function main(){
  const pop=process.argv.includes('--pop')
  let list=process.argv.slice(2).filter(x=>x!=='--pop').map(Number)
  if(pop&&!list.length)throw Error('Specify exercise numbers after --pop')
  if(!list.length) list=fs.readdirSync(path.join(root,'assets')).filter(s=>/^beyer-\d{3}\.json$/.test(s)).map(s=>Number(s.slice(6,9)))
  for(const n of list){
    const stem=(pop?'pop-':'beyer-')+String(n).padStart(3,'0')
    const score=path.join(root,'assets',stem+'.json')
    const data=JSON.parse(fs.readFileSync(score,'utf8').replace(/^\uFEFF/,''))
    const music=(...flags)=>loadImage(cp.execFileSync(process.env.PIANO_PYTHON||'python',[path.join(__dirname,'incipit.py'),score,...flags],{maxBuffer:8*1024*1024}))
    const art=await music(),portrait=await music('--portrait')
    const title=data.cover_title || (n<=3?data.book:data.title)
    if(!title||title.length<2||title.length>5)throw Error('Set cover_title for '+stem)
    for(const [w,h,ratio,platforms] of [[1920,1080,'16x9',['bilibili']],[1440,1080,'4x3',['bilibili','douyin']],[1080,1440,'3x4',['douyin','xiaohongshu']]]){
      const jpg=layout(w<h?portrait:art,n,title,w,h,pop)
      for(const platform of platforms){
        const folder=path.join(out,platform);fs.mkdirSync(folder,{recursive:true})
        fs.writeFileSync(path.join(folder,stem+'-'+ratio+'.jpg'),jpg)
      }
    }
    console.log(stem,title,art.width,art.height)
  }
}
main().catch(e=>{console.error(e);process.exitCode=1})
