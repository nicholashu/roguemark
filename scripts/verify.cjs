const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),{spawn}=require('node:child_process'),readline=require('node:readline');
const html=fs.readFileSync('baseline.html','utf8'),source=html.split('<script>')[1].split('</script>')[0];
const core=source.slice(0,source.indexOf('function rank()'));
const ctx=vm.createContext({document:{getElementById:()=>({getContext:()=>({})})}});vm.runInContext(core,ctx);
vm.runInContext(`agents=[{id:'plan',hp:20,maxHp:20,potions:1,turns:0,kills:0,hits:0,damage:0,heals:0,relics:0,status:'READY',logs:[],action:'',floor:1}];floorState(agents[0],1);for(let i=0;i<60;i++){round++;act(agents[0])}`,ctx);
const events=JSON.parse(vm.runInContext('JSON.stringify(allLog)',ctx));
(async()=>{
 const p=spawn('node',['scripts/engine.cjs']);const lines=readline.createInterface({input:p.stdout})[Symbol.asyncIterator]();
 async function send(action){p.stdin.write(JSON.stringify({action})+'\n');return JSON.parse((await lines.next()).value)}
 try{
  let r=await send();assert(!('seed' in r.observation));assert(!('world' in r.observation));assert(r.observation.map.join('').includes('?'));
  // Missing potion / bad move cannot invoke the permissive engine or consume a turn.
  assert((await send({type:'move',dir:99})).error);assert.equal((await send()).observation.turn,0);
  for(const e of events){const a={type:e.action.type};if(a.type==='move')a.dir=e.action.dir;r=await send(a);assert(!r.error);assert.deepEqual(r.event.after,e.after);assert.deepEqual(r.event.events,e.events);for(let y=0;y<19;y++)for(let x=0;x<23;x++){if(r.observation.map[y][x]!=='?')assert(r.event.before.memory.some(([k])=>k===y*23+x)||r.observation.visibleTiles.includes(y*23+x)||r.observation.floor!==e.before.floor)}}
  console.log('PASS: 60 original-policy turns match injected-action engine; illegal action rejected; fog boundary checked');
 }finally{p.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
