// Pixel drawing functions reuse the simulated arena's artwork and layout.
// Inputs are recorded observations only: this file contains no game engine or policy.
(() => {
'use strict';
window.ReplayArena = function(canvas) {
const ctx=canvas.getContext('2d'),W=23,H=19;const panels=[];
const key=(x,y)=>y*W+x,xy=k=>[k%W,Math.floor(k/W)];
let agents=[],seed='',difficulty='',round=0,done=false,minimumText=13;
const colors=['#ed976c','#74cfb5','#b8a1ec'];
const stopLabel=status=>({DEAD:'Fallen',ESCAPED:'Dungeon cleared',TIMEOUT:'Turn limit',TURN_CAP:'Turn cap',CALL_CAP:'Call cap',INVALID_JOURNALS:'Invalid explorer logs',INVALID_RESPONSES:'Invalid responses',PROVIDER_ERROR:'Provider error',IDENTITY_ERROR:'Identity check',OUTPUT_BUDGET:'Output limit',ERROR:'Unavailable',READY:'Ready',RUNNING:'Running'}[status]||status);
function hash(s){let h=2166136261;for(const c of String(s)){h^=c.charCodeAt(0);h=Math.imul(h,16777619)}return h>>>0}function rank(){return [...agents].sort((a,b)=>(b.status==='ESCAPED')-(a.status==='ESCAPED')||b.relics-a.relics||b.floor-a.floor||(a.status==='ESCAPED'&&b.status==='ESCAPED'?a.turns-b.turns: b.hp-a.hp)||a.turns-b.turns||b.kills-a.kills||a.id.localeCompare(b.id))}
function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(x,y,w,h)}function line(x,y,x2,y2,c){ctx.strokeStyle=c;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x+.5,y+.5);ctx.lineTo(x2+.5,y2+.5);ctx.stroke()}function text(s,x,y,size=12,c='#d6ded8',align='left',bold=false){size=Math.max(minimumText,size);ctx.fillStyle=c;ctx.font=(bold?'500 ':'')+size+'px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillText(String(s),x,y)}function trunc(s,n){return s.length>n?s.slice(0,n-1)+'…':s}
function tileDraw(a,x,y,px,py,t){let k=key(x,y),seen=a.seen.has(k),vis=a.vis.has(k),floor=a.seen.get(k)===1;rect(px,py,t,t,!seen?'#0c1217':floor?(vis?'#344041':'#1b2529'):(vis?'#59666a':'#303d42'));if(seen){if(floor){let h=hash(seed+':'+a.floor+':'+k);if(h%7===0)rect(px+3,py+5,2,2,vis?'#485652':'#263337');if(h%13===0)line(px+7,py+10,px+11,py+10,vis?'#4b5852':'#263337')}else{rect(px,py,t,2,vis?'#78858a':'#46545a');line(px+1,py+t-2,px+t-2,py+t-2,vis?'#414d51':'#243136')}}if(!seen&&((x+y)%5===0))rect(px+7,py+7,1,1,'#152029')}
function glyph(kind,x,y,t,dim=false){ctx.save();if(dim)ctx.globalAlpha=.4;let cx=x+t/2,cy=y+t/2;if(kind==='potion'){rect(cx-3,cy-3,6,7,'#65d7a7');rect(cx-2,cy-6,4,3,'#c1e8bc');rect(cx-2,cy-1,2,2,'#e0ffde')}else if(kind==='relic'){ctx.fillStyle='#eac36e';ctx.beginPath();ctx.moveTo(cx,cy-7);ctx.lineTo(cx+6,cy);ctx.lineTo(cx,cy+7);ctx.lineTo(cx-6,cy);ctx.fill();rect(cx-1,cy-4,2,4,'#fff1b5')}else if(kind==='trap'){text('^',cx,cy+1,15,'#e89865','center',true)}else if(kind==='stairs'){for(let i=0;i<3;i++)rect(cx-6+i*3,cy+4-i*4,12-i*3,2,'#d0b57e')}else{const c=kind==='brute'?'#b79ae6':'#e27975';rect(cx-5,cy-5,10,10,c);rect(cx-7,cy-6,3,4,c);rect(cx+4,cy-6,3,4,c);rect(cx-3,cy-2,2,2,'#2b222d');rect(cx+2,cy-2,2,2,'#2b222d');rect(cx-2,cy+3,5,2,'#2b222d')}ctx.restore()}
function player(a,x,y,t){let cx=x+t/2,cy=y+t/2;rect(x+1,y+1,t-2,t-2,a.color+'33');rect(cx-3,cy-6,6,5,'#eee4ce');rect(cx-5,cy-1,10,6,a.color);rect(cx-4,cy+5,3,2,'#cbd3c7');rect(cx+1,cy+5,3,2,'#cbd3c7');rect(cx+5,cy-2,2,7,'#d4cdb5');rect(cx-2,cy-4,1,1,'#41494b')}
function draw(){rect(0,0,1200,720,'#101214');text('ROGUEM',24,24,19,'#e6e7dc','left',true);text('@',93,24,19,'#79e6ac','left',true);text('RK',105,24,19,'#e6e7dc','left',true);text('Seed '+trunc(seed,24)+'  /  '+difficulty.charAt(0).toUpperCase()+difficulty.slice(1)+'  /  Turn '+String(round).padStart(3,'0'),24,48,12,'#81969c');text('Recorded actions · 3 floors · Permadeath',1176,26,11,'#a2b0ad','right');text(done?'Experiment replay ended':'Same seed · Independent worlds',1176,48,11,done?'#eac36e':'#74878a','right');line(24,64,1176,64,'#2c3034');const cardW=376,t=15,mapW=W*t,mapH=H*t,leaders=rank();
 agents.forEach((a,i)=>{let x=24+i*388+(3-agents.length)*194,y=78;rect(x,y,cardW,568,'#181b1e');rect(x,y,cardW,3,a.color);text('0'+(i+1),x+14,y+23,12,a.color);text(a.name,x+43,y+23,16,'#e8e8da','left',true);text(a.sub,x+14,y+45,11,'#95a8a8');let statColor=a.status==='DEAD'?'#ed8179':a.status==='ESCAPED'?'#83dbac':a.color;text(stopLabel(a.status),x+cardW-14,y+45,10,statColor,'right',true);
 text('HP '+a.hp+'/'+a.maxHp,x+14,y+68,12,'#d6e0d6');rect(x+101,y+62,143,10,'#2d383a');rect(x+101,y+62,143*a.hp/a.maxHp,10,a.hp<=5?'#df7770':a.color);text('Potions '+a.potions,x+cardW-14,y+68,11,'#a7cbb8','right');let mx=x+15,my=y+85;rect(mx-2,my-2,mapW+4,mapH+4,'#35464a');for(let yy=0;yy<H;yy++)for(let xx=0;xx<W;xx++)tileDraw(a,xx,yy,mx+xx*t,my+yy*t,t);for(let [k,item] of a.knownItems){let [xx,yy]=xy(k);glyph(item.type,mx+xx*t,my+yy*t,t,!a.vis.has(k))}if(a.knownStairs!==null){let [xx,yy]=xy(a.knownStairs);glyph('stairs',mx+xx*t,my+yy*t,t,!a.vis.has(a.knownStairs))}for(let [k,e] of a.knownEnemies)if(a.vis.has(k)){let [xx,yy]=xy(k);glyph(e.type,mx+xx*t,my+yy*t,t)}player(a,mx+a.x*t,my+a.y*t,t);if(['DEAD','ESCAPED','TIMEOUT','TURN_CAP','CALL_CAP','OUTPUT_BUDGET','INVALID_RESPONSES','INVALID_JOURNALS','PROVIDER_ERROR','IDENTITY_ERROR','ERROR'].includes(a.status)){rect(mx,my+112,mapW,54,'#101214e8');text(stopLabel(a.status),mx+mapW/2,my+132,20,statColor,'center',true);text('Turn '+a.turns,mx+mapW/2,my+153,11,'#b3c1bb','center')}
 const sy=my+mapH+20;line(x+14,sy-5,x+cardW-14,sy-5,'#2c3034');[['Floor',a.floor+'/3'],['Relics',a.relics+'/3'],['Kills',a.kills],['Turns',a.turns]].forEach(([label,val],j)=>{let xx=x+14+j*89;text(label,xx,sy+10,10,'#809397');text(val,xx,sy+31,20,j===1?'#eac36e':'#e2e6d7','left',true)});line(x+14,sy+47,x+cardW-14,sy+47,'#2c3034');text('Action',x+14,sy+61,10,'#809397');text(trunc(a.action,36),x+14,sy+78,13,a.color,'left',true);for(let j=0;j<3;j++)text(a.logs[j]?'› '+trunc(a.logs[j],43):'·',x+14,sy+98+j*14,11,'#9eb0af');});
 line(24,660,1176,660,'#2c3034');text('Recorded rank',24,679,11,'#d6b779','left',true);leaders.forEach((a,i)=>{text((i+1)+'. '+a.name+'  '+a.relics+'/3 relics',165+i*332,679,12,a.color,'left',true)});text('Ranking: escape → relics → floor → HP / turns',24,702,10,'#74868b');text('Real Pi calls · Recorded observations',1176,702,10,'#74868b','right')}

this.render = (data, turn, stacked=false) => {
 canvas.width=1200;canvas.height=720;minimumText=13;canvas.dataset.modelCount=String(data.players.length);canvas.dataset.layout=stacked?'grid':'wide';canvas.setAttribute('aria-label','Recorded model dungeon replay');
 seed=String(data.seed);difficulty=data.difficulty;round=turn;
 done=turn >= (data.replayTurns??data.turnCap);
 agents=data.players.map((p,i)=>{
  const steps=p.steps.filter(s=>s.after.turn<=turn),step=steps.at(-1),o=step?step.after:p.initialObservation;
  const seen=new Map();o.map.forEach((row,y)=>[...row].forEach((c,x)=>{if(c!=='?')seen.set(key(x,y),c==='#'?0:1)}));
  const action=step?step.action:null;
  const actionText=!action?'Awaiting recorded action':action.type==='move'?'Move / attack '+['north','east','south','west'][action.dir]:action.type==='heal'?'Drink healing potion':'Wait';
  return {...o,id:p.id,name:p.name,sub:p.executionProvider==='deepseek-direct'?'Pi · Direct API · Low':'Pi · no skills',color:colors[i],turns:o.turn,
   status:turn>=p.result.turn?p.stopReason:o.status,
   seen,vis:new Set(o.visibleTiles),knownItems:new Map(o.rememberedItems.map(item=>[key(item.x,item.y),item])),
   knownEnemies:new Map(o.visibleMonsters.map(e=>[key(e.x,e.y),e])),knownStairs:o.stairs===null?null:key(...o.stairs),
   action:actionText,logs:steps.flatMap(s=>s.events).reverse().slice(0,3).map(message=>message.replace(/[.!]+$/,''))};
 });
 draw();
 if(stacked){
  // Mobile: two columns, with the fourth cell reserved for a compact live summary.
  // All map pixels and stats are drawn from the same recorded observations.
  canvas.width=800;canvas.height=agents.length>2?890:486;
  rect(0,0,800,canvas.height,'#101214');
  text('Seed '+seed+' / '+difficulty.toUpperCase(),16,22,22,'#92979c');
  text('Turn '+String(turn).padStart(3,'0'),784,22,22,'#d4ae69','right');
  agents.forEach((a,i)=>{
   const x=12+(i%2)*396,y=46+Math.floor(i/2)*416,t=15,mx=x+16,my=y+80,mapW=W*t,mapH=H*t;
   rect(x,y,380,402,'#181b1e');rect(x,y,380,4,a.color);
   const name=a.name.replace('GPT 6 Luna','GPT-6 Luna').replace('DeepSeek V4.1 Flash','DeepSeek Flash');
   text(name,x+16,y+26,23,a.color,'left',true);
   text('HP '+a.hp+'/'+a.maxHp,x+16,y+58,19,'#e8e8da');
   text('Relics '+a.relics+'/3',x+364,y+58,19,'#eac36e','right');
   rect(mx-2,my-2,mapW+4,mapH+4,'#35464a');
   for(let yy=0;yy<H;yy++)for(let xx=0;xx<W;xx++)tileDraw(a,xx,yy,mx+xx*t,my+yy*t,t);
   for(const [k,item] of a.knownItems){const [xx,yy]=xy(k);glyph(item.type,mx+xx*t,my+yy*t,t,!a.vis.has(k))}
   if(a.knownStairs!==null){const [xx,yy]=xy(a.knownStairs);glyph('stairs',mx+xx*t,my+yy*t,t,!a.vis.has(a.knownStairs))}
   for(const [k,e] of a.knownEnemies)if(a.vis.has(k)){const [xx,yy]=xy(k);glyph(e.type,mx+xx*t,my+yy*t,t)}
   player(a,mx+a.x*t,my+a.y*t,t);
   const stopped=!['READY','RUNNING'].includes(a.status);
   text(stopped?stopLabel(a.status):'Floor '+a.floor+' · Turn '+a.turns,x+16,y+383,20,stopped?'#eac36e':'#a2b0ad');
  });
  if(agents.length===3){
   const x=408,y=462;rect(x,y,380,402,'#181b1e');rect(x,y,380,4,'#d4ae69');
   text('Battle snapshot',x+16,y+28,23,'#eac36e','left',true);
   text(done?'Experiment replay ended':'Recorded model actions',x+16,y+61,18,'#a2b0ad');
   rank().forEach((a,i)=>{
    const yy=y+111+i*77,name=a.name.replace('GPT 6 Luna','GPT-6 Luna').replace('DeepSeek V4.1 Flash','DeepSeek Flash');
    text((i+1)+'. '+name,x+16,yy,20,a.color,'left',true);
    text(a.relics+'/3 relics · '+a.hp+' HP · T'+a.turns,x+16,yy+30,18,'#b0b2b4');
   });
   text('Same seed · No skills',x+16,y+362,18,'#92979c');
   text('Single run, not a ranking',x+16,y+385,17,'#92979c');
  }
 }

 // Expose only the rendered record for accessible summaries and verification.
 return agents.map(a=>({id:a.id,turn:a.turns,hp:a.hp,relics:a.relics,status:a.status}));
};
};
})();
