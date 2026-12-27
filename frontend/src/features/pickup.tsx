import {useForm} from 'react-hook-form';
import {zodResolver} from '@hookform/resolvers/zod';
import {z} from 'zod';
import {useMutation} from '@tanstack/react-query';
import {api} from '../api/client';
import {Field,Problem} from './ui';
const phone=z.string().transform(s=>s.replace(/[\s-]/g,'').replace(/^(\+?254|0)/,'+254'))
 .refine(s=>/^\+254[17]\d{8}$/.test(s),'Enter a Kenyan mobile number');
const schema=z.object({full_name:z.string().trim().min(2,'Enter your name'),phone,
 address:z.string().trim().min(5,'Enter the pickup location'),preferred_date:z.string().min(1,'Choose a date'),
 carpet_count:z.preprocess(v=>v===''?undefined:v,z.coerce.number().int().positive().optional()),instructions:z.string().optional()});
type V=z.infer<typeof schema>;
export function Pickup(){
 const {register,handleSubmit,formState:{errors}}=useForm<V>({resolver:zodResolver(schema)});
 const m=useMutation({mutationFn:(v:V)=>api<{reference:string}>('/public/pickup-requests','POST',v)});
 if(m.data)return <section><h1>Request received</h1><p>Your reference is <strong>{m.data.reference}</strong>. Our staff will confirm availability before anyone is sent.</p></section>;
 return <form noValidate onSubmit={handleSubmit(v=>m.mutate(v))}><h1>Request a carpet pickup</h1>
  <p>Submitting does not book a collection. We will contact you to confirm.</p>
  <Field label="Full name" {...register('full_name')} error={errors.full_name?.message}/>
  <Field label="Phone" type="tel" {...register('phone')} error={errors.phone?.message}/>
  <Field label="Pickup location" {...register('address')} error={errors.address?.message}/>
  <Field label="Preferred date" type="date" {...register('preferred_date')} error={errors.preferred_date?.message}/>
  <Field label="Number of carpets (optional)" type="number" min="1" {...register('carpet_count')} error={errors.carpet_count?.message}/>
  <Field label="Instructions (optional)" {...register('instructions')}/>
  <Problem error={m.error}/><button disabled={m.isPending}>Send request</button></form>;
}
