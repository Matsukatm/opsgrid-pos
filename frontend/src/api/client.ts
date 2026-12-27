const BASE=import.meta.env.VITE_API_BASE_URL||'/api/v1';
let token:string|null=null; // memory only; refresh token is an httpOnly cookie
export const setToken=(t:string|null)=>{token=t};
export class ApiError extends Error{constructor(public status:number,message:string){super(message)}}
const send=(path:string,init:RequestInit)=>fetch(BASE+path,{...init,credentials:'include',
 headers:{'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{})}});
let refreshing:Promise<boolean>|null=null;
export const refresh=()=>refreshing??=send('/auth/refresh',{method:'POST'})
 .then(async r=>{if(!r.ok)return false;token=(await r.json()).access_token;return true})
 .catch(()=>false).finally(()=>{refreshing=null});
export async function api<T>(path:string,method='GET',body?:unknown):Promise<T>{
 if(!navigator.onLine)throw new ApiError(0,'You are offline. Nothing was saved.');
 const init={method,body:body===undefined?undefined:JSON.stringify(body)};
 let r=await send(path,init);
 if(r.status===401&&!path.startsWith('/auth/')){
  if(await refresh())r=await send(path,init);
  else window.dispatchEvent(new Event('session-expired'));
 }
 if(!r.ok){const d=await r.json().catch(()=>null);
  throw new ApiError(r.status,typeof d?.detail==='string'?d.detail:r.status===403?'You do not have permission for this.':'The request failed. Check the details and try again.');}
 return r.status===204?undefined as T:r.json();
}
