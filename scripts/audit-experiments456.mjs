// Validate exact outgoing model, effort, token budget and user message before sending.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const hash=s=>createHash('sha256').update(s).digest('hex');
const expected=new URL(process.env.ROGUE_ENDPOINT);
const wrap=native=>async (input,init)=>{
 const url=new URL(typeof input==='string'||input instanceof URL?input:input.url);
 if(url.origin!==expected.origin||url.pathname!==expected.pathname)throw Error('Unexpected endpoint');
 const body=JSON.parse(init?.body??'{}'),maxTokens=body.max_tokens??body.max_completion_tokens??body.max_output_tokens;
 if(body.model!==process.env.ROGUE_MODEL||body.reasoning_effort!==process.env.ROGUE_EFFORT||maxTokens!==32768)throw Error('Unexpected request settings');
 const msg=body.messages?.filter(m=>m.role==='user').at(-1);
 const content=typeof msg?.content==='string'?msg.content:msg?.content?.map(p=>p.text||'').join('');
 const value=JSON.parse(content||'{}'),inputHash=hash(JSON.stringify(value));
 if(inputHash!==process.env.ROGUE_INPUT_HASH)throw Error('Unexpected or altered user input');
 if(!['act','journal','advisor','retrospective','party'].includes(value.phase))throw Error('Unexpected phase');
 if(['act','journal'].includes(value.phase)&&(!Array.isArray(value.history)||value.history.length!==value.observation.turn))throw Error('Incomplete own history');
 const entry={startedAt:new Date().toISOString(),phase:value.phase,inputHash,model:body.model,reasoningEffort:body.reasoning_effort,maxTokens};
 try{const response=await native(input,init);entry.status=response.status;return response}
 catch(err){entry.networkError=err.name;throw err}
 finally{fs.appendFileSync(process.env.ROGUE_AUDIT,JSON.stringify(entry)+'\n',{mode:0o600})}
};
let audited=wrap(globalThis.fetch);
Object.defineProperty(globalThis,'fetch',{configurable:true,get:()=>audited,set:native=>{audited=wrap(native)}});
