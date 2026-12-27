import {createRoot} from 'react-dom/client';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {BrowserRouter,Routes,Route,NavLink,Outlet,Navigate,useLocation} from 'react-router-dom';
import {AuthProvider,useAuth} from './auth';
import {Login} from './features/login';
import {Pickup} from './features/pickup';
import {Customers,CustomerDetail} from './features/customers';
import './styles.css';
const Public=()=><><header><strong>Business POS</strong><nav><NavLink to="/carpet-pickup">Carpet pickup</NavLink><NavLink to="/login">Staff sign in</NavLink></nav></header><main><Outlet/></main></>;
function Staff(){
 const {session,ready,logout}=useAuth(),{pathname}=useLocation();
 if(!ready)return <main>Loading…</main>;
 if(!session)return <Navigate to="/login" state={{from:pathname}} replace/>;
 const allowed=session.user.permissions.includes('customers.read');
 return <><header><strong>{session.user.name}</strong><nav>{allowed&&<NavLink to="/app/customers">Customers</NavLink>}<button onClick={logout}>Sign out</button></nav></header>
  <main>{allowed?<Outlet/>:<p>Your account cannot view customers.</p>}</main></>;
}
const client=new QueryClient();
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><AuthProvider><BrowserRouter><Routes>
 <Route element={<Public/>}><Route path="/carpet-pickup" element={<Pickup/>}/><Route path="/login" element={<Login/>}/></Route>
 <Route path="/app" element={<Staff/>}><Route path="customers" element={<Customers/>}/><Route path="customers/:id" element={<CustomerDetail/>}/></Route>
 <Route path="*" element={<Navigate to="/carpet-pickup" replace/>}/>
</Routes></BrowserRouter></AuthProvider></QueryClientProvider>);
if(import.meta.env.PROD&&'serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js');
