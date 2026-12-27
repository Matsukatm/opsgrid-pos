import {useForm} from 'react-hook-form';
import {useMutation} from '@tanstack/react-query';
import {Navigate,useLocation} from 'react-router-dom';
import {useAuth} from '../auth';
import {Field,Problem} from './ui';
export function Login(){
 const {session,login}=useAuth(),from=useLocation().state?.from||'/app/customers';
 const {register,handleSubmit}=useForm<{email:string;password:string}>();
 const m=useMutation({mutationFn:(v:{email:string;password:string})=>login(v.email,v.password)});
 if(session)return <Navigate to={from} replace/>;
 return <form onSubmit={handleSubmit(v=>m.mutate(v))}><h1>Staff sign in</h1>
  <Field label="Email" type="email" required {...register('email')}/>
  <Field label="Password" type="password" required {...register('password')}/>
  <Problem error={m.error}/><button disabled={m.isPending}>Sign in</button></form>;
}
