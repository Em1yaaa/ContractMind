(() => {
  const pending = new Map(); let serial = 0;
  let server = localStorage.getItem('cm-server') || 'http://172.11.22.22:8001';
  let token = '', user = null, provider = 'local', profiles = [], modelSession = '';
  const b64 = bytes => { let s='';for(let i=0;i<bytes.length;i+=32768)s+=String.fromCharCode(...bytes.subarray(i,i+32768));return btoa(s); };
  const unb64 = value => Uint8Array.from(atob(value),c=>c.charCodeAt(0));
  function configure(value) {
    const url=new URL(value.trim().replace(/\/+$/,''));
    if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.search||url.hash||url.pathname!=='/') throw new Error('请输入服务器地址，例如 http://172.11.22.22:8001');
    if(window.ContractMindNative && !window.ContractMindNative.configure(url.origin))throw new Error('服务器地址无效');
    if(server!==url.origin){token='';user=null;profiles=[];}
    server=url.origin;localStorage.setItem('cm-server',server);
  }
  try { configure(server); } catch { server='http://172.11.22.22:8001';configure(server); }
  async function request(path,{method='GET',body=null,binary=false}={}) {
    if(token && method==='POST' && /\/(?:contracts\/\d+\/(?:review|re-review)|chat\/sessions\/\d+\/messages)$/.test(path)) {
      const catalog=await request('/llm/models');
      if((modelSession && modelSession!==catalog.server_session_id)||!catalog.profiles.some(p=>p.id===provider&&p.configured))provider=catalog.default_provider||'local';
      profiles=catalog.profiles;modelSession=catalog.server_session_id||'';
    }
    const headers={};if(token)headers.Authorization='Bearer '+token;
    if(provider)headers['X-LLM-Provider']=provider;
    let encoded=null, data=body;
    if(body instanceof FormData && window.ContractMindNative) {
      const response=new Response(body);headers['Content-Type']=response.headers.get('content-type');encoded=b64(new Uint8Array(await response.arrayBuffer()));
    } else if(body && !(body instanceof FormData)) {headers['Content-Type']='application/json';data=JSON.stringify(body);if(window.ContractMindNative)encoded=b64(new TextEncoder().encode(data));}
    let status, bytes, type;
    if(window.ContractMindNative) {
      const id=String(++serial);
      const reply=await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>{pending.delete(id);reject(new Error('请求超时，请稍后重试。'));},190000);
        pending.set(id,{resolve,reject,timer});
        window.ContractMindNative.request(id,method,'/api/v1'+path,JSON.stringify(headers),encoded||'');
      });
      status=reply.status;type=reply.type;bytes=unb64(reply.body||'');
      if(!status)throw new Error(reply.error||'无法连接服务器');
    } else {
      const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),190000);
      try {const response=await fetch(server+'/api/v1'+path,{method,headers,body:data,signal:controller.signal});status=response.status;type=response.headers.get('content-type');bytes=new Uint8Array(await response.arrayBuffer());}
      catch {throw new Error('无法连接服务器，请检查校园网和服务器地址。');}finally{clearTimeout(timer);}
    }
    if(status<200||status>=300) {
      if(status===401){token='';user=null;}
      let error;try{error=JSON.parse(new TextDecoder().decode(bytes));}catch{error={};}
      const failure=new Error(error.message||('请求失败（HTTP '+status+'）'));failure.status=status;throw failure;
    }
    if(binary)return new Blob([bytes],{type:type||'application/octet-stream'});
    return bytes.length?JSON.parse(new TextDecoder().decode(bytes)):null;
  }
  window.ContractMindApi={
    configure,request,get server(){return server;},get user(){return user;},get provider(){return provider;},get profiles(){return profiles;},
    setProvider(value){if(!['local','qwen','mock'].includes(value))throw new Error('模型类型无效');provider=value;},
    async login(username,password){const result=await request('/auth/login',{method:'POST',body:{username,password}});token=result.access_token;user=result.user;try{const catalog=await request('/llm/models');profiles=catalog.profiles;provider=catalog.default_provider||'local';modelSession=catalog.server_session_id||'';}catch(error){token='';user=null;throw error;}return user;},
    async logout(){try{if(token)await request('/auth/logout',{method:'POST'});}catch{/* Clear the local session even when the server is unavailable. */}finally{token='';user=null;profiles=[];modelSession='';}},
    receive(id,reply){const job=pending.get(id);if(job){clearTimeout(job.timer);pending.delete(id);job.resolve(reply);}}
  };
})();
