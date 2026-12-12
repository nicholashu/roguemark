const fs=require('node:fs'),assert=require('node:assert/strict'),{spawn}=require('node:child_process'),readline=require('node:readline');
const data=JSON.parse(fs.readFileSync(process.argv[2]||'results/experiment-1.json','utf8'));
function verifyProtocol(player){
 let observation=player.initialObservation,history=[];
 for(const call of player.calls){
  assert.deepEqual(call.observation,observation,'Model did not receive the current recorded observation');
  assert.deepEqual(call.recent,history.slice(-8),'Model history differs from its own executed actions');
  const steps=player.steps.filter(step=>step.call===call.number),proposal=call.proposedActions||[];
  assert.deepEqual(steps.map(s=>s.action),proposal.slice(0,steps.length),'Executed action was not a prefix of the model proposal');
  assert(steps.length<=proposal.length,'Action executed without a model proposal');
  assert.deepEqual(call.executedTurns,steps.map(s=>s.after.turn),'Call execution trace differs from saved actions');
  for(const step of steps){
   assert.deepEqual(step.before,observation);observation=step.after;
   history.push({turn:observation.turn,action:step.action,events:step.events,position:[observation.x,observation.y]});
  }
 }
 assert.deepEqual(observation,player.result,'Result does not match the actual last action');
}
(async()=>{
 if(data.schema==='dungeon-pi-v1'){
  for(const player of data.players){
   assert.deepEqual(player.initialObservation,data.players[0].initialObservation);
   assert.deepEqual(player.settings,data.settings);
   for(const call of player.calls){if(call.piModel){assert.equal(call.piModel,player.requestedModel);assert.equal(call.provider,player.executionProvider||'omni')}}
   if(player.executionProvider==='deepseek-direct'){
    const requests=data.modelVerification?.directDeepSeek?.requests;
    assert(requests?.length,'Missing direct request audit');
    for(const request of requests){
     assert.equal(request.endpoint,'https://api.deepseek.com/chat/completions');assert.equal(request.model,player.requestedModel);assert.equal(request.reasoningEffort,'low');assert.equal(request.maxTokens,data.settings.maxTokens);
     const call=player.calls.find(c=>c.number===request.call);assert(call,'Audit references an unknown Pi call');
     const offset=Date.parse(request.startedAt)-Date.parse(call.startedAt);assert(offset>=0&&offset<=call.seconds*1000,'Request falls outside its Pi call');
    }
    for(const call of player.calls)if(call.piModel)assert(requests.some(r=>r.call===call.number),'Pi response lacks outbound audit');
   }
   verifyProtocol(player);
  }
  console.log('PASS: same initial worlds/settings; exact Pi selections; per-call observations, private histories and action prefixes verified');
 }
 let turns=0;
 for(const player of data.players){
  const p=spawn('node',['scripts/engine.cjs']),lines=readline.createInterface({input:p.stdout})[Symbol.asyncIterator]();
  async function send(action){p.stdin.write(JSON.stringify({action})+'\n');return JSON.parse((await lines.next()).value)}
  try{
   assert.deepEqual((await send()).observation,player.initialObservation);
   for(const step of player.steps){const r=await send(step.action);assert.deepEqual(r.observation,step.after);assert.deepEqual(r.event.events,step.events);turns++}
   assert.deepEqual(player.result,player.steps.at(-1)?.after??player.initialObservation);
  }finally{p.kill()}
 }
 console.log(`PASS: ${turns} actual model actions reproduce every recorded observation and event through the original engine`);
})().catch(e=>{console.error(e);process.exitCode=1});
