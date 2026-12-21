import {useQuery} from "@tanstack/react-query";
export type Link = {
  backend: string;
  physical: boolean;
  connected: boolean;
  port: string | null;
  state: string;
  busy: boolean;
  selected?:string[];
  error: string | null;
};
type Device = { port: string; description: string; kind: string };
export async function read(path: string, options?: RequestInit) {
  const res = await fetch("/api/v1/" + path, options);
  const value = await res.json();
  if (!res.ok) throw Error(value.detail ?? "Runtime unavailable");
  return value;
}


export function useSerial(poll=false){
 const query=useQuery({queryKey:["serial-link"],retry:false,refetchInterval:poll?2500:false,queryFn:async({signal})=>{
 const [link,inventory]:[Link,{devices:Device[]}]=await Promise.all([read("connection",{signal}),read("devices",{signal})]);
 const ports=inventory.devices.filter(d=>(d.kind==="hid"||d.kind==="serial_port")&&d.port);
 return {link,ports,problem:inventory.devices.find(d=>d.kind==="usb_problem")?.description};
 }});
 const link=query.isError?undefined:query.data?.link;
 const ports=query.data?.ports??[];
 const open=!!(link?.physical && link.connected && link.port && ports.some(p=>p.port===link.port));
 const problem=query.isError?undefined:query.data?.problem;
 const label=query.isError?"Runtime unavailable":!link?"Checking LSC":open?(link.port?.startsWith("hid:")?"HID open · 0483:5750":"Serial open · "+link.port):link.connected?"LSC port missing":problem?"USB driver error":"LSC disconnected";
 return {link,ports,problem,open,label,refresh:query.refetch};
}
