// Audit only: refuse a wrong model/effort/endpoint before sending any paid request.
// Log safe request settings and response status; never headers, messages or API keys.
import fs from 'node:fs';
const wrap=nativeFetch=>async function(input,init){
 const url=new URL(typeof input==='string'||input instanceof URL?input:input.url);
 if(url.hostname!=='api.deepseek.com'||url.protocol!=='https:')throw Error('Direct execution attempted an unexpected endpoint');
 const body=JSON.parse(init?.body??'{}');
 if(body.model!=='deepseek-flash'||body.reasoning_effort!=='low')throw Error('Direct request must explicitly select deepseek-flash and low reasoning');
 const entry={startedAt:new Date().toISOString(),endpoint:url.origin+url.pathname,model:body.model,reasoningEffort:body.reasoning_effort,maxTokens:body.max_tokens,stream:body.stream};
 try{const response=await nativeFetch(input,init);entry.status=response.status;entry.requestId=response.headers.get('x-request-id');return response}
 catch(error){entry.networkError=error.name;throw error}
 finally{fs.appendFileSync(process.env.DUNGEON_DIRECT_AUDIT,JSON.stringify(entry)+'\n',{mode:0o600})}
};

let auditedFetch=wrap(globalThis.fetch);
Object.defineProperty(globalThis,"fetch",{configurable:true,get:()=>auditedFetch,set:nativeFetch=>{auditedFetch=wrap(nativeFetch)}});
