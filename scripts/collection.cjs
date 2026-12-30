const {createCanvas,loadImage,GlobalFonts}=require('@napi-rs/canvas')
const fs=require('node:fs'),cp=require('node:child_process'),path=require('node:path')
const root=path.resolve(__dirname,'..')
const paper='#faf8f1',ink='#182c36',green='#087f82',rule='#aec4bf'
const song=['STSong','SimSun','Microsoft YaHei'].find(f=>GlobalFonts.has(f)),sans='Microsoft YaHei'
async function render(){
 const sheet=await loadImage(cp.execFileSync(process.env.PIANO_PYTHON || 'python',[path.join(root,'scripts/incipit.py'),path.join(root,'assets/beyer-011.json')],{maxBuffer:8e6}))
 for(const [width,height,ratio] of [[1920,1080,'16x9'],[1440,1080,'4x3'],[1200,1200,'1x1']]){
 const page=createCanvas(width,height),g=page.getContext('2d'),m=width/2,edge=width*.076,sy=height/1080
 const label=(s,x,y,sz,col,face=sans,sw=0)=>{
   g.font='400 '+sz+'px "'+face+'"';g.fillStyle=col;g.strokeStyle=col;g.lineJoin='round'
   const mt=g.measureText(s),a=x+(mt.actualBoundingBoxLeft-mt.actualBoundingBoxRight)/2,b=y+(mt.actualBoundingBoxAscent-mt.actualBoundingBoxDescent)/2
   if(sw){g.lineWidth=sw;g.strokeText(s,a,b)}g.fillText(s,a,b)
 }
 const spaced=(s,x,y,size,step,col,face,sw)=>Array.from(s).forEach((c,i)=>label(c,x+(i-(s.length-1)/2)*step,y,size,col,face,sw))
 function circle(x,y,r,col){g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=col;g.fill()}
 const ruleAt=(x,y,n)=>{g.fillStyle=rule;g.fillRect(x,y,n,2.5)}
 g.fillStyle=paper;g.fillRect(0,0,width,height)
 circle(edge+29,98,29,green);circle(edge+40,88,24,paper)
 spaced('晚上学音乐',edge+196,98,40,48,ink,sans,1)
 label('作品 101',width-edge-86,98,42,green,sans,1)
 ruleAt(edge,162,width-2*edge)
 const u=Math.min(1,width/1500)
 spaced('拜厄',m-356*u,415*sy,294*u,310*u,ink,song,9*u)
 spaced('钢琴跟弹',m+323*u,429*sy,161*u,177*u,green,song,5*u)
 const f=Math.min((width-2*edge)/sheet.width,350*sy/sheet.height)
 g.imageSmoothingQuality='high'
 g.drawImage(sheet,m-sheet.width*f/2,805*sy-sheet.height*f/2,sheet.width*f,sheet.height*f)
 const folder=process.argv[2] || path.join(root,'covers/bilibili')
 fs.mkdirSync(folder,{recursive:true})
 const file=path.join(folder,'beyer-collection-'+ratio+'.jpg')
 fs.writeFileSync(file,page.toBuffer('image/jpeg',96));console.log(file,fs.statSync(file).size)
 }
}
render().catch(e=>{console.error(e);process.exitCode=1})
