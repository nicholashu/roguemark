// Validate exact outgoing model, effort, token budget and user message before sending.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const hash=s=>createHash('sha256').update(s).digest('hex');
const expected=new URL(process.env.ROGUE_ENDPOINT);
const wrap=native=>async (input,init)=>{
 const url=new URL(typeof input==='string'||input instanceof URL?input:input.url);
 if(url.origin!==expected.origin||url.pathname!==expected.pathname)throw Error('Unexpected endpoint');
 const body=JSON.parse(init?.body??'{}'),maxTokens=body.max_tokens??body.max_completion_tokens??body.max_output_tokens;
 const responses=process.env.ROGUE_API==='openai-responses';
 const effort=responses?body.reasoning?.effort:body.reasoning_effort;
 if(body.model!==process.env.ROGUE_MODEL||effort!==process.env.ROGUE_EFFORT||maxTokens!==32768)throw Error('Unexpected request settings');
 const msg=(responses?body.input:body.messages)?.filter(m=>m.role==='user').at(-1);
 const content=typeof msg?.content==='string'?msg.content:msg?.content?.map(p=>p.text||'').join('');
 const value=JSON.parse(content||'{}'),inputHash=hash(JSON.stringify(value));
 if(inputHash!==process.env.ROGUE_INPUT_HASH)throw Error('Unexpected or altered user input');
 if(!['act','journal','advisor','retrospective','party'].includes(value.phase))throw Error('Unexpected phase');
 if(['act','journal'].includes(value.phase)&&(!Array.isArray(value.history)||value.history.length!==value.observation.turn))throw Error('Incomplete own history');
 const entry={startedAt:new Date().toISOString(),phase:value.phase,inputHash,model:body.model,reasoningEffort:effort,maxTokens};
 if(process.env.ROGUE_PARTY_SCHEMA==='1'){
  if(value.phase!=='party'||!value.observation?.legalActions?.length||body.tools?.length)throw Error('Invalid structured party request');
  const schema=JSON.parse(fs.readFileSync(new URL('./party-response.schema.json',import.meta.url),'utf8'));
  schema.properties.action.anyOf=value.observation.legalActions.map(action=>({type:'object',properties:Object.fromEntries(Object.entries(action).map(([key,v])=>[key,{type:Number.isInteger(v)?'integer':'string',enum:[v]}])),required:Object.keys(action),additionalProperties:false}));
  const format={type:'json_schema',name:'party_turn',strict:true,schema};
  if(responses)body.text={...body.text,format};
  else body.response_format={type:'json_schema',json_schema:{name:format.name,strict:true,schema}};
  entry.responseSchemaSha256=hash(JSON.stringify(schema));
  init={...init,body:JSON.stringify(body)};
 }
 try{const response=await native(input,init);entry.status=response.status;return response}
 catch(err){entry.networkError=err.name;throw err}
 finally{fs.appendFileSync(process.env.ROGUE_AUDIT,JSON.stringify(entry)+'\n',{mode:0o600})}
};
let audited=wrap(globalThis.fetch);
Object.defineProperty(globalThis,'fetch',{configurable:true,get:()=>audited,set:native=>{audited=wrap(native)}});
