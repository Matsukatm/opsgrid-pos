import {type InputHTMLAttributes,forwardRef} from 'react';
export const Field=forwardRef<HTMLInputElement,InputHTMLAttributes<HTMLInputElement>&{label:string;error?:string}>(
 ({label,error,...p},ref)=><label>{label}<input ref={ref} aria-invalid={!!error} {...p}/>{error&&<span role="alert">{error}</span>}</label>);
export const Problem=({error,retry}:{error:Error|null;retry?:()=>void})=>error?<p role="alert">{error.message} {retry&&<button type="button" onClick={retry}>Try again</button>}</p>:null;
