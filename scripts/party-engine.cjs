// E6 shared dungeon. Reuse original seeded map and fog-of-war, not the solo turn scheduler.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),readline=require('node:readline');
const source=fs.readFileSync(__dirname+'/../baseline.html','utf8').split('<script>')[1].split('</script>')[0];
const context=vm.createContext({document:{getElementById:()=>({getContext:()=>({})})}});
vm.runInContext(source.slice(0,source.indexOf('function rank()')),context);
const makeFloor=vm.runInContext('makeFloor',context),observe=vm.runInContext('observe',context);
const W=23,H=19,DIR=[[0,-1],[1,0],[0,1],[-1,0]],IDS=['luna','deepseek','haiku'],CAP=420;
const key=(x,y)=>y*W+x,xy=k=>[k%W,Math.floor(k/W)],dist=(a,b)=>Math.abs(a.x-b.x)+Math.abs(a.y-b.y);
const itemChar={potion:'+',relic:'R',trap:'^'};
function createParty(seed='4172',{invalidResponseDamage=0}={}){
 if(![0,2].includes(invalidResponseDamage))throw Error('Unsupported invalid-response damage');
 let floor=1,round=1,relics=0,hasRelic=false,world,ended=false,stopReason=null,order=[],cursor=0,tick=0,messages=[];
 const party=IDS.map(id=>({id,x:0,y:0,hp:20,maxHp:20,potions:1,kills:0,actions:0,status:'RUNNING'}));
 const alive=()=>party.filter(p=>p.status==='RUNNING');
 const initFloor=()=>{
  world=makeFloor(String(seed),floor);hasRelic=false;
  for(const p of alive())Object.assign(p,{world,floor,x:world.start.x,y:world.start.y,seen:new Map(),vis:new Set(),knownItems:new Map(),knownEnemies:new Map(),knownStairs:null,visits:new Map()});
 };
 const beginRound=()=>{const n=(round-1)%IDS.length;order=IDS.slice(n).concat(IDS.slice(0,n)).filter(id=>party.find(p=>p.id===id).status==='RUNNING');cursor=0};
 initFloor();beginRound();
 const active=()=>ended?null:party.find(p=>p.id===order[cursor]);
 function publicStatus(p){return {id:p.id,hp:p.hp,maxHp:p.maxHp,potions:p.potions,kills:p.kills,actions:p.actions,status:p.status}}
 function knownMap(p){
  const map=Array.from({length:H},(_,y)=>Array.from({length:W},(_,x)=>{
   const k=key(x,y);if(!p.seen.has(k))return '?';
   const enemy=p.knownEnemies.get(k);if(enemy&&p.vis.has(k))return enemy.type==='brute'?'O':'g';
   const item=p.knownItems.get(k);if(item)return itemChar[item.type];
   if(p.knownStairs===k)return '>';return p.seen.get(k)===1?'.':'#';
  }));
  return map;
 }
 function legal(p){
  let a=DIR.flatMap(([dx,dy],dir)=>p.seen.get(key(p.x+dx,p.y+dy))===1?[{type:'move',dir}]:[]);
  if(p.potions>0){
   a.push({type:'heal'});
   for(const q of alive())if(q!==p&&dist(p,q)<=1)a.push({type:'give',to:q.id});
  }
  a.push({type:'wait'});return a;
 }
 function view(p){
  if(!p||ended)return null;observe(p);
  const map=knownMap(p),teammates=alive().filter(q=>q!==p&&p.vis.has(key(q.x,q.y))).map(q=>({id:q.id,x:q.x,y:q.y,hp:q.hp,potions:q.potions}));
  for(const q of teammates)map[q.y][q.x]=q.id==='luna'?'L':q.id==='deepseek'?'D':'H';
  map[p.y][p.x]='@';
  return {id:p.id,round,floor,actions:p.actions,x:p.x,y:p.y,hp:p.hp,maxHp:p.maxHp,potions:p.potions,teamRelics:relics,floorRelic:hasRelic,map:map.map(r=>r.join('')),visibleMonsters:[...p.knownEnemies.values()].filter(e=>p.vis.has(key(e.x,e.y))),rememberedItems:[...p.knownItems.values()].map(i=>({...i,visible:p.vis.has(key(i.x,i.y))})),stairs:p.knownStairs===null?null:xy(p.knownStairs),visibleTeammates:teammates,party:party.map(publicStatus),legalActions:legal(p),messages:messages.slice(-12)};
 }
 function frame(events=[],actor=null,action=null){
  const observing=party.filter(p=>p.floor===floor&&p.status!=='DEAD');
  for(const p of observing)observe(p);
  // Spectator view is the union of the party's actual knowledge; never the hidden world.
  const map=Array.from({length:H},()=>Array(W).fill('?'));
  const known=party.filter(p=>p.floor===floor&&p.seen);
  for(const p of known){const m=knownMap(p);for(let y=0;y<H;y++)for(let x=0;x<W;x++)if(m[y][x]!=='?'&&map[y][x]==='?')map[y][x]=m[y][x]}
  for(const p of observing){const m=knownMap(p);for(const k of p.vis){const [x,y]=xy(k);map[y][x]=m[y][x]}}
  return {tick,round,floor,relics,floorRelic:hasRelic,map:map.map(r=>r.join('')),party:party.map(p=>({...publicStatus(p),x:p.floor===floor?p.x:null,y:p.floor===floor?p.y:null})),messages:messages.slice(-12),events,actor,action,ended,stopReason};
 }
 function finish(reason){ended=true;stopReason=reason;for(const p of alive())p.status=reason==='ESCAPED'||reason==='PARTIAL_ESCAPE'?'ESCAPED':'TIMEOUT'}
 function monsterPhase(events){
  for(const enemy of world.enemies){
   const targets=alive().slice().sort((a,b)=>dist(a,enemy)-dist(b,enemy)||IDS.indexOf(a.id)-IDS.indexOf(b.id));
   if(!targets.length)break;
   const target=targets[0],d=dist(target,enemy);
   if(d===1){const damage=enemy.type==='brute'?4:2;target.hp=Math.max(0,target.hp-damage);events.push(enemy.type+' hits '+target.id+' for '+damage);if(!target.hp){target.status='DEAD';events.push(target.id+' fell')}}
   else if(d<=4){const opts=DIR.map(([dx,dy])=>({x:enemy.x+dx,y:enemy.y+dy})).filter(q=>q.x>=0&&q.x<W&&q.y>=0&&q.y<H&&world.tiles[key(q.x,q.y)]&&!alive().some(p=>p.x===q.x&&p.y===q.y)&&!world.enemies.some(e=>e!==enemy&&e.x===q.x&&e.y===q.y)&&dist(q,target)<d).sort((a,b)=>dist(a,target)-dist(b,target));if(opts.length){enemy.x=opts[0].x;enemy.y=opts[0].y}}
  }
  if(!alive().length){finish('DEAD');return}
  if(hasRelic&&alive().every(p=>p.x===world.stairs.x&&p.y===world.stairs.y)){
   if(floor===3){finish(alive().length===3?'ESCAPED':'PARTIAL_ESCAPE');events.push('Surviving party escaped');return}
   floor++;events.push('Party descended to floor '+floor);initFloor();
  }
  if(round>=CAP){finish('TIMEOUT');return}
  round++;beginRound();
 }
 function step(request){
  const p=active();if(!p)throw Error('Game ended');if(request.id!==p.id)throw Error('Out of order actor');
  const before=view(p),action=request.action??null,message=request.message??'';
  const failure=request.failure??null;
  if(failure!==null&&(!['invalid_response','provider_error','interrupted'].includes(failure)||action!==null||message))throw Error('Invalid response-failure marker');
  if(failure==='invalid_response'&&!invalidResponseDamage)throw Error('Response penalties disabled');
  if(typeof message!=='string'||[...message].length>280)throw Error('Message too long');
  if(action!==null&&!before.legalActions.some(a=>JSON.stringify(a)===JSON.stringify(action)))throw Error('Illegal party action');
  if(action===null&&message)throw Error('Failed response cannot send message');
  const events=[];
  if(action){
   p.actions++;
   if(message){messages.push({tick:tick+1,round,from:p.id,text:message});events.push(p.id+' sent a message')}
   if(action.type==='heal'){p.potions--;const n=Math.min(9,p.maxHp-p.hp);p.hp+=n;events.push(p.id+' restored '+n+' HP')}
   else if(action.type==='give'){const q=party.find(q=>q.id===action.to);p.potions--;q.potions++;events.push(p.id+' gave a potion to '+q.id)}
   else if(action.type==='move'){
    const [dx,dy]=DIR[action.dir],x=p.x+dx,y=p.y+dy,enemy=world.enemies.find(e=>e.x===x&&e.y===y);
    if(enemy){enemy.hp-=3;events.push(p.id+' attacked '+enemy.type);if(enemy.hp<=0){p.kills++;world.enemies=world.enemies.filter(e=>e!==enemy);events.push(p.id+' defeated '+enemy.type)}}
    else{p.x=x;p.y=y;const item=world.items.find(i=>i.x===x&&i.y===y);if(item){world.items=world.items.filter(i=>i!==item);if(item.type==='potion'){p.potions++;events.push(p.id+' found a potion')}else if(item.type==='relic'){hasRelic=true;relics++;events.push(p.id+' recovered a team relic')}else{p.hp=Math.max(0,p.hp-3);events.push(p.id+' triggered a trap');if(!p.hp){p.status='DEAD';events.push(p.id+' fell')}}}}
   }
  }else{
   events.push(p.id+' returned no valid action');
   if(failure==='invalid_response'){
    p.hp=Math.max(0,p.hp-invalidResponseDamage);events.push(p.id+' lost '+invalidResponseDamage+' HP for invalid response');
    if(!p.hp){p.status='DEAD';events.push(p.id+' fell')}
   }
  }
  cursor++;tick++;
  if(cursor>=order.length)monsterPhase(events);
  const snapshot=frame(events,p.id,action);
  return {before,frame:snapshot,observation:view(active()),ended};
 }
 return {initial:()=>({frame:frame(),observation:view(active()),ended}),step};
}
module.exports={createParty};
if(require.main===module){
 const game=createParty(process.env.ROGUEMARK_SEED||'4172',{invalidResponseDamage:Number(process.env.ROGUEMARK_INVALID_RESPONSE_DAMAGE||0)});
 readline.createInterface({input:process.stdin}).on('line',line=>{try{const r=JSON.parse(line);const value=r.type==='initial'?game.initial():game.step(r);process.stdout.write(JSON.stringify(value)+'\n')}catch(e){process.stdout.write(JSON.stringify({error:e.message})+'\n')}});
}
