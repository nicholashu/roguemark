const fs=require('node:fs'),assert=require('node:assert/strict'),{spawn}=require('node:child_process'),readline=require('node:readline');
const data=JSON.parse(fs.readFileSync(process.argv[2]||'results/experiment-1.json','utf8'));
function verifyProtocol(player){
 let observation=player.initialObservation,history=[],compact=[],explorerLog='',journals=[],lastAction=null;
 for(const call of player.calls){
  assert.deepEqual(call.observation,observation,'Model did not receive the current recorded observation');
  assert.deepEqual(call.recent,history.slice(-8),'Model history differs from its own executed actions');
  if(data.experiment>=2)assert.deepEqual(call.history,compact,'Full history is incomplete, contaminated or different from executed own turns');
  if(data.experiment===3){
   assert.equal(call.explorerLog,explorerLog,'Input log differs from prior accepted model note');
   assert(['act','journal'].includes(call.phase),'Unknown E3 call phase');
   if(call.phase==='journal'){
    assert(lastAction?.executedTurns.length,'Journal without actual action batch');
    assert(!journals.some(j=>j.call>lastAction.number),'Duplicate journal for completed batch');
    assert(!['DEAD','ESCAPED','TIMEOUT'].includes(observation.status),'Journal after terminal game');
    const actual=player.steps.filter(s=>s.call===lastAction.number);
    assert.deepEqual(call.batch,{actionCall:lastAction.number,executedTurns:lastAction.executedTurns,actions:actual.map(s=>({turn:s.after.turn,action:s.action,events:s.events})),stoppedEarly:actual.length<lastAction.proposedActions.length},'Journal received fictional batch result');
    assert.equal(call.executedTurns.length,0,'Journal executed game actions');
    assert(!call.proposedActions,'Journal proposed game actions');
    if(Object.hasOwn(call,'writtenLog')){
     assert(!call.error&&!call.journalValidationError,'Failed journal changed the model note');
     assert.equal(typeof call.writtenLog,'string');assert([...call.writtenLog].length<=1200);
     explorerLog=call.writtenLog;journals.push({call:call.number,turn:observation.turn,explorerLog});
    }
   }else{
    assert(!Object.hasOwn(call,'writtenLog'),'Action call changed the model note');
    if(lastAction?.executedTurns.length)assert(journals.some(j=>j.call>lastAction.number),'Action advanced before previous batch journal');
    lastAction=call;
   }
  }
  const steps=player.steps.filter(step=>step.call===call.number),proposal=call.proposedActions||[];
  assert.deepEqual(steps.map(s=>s.action),proposal.slice(0,steps.length),'Executed action was not a prefix of the model proposal');
  assert(steps.length<=proposal.length,'Action executed without a model proposal');
  assert.deepEqual(call.executedTurns,steps.map(s=>s.after.turn),'Call execution trace differs from saved actions');
  for(const step of steps){
   assert.deepEqual(step.before,observation);observation=step.after;
   history.push({turn:observation.turn,action:step.action,events:step.events,position:[observation.x,observation.y]});
   const action=step.action.type==='move'?'NESW'[step.action.dir]:step.action.type;
   compact.push([observation.turn,observation.floor,observation.x,observation.y,action,observation.hp,observation.potions,observation.relics,step.events]);
  }
 }
 if(data.experiment===3){
  assert.deepEqual(player.journals,journals,'Published journals differ from model updates');
  assert.equal(player.explorerLog,explorerLog,'Final note differs from model updates');
  assert.deepEqual(player.callCounts,{act:player.calls.filter(c=>c.phase==='act').length,journal:player.calls.filter(c=>c.phase==='journal').length});
  assert.equal(player.invalidJournals,player.calls.filter(c=>c.journalValidationError).length,'Invalid journal count mismatch');
  assert(player.calls.length<=420,'Total model call cap exceeded');
 }
 assert.deepEqual(observation,player.result,'Result does not match the actual last action');
}
(async()=>{
 if(data.schema==='dungeon-pi-v1'){
  for(const player of data.players){
   assert.deepEqual(player.initialObservation,data.players[0].initialObservation);
   assert.deepEqual(player.settings,data.settings);
   for(const call of player.calls){if(call.piModel){assert.equal(call.piModel,player.requestedModel);assert.equal(call.provider,player.executionProvider||'omni')}}
   if(data.experiment>=2||player.executionProvider==='deepseek-direct'){
    const requests=data.modelVerification?.players?.[player.id]?.requests||data.modelVerification?.directDeepSeek?.requests;
    assert(requests?.length,'Missing direct request audit');
    for(const request of requests){
     assert.equal(request.endpoint,player.executionProvider==='deepseek-direct'?'https://api.deepseek.com/chat/completions':'configured OmniRoute /chat/completions');assert.equal(request.model,player.requestedModel);assert.equal(request.reasoningEffort,'low');assert.equal(request.maxTokens,data.settings.maxTokens);
     const call=player.calls.find(c=>c.number===request.call);assert(call,'Audit references an unknown Pi call');
     const offset=Date.parse(request.startedAt)-Date.parse(call.startedAt);assert(offset>=0&&offset<=call.seconds*1000,'Request falls outside its Pi call');
     if(data.experiment>=2){assert.equal(request.historyTurns,call.observation.turn);assert.equal(request.historySha256,require('node:crypto').createHash('sha256').update(JSON.stringify(call.history)).digest('hex'))}
    }
    if(data.experiment===3)for(const request of requests){
     const call=player.calls.find(c=>c.number===request.call);
     assert.equal(request.phase,call.phase);
     assert.equal(request.explorerLogSha256,require('node:crypto').createHash('sha256').update(call.explorerLog).digest('hex'),'Outgoing model note differs from recorded input');
     if(call.phase==='journal')assert.equal(request.journalForCall,call.batch.actionCall);
    }
    for(const call of player.calls)if(call.piModel)assert(requests.some(r=>r.call===call.number),'Pi response lacks outbound audit');
   }
   verifyProtocol(player);
  }
  console.log('PASS: same initial worlds/settings; exact Pi selections; per-call observations, private histories and action prefixes verified');
  if(data.experiment>=2)console.log('PASS: complete own-turn histories and actual outgoing history hashes verified for all players');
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
