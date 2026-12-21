import { readFile, cp, writeFile, rename } from 'node:fs/promises'
import { join, extname } from 'node:path'

const types = {
  '.js':'text/javascript', '.mjs':'text/javascript', '.html':'text/html; charset=utf-8',
  '.css':'text/css', '.woff2':'font/woff2', '.webp':'image/webp', '.svg':'image/svg+xml',
  '.ico':'image/x-icon', '.pmtiles':'application/octet-stream', '.pbf':'application/x-protobuf'
}
const inject = html => html.replace('</head>', '<script defer src="/xerxes.js"></script></head>')

export async function packageDashboard(web, out) {
  await rename(join(out,'index.html'),join(out,'operator.html'))
  await cp(join(web,'reference'),out,{recursive:true})
  await cp(join(web,'xerxes.js'),join(out,'xerxes.js'))
  const dashboard=inject(await readFile(join(out,'dashboard.html'),'utf8'))
  await writeFile(join(out,'index.html'),dashboard)
}

export function dashboard(web, built=false) {
  return async (req,res,next)=>{
    const url=new URL(req.url,'http://localhost')
    const path=url.pathname.replace(/\/$/,'') || '/'
    if(path==='/') return res.writeHead(302,{Location:'/dashboard'}).end()
    if(path==='/sign-in')return res.writeHead(302,{Location:'/dashboard#session-ended'}).end()
    if(/^\/operator(\/|$)/.test(path)){
      req.url=built?'/operator.html':'/index.html'
      return next()
    }
    let route=path==='/_next/image'?url.searchParams.get('url')||'':path.replaceAll('%20',' ')
    if(!/^\/(dashboard|robots|missions|maintenance|settings|alerts|map|_next|assets\/(robots|people|beacon)|favicon\.ico|icon\.svg|xerxes\.js)(\/|$)/.test(route)) return next()
    if(!/^\/[\w ./-]+$/.test(route)||route.includes('..'))return res.writeHead(400).end()
    if(!extname(route))route+='.html'
    try {
      let data=await readFile(join(web,built||route==='/xerxes.js'?'':'reference',route))
      if(route.endsWith('.html'))data=Buffer.from(inject(data.toString()))
      const headers={'Content-Type':types[extname(route)]||'application/octet-stream'}
      const range=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range||'')
      if(range){
        const start=Number(range[1]),end=Math.min(Number(range[2]||data.length-1),data.length-1)
        if(start>end)return res.writeHead(416).end()
        headers['Content-Range']=`bytes ${start}-${end}/${data.length}`
        data=data.subarray(start,end+1)
      }
      res.writeHead(range?206:200,headers).end(data)
    }catch{res.writeHead(404).end()}
  }
}
