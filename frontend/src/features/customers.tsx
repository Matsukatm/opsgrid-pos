import {useState} from 'react';
import {useForm} from 'react-hook-form';
import {useMutation,useQuery,useQueryClient} from '@tanstack/react-query';
import {Link,useParams} from 'react-router-dom';
import {api} from '../api/client';
import {Field,Problem} from './ui';
type Customer={id:string;name:string;phone:string;email?:string};
type Page={items:Customer[];total:number};
export function Customers(){
 const [q,setQ]=useState(''),[page,setPage]=useState(1),qc=useQueryClient();
 const list=useQuery({queryKey:['customers',q,page],queryFn:()=>api<Page>(`/customers?search=${encodeURIComponent(q)}&page=${page}&page_size=20`)});
 const {register,handleSubmit,reset}=useForm<Omit<Customer,'id'>>();
 const add=useMutation({mutationFn:async(v:Omit<Customer,'id'>)=>{
   const dup=await api<Page>(`/customers?search=${encodeURIComponent(v.phone)}&page_size=1`);
   if(dup.total&&!confirm(`${dup.items[0].name} may already use this phone. Save anyway?`))return null;
   return api<Customer>('/customers','POST',{...v,email:v.email||null})},
  onSuccess:c=>{if(c){reset();qc.invalidateQueries({queryKey:['customers']})}}});
 return <><h1>Customers</h1>
  <Field label="Search by name, phone or reference" value={q} onChange={e=>{setQ(e.target.value);setPage(1)}}/>
  {list.isPending&&<p>Loading customers…</p>}<Problem error={list.error} retry={()=>list.refetch()}/>
  <ul>{list.data?.items.map(c=><li key={c.id}><Link to={c.id}>{c.name}</Link> <span>{c.phone}</span></li>)}</ul>
  {list.data?.total===0&&<p>No customers found. Add one below.</p>}
  <button disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button> <button disabled={!list.data||page*20>=list.data.total} onClick={()=>setPage(page+1)}>Next</button>
  <form onSubmit={handleSubmit(v=>add.mutate(v))}><h2>Add customer</h2>
   <Field label="Name" required {...register('name')}/><Field label="Phone" type="tel" required {...register('phone')}/>
   <Field label="Email (optional)" type="email" {...register('email')}/>
   <Problem error={add.error}/><button disabled={add.isPending}>Save customer</button></form></>;
}
export function CustomerDetail(){
 const {id}=useParams();
 const c=useQuery({queryKey:['customers',id],queryFn:()=>api<Customer>(`/customers/${encodeURIComponent(id!)}`)});
 if(c.isPending)return <p>Loading customer…</p>;
 if(c.error)return <Problem error={c.error} retry={()=>c.refetch()}/>;
 return <><h1>{c.data.name}</h1><p><a href={`tel:${c.data.phone}`}>{c.data.phone}</a></p><p>{c.data.email}</p></>;
}
