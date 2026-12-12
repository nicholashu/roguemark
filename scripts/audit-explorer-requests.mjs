// Records only safe wire settings. Player observations, headers and keys are never logged.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const expected=new URL(process.env.DUNGEON_EXPECTED_ENDPOINT);
const wrap=nativeFetch=>async function(input,init){
 const url=new URL(typeof input==='string'||input instanceof URL?input:input.url);
 if(url.origin!==expected.origin||url.pathname!==expected.pathname)throw Error('Unexpected gameplay endpoint; request not sent');
 const body=JSON.parse(init?.body??'{}');
 const maxTokens=body.max_tokens??body.max_completion_tokens??body.max_output_tokens;
 if(body.model!==process.env.DUNGEON_EXPECTED_MODEL||body.reasoning_effort!=='low'||maxTokens!==32768)throw Error('Wrong gameplay model, effort or output cap; request not sent');
 const message=body.messages?.filter(m=>m.role==='user').at(-1);
 const content=typeof message?.content==='string'?message.content:message?.content?.map(p=>p.text||'').join('');
 const inputState=JSON.parse(content||'{}');
 if(!Array.isArray(inputState.history)||inputState.history.length!==inputState.observation?.turn)throw Error('Full own-turn history is missing or incomplete; request not sent');
 if(!['act','journal'].includes(inputState.phase)||typeof inputState.explorerLog!=='string'||[...inputState.explorerLog].length>1200)throw Error('Invalid explorer-log phase or input; request not sent');
 if(inputState.phase==='journal'&&(!Number.isInteger(inputState.batch?.actionCall)||!Array.isArray(inputState.batch?.executedTurns)||!inputState.batch.executedTurns.length||inputState.batch.executedTurns.at(-1)!==inputState.observation.turn))throw Error('Invalid actual journal batch; request not sent');
 const explorerLogSha256=createHash('sha256').update(inputState.explorerLog).digest('hex');
 const historySha256=createHash('sha256').update(JSON.stringify(inputState.history)).digest('hex');
 const entry={phase:inputState.phase,explorerLogSha256,...(inputState.phase==='journal'?{journalForCall:inputState.batch.actionCall}:{}),historyTurns:inputState.history.length,observationTurn:inputState.observation.turn,historySha256,startedAt:new Date().toISOString(),transport:process.env.DUNGEON_TRANSPORT,endpoint:process.env.DUNGEON_TRANSPORT==='deepseek-direct'?url.origin+url.pathname:'configured OmniRoute /chat/completions',model:body.model,reasoningEffort:body.reasoning_effort,maxTokens,stream:body.stream};
 try{const response=await nativeFetch(input,init);entry.status=response.status;return response}
 catch(error){entry.networkError=error.name;throw error}
 finally{fs.appendFileSync(process.env.DUNGEON_REQUEST_AUDIT,JSON.stringify(entry)+'\n',{mode:0o600})}
};
let auditedFetch=wrap(globalThis.fetch);
Object.defineProperty(globalThis,'fetch',{configurable:true,get:()=>auditedFetch,set:nativeFetch=>{auditedFetch=wrap(nativeFetch)}});
