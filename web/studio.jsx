import React,{useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Room,RoomEvent} from 'livekit-client'

let root
window.unmountStudio=()=>{root?.unmount();root=null}
window.renderStudio=(el,props)=>{
 root=createRoot(el)
 root.render(props.report?<Review {...props}/>:<Dashboard {...props}/>)
}
function Wave(){
 return <svg className="wave" aria-hidden="true" viewBox="0 0 520 300">{Array.from({length:66},(_,i)=>{
 const h=6+Math.sin(i*.65)**2*30+Math.exp(-(((i-33)/15)**2))*(70+140*Math.sin(i*.18)**2)
 return <rect key={i} x={8*i} y={150-h/2+19*Math.sin(i*.19)} width={5.6} height={h} rx="3" fill={'hsl('+(7+i*.28)+' 95% '+(55+i*.15)+'%)'}/>
 })}</svg>
}
function Dashboard({data,details,all,setup,open,remove,history}){
 const [filter,setFilter]=useState('')
 const completed=data.sessions.filter(x=>x.score!==null)
 const stats=[['Completed',completed.length],['Questions answered',data.sessions.flatMap(s=>s.items).filter(x=>x.answer).length],['In progress',data.sessions.length-completed.length]]
 const visible=data.sessions.filter(s=>!filter||s.track===filter).slice(0,all?undefined:3)
 return <>{!all?<><section className="hero"><Wave/><div className="kicker">Interview studio</div>
 <h1>Ready to practice?</h1><p>Choose a track and get a study plan based on your answers.</p>
 <button className="primary" onClick={()=>setup(data.tracks.indexOf(data.focus))}>Start interview &nbsp; →</button></section>
 <div className="grid stats">{stats.map(([k,v])=><div className="card" key={k}><small>{k}</small><div className="stat">{v}</div></div>)}</div>
 <h2>Practice tracks</h2><div className="grid">{data.tracks.map((t,i)=><button key={t} className="card track" onClick={()=>setup(i)}><span className="symbol">{details[i][0]}</span><h3>{t} ↗</h3><small>{details[i][1]}</small></button>)}</div>
 <div className="row"><h2>Recent interviews</h2><button className="push" onClick={history}>View all →</button></div></>:<>
 <h1>Interview history</h1><label htmlFor="filter">Filter by track</label><select id="filter" value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All tracks</option>{data.tracks.map(t=><option key={t}>{t}</option>)}</select></>}
 {!visible.length&&<p>Your interviews will appear here.</p>}
 {visible.map(s=><div className="entry row" key={s.id}><div><strong>{s.track}</strong><small>{new Date(s.date).toLocaleString()}</small></div><span className="tag push">{s.score===null?s.step+' / '+s.items.length:s.score+'%'}</span><button className="outline" onClick={()=>open(s)}>{s.score===null?'Resume':'Report'} →</button>{all&&<button onClick={()=>remove(data.sessions.indexOf(s))}>Delete</button>}</div>)}
 <div className="row gap">{[data.semantic?'MiniLM + lexical retrieval':'Lexical retrieval',data.speech?'Whisper ready':'Browser speech',data.worker?'Celery worker configured':'Local processing'].map(t=><span key={t} className="tag">{t}</span>)}</div></>
}
function Review({report:s,home,again,replay}){
 const [only,setOnly]=useState(false)
 const weak=s.items.filter(x=>x.score<70)
 const tips=s.tips?.length?s.tips:weak.slice().sort((a,b)=>a.score-b.score).slice(0,3).map(x=>x.note)
 return <div className="narrow"><button className="back" onClick={home}>← Overview</button>
 <section className="hero"><div className="kicker">{s.track} · Session report</div><h1>{s.score}% average</h1><small>{s.items.filter(x=>x.answer).length} of {s.items.length} answered · {[...new Set(s.items.map(x=>x.mode))].join(' / ')}</small></section>
 <p>Skipped answers count as zero. Keyword scores measure term coverage. AI feedback can be wrong. Compare the references before relying on a score.</p>
 <div className="row"><button className="primary" onClick={again}>Practice again</button><button className="outline" onClick={()=>window.print()}>Print / Save PDF</button><button className="outline" id="replay" onClick={replay}>Listen to transcript</button></div>
 <h2 className="gap">Study plan</h2>{tips.length?tips.map((x,i)=><p key={i}><strong>Day {i+1}</strong> · {x}</p>):<p>Try a different track and explain each answer with an example.</p>}
 <h2 className="gap">Answer review</h2><label><input type="checkbox" checked={only} onChange={e=>setOnly(e.target.checked)}/> Show scores under 70% ({weak.length})</label>
 {s.items.map((x,i)=>only&&x.score>=70?null:<article className="card gap" key={i}>
 <p>{x.mode} · {x.score}%</p><h3>{i+1}. {x.q}</h3><div className="answer">{x.answer||'Skipped'}</div><p className="note gap">{x.note}</p>
 {!!x.sources?.length&&<details><summary>Study references</summary>{x.sources.map(r=><p key={r.id}><strong>{r.id}</strong> {r.method} · {r.body}</p>)}</details>}
 {!!x.trace?.length&&<details><summary>Agent activity · {x.trace.reduce((n,e)=>n+(e.ms||0),0)} ms</summary>{x.trace.map((e,j)=><div className="row" key={j}><span>{e.node}</span><small className="push">{e.action||e.ms+' ms'}</small></div>)}</details>}</article>)}</div>
}

