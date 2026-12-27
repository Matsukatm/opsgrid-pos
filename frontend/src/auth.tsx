import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import {api,refresh,setToken} from './api/client';
export type Session={user:{name:string;permissions:string[]};modules:string[]};
type Ctx={session:Session|null;ready:boolean;login:(email:string,password:string)=>Promise<void>;logout:()=>Promise<void>};
const C=createContext<Ctx>(null!);
export const useAuth=()=>useContext(C);
const load=async():Promise<Session>=>{
 const [user,cap]=await Promise.all([api<Session['user']>('/auth/me'),api<{modules:string[]}>('/capabilities')]);
 return {user,modules:cap.modules};
};
export function AuthProvider({children}:{children:ReactNode}){
 const [session,set]=useState<Session|null>(null),[ready,setReady]=useState(false),qc=useQueryClient();
 const clear=()=>{setToken(null);qc.clear();set(null)};
 useEffect(()=>{refresh().then(async ok=>{if(ok)set(await load())}).catch(()=>{}).finally(()=>setReady(true));
  addEventListener('session-expired',clear);return()=>removeEventListener('session-expired',clear)},[]);
 const login=async(email:string,password:string)=>{
  const r=await api<{access_token:string}>('/auth/login','POST',{email,password});setToken(r.access_token);set(await load())};
 const logout=async()=>{try{await api('/auth/logout','POST')}finally{clear()}};
 return <C.Provider value={{session,ready,login,logout}}>{children}</C.Provider>;
}