let endRecording=null
window.stopLocal=()=>endRecording?.()
window.offlineSpeech=async (btn,box,live=false)=>{
 if(endRecording){endRecording();return}
 const old=btn.textContent
 const release=[]
 let stopped=false
 const stop=()=>{stopped=true;endRecording=null;btn.textContent=old;release.forEach(f=>f())}
 endRecording=stop
 const done=text=>{if(!stopped&&box.isConnected){if(text.trim())box.value=(box.value+' '+text).trim().slice(0,4000);else warn('No speech detected. Try again.')}stop()}
 btn.textContent='Connecting…'
 try{
 if(live){
   const ticket=await api('room',{})
   if(stopped)return
   const room=new Room()
   release.push(()=>room.disconnect())
   room.on(RoomEvent.DataReceived,(buf,participant,kind,topic)=>{if(topic==='transcript')done(new TextDecoder().decode(buf))})
   await room.connect(ticket.url,ticket.token)
   if(stopped)return room.disconnect()
   await room.localParticipant.setMicrophoneEnabled(true)
   if(stopped)return room.disconnect()
   btn.textContent='Listening · pause to finish'
   const timeout=setTimeout(()=>done(''),90000);release.push(()=>clearTimeout(timeout))
   return
 }
 const stream=await navigator.mediaDevices.getUserMedia({audio:true})
 release.push(()=>stream.getTracks().forEach(t=>t.stop()))
 if(stopped)return stop()
 const ctx=new AudioContext({sampleRate:16000})
 release.push(()=>ctx.close())
 const source=ctx.createMediaStreamSource(stream),processor=ctx.createScriptProcessor(2048,1,1)
 const chunks=[]
 let count=0,last=0
 btn.textContent='Listening · pause to finish'
 processor.onaudioprocess=async e=>{
   if(stopped)return
   const part=new Float32Array(e.inputBuffer.getChannelData(0))
   chunks.push(part);count+=part.length
   if(part.some(x=>Math.abs(x)>.035))last=count
   if(count<928000&&(last?count-last<25600:count<192000))return
   processor.disconnect();source.disconnect();stream.getTracks().forEach(t=>t.stop())
   if(!last)return done('')
   btn.textContent='Transcribing…'
   const wav=new ArrayBuffer(44+count*2),view=new DataView(wav)
   const str=(i,s)=>[...s].forEach((c,j)=>view.setUint8(i+j,c.charCodeAt(0)))
   str(0,'RIFF');view.setUint32(4,36+2*count,true);str(8,'WAVEfmt ');view.setUint32(16,16,true)
   view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,16000,true);view.setUint32(28,32000,true)
   view.setUint16(32,2,true);view.setUint16(34,16,true);str(36,'data');view.setUint32(40,count*2,true)
   let k=44
   for(const samples of chunks)for(const x of samples){view.setInt16(k,Math.max(-1,Math.min(1,x))*32767,true);k+=2}
   try{const res=await fetch('/api/speech',{method:'POST',body:wav});if(!res.ok)throw Error('Speech recognition failed');done((await res.json()).text)}
   catch(err){stop();warn(err.message)}
 }
 source.connect(processor);processor.connect(ctx.destination)
 }catch(err){stop();warn(err.message)}
}
