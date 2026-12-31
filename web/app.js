const $=id=>document.getElementById(id)
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
let voice=false
const details=[
 ['Py','Lists, objects and functions'],
 ['{ }','APIs, reliability and databases'],
 ['✳','Retrieval, agents and model quality'],
 ['◎','Teamwork, ownership and impact'],
 ['⌘','Python expressions and test cases'],
 ['>_','Write queries and run test cases']
]
let data,current,recording,timer
function show(html){
 window.stopLocal?.();window.unmountStudio?.()
 window.speechSynthesis?.cancel()
 recording?.abort()
 $('app').innerHTML=html
 $('error').textContent=''
 scrollTo(0,0)
}
function warn(message){
 $('error').textContent=message
 clearTimeout(timer)
 timer=setTimeout(()=>$('error').textContent='',6000)
}
async function api(path,body,method){
 const r=await fetch('/api/'+path,{method:method||(body?'POST':'GET'),headers:{'Content-Type':body instanceof File?'application/pdf':'application/json'},body:body instanceof File?body:JSON.stringify(body)})
 const result=await r.json()
 if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'Check your input and try again.')
 return result
}
window.onunhandledrejection=e=>warn(e.reason.message)
async function removeSession(i){
 if(confirm('Delete this interview and all its answers?')){
 await api('session/'+data.sessions[i].id,undefined,'DELETE')
 home(true)
 }
}
async function home(all=false){
 voice=false
 data=await api('home')
 $('profile').textContent=data.name||'Profile'
 $('mode').textContent=data.ai?'Offline AI ready':'Local practice'
 $('overview').className=all?'':'active'
 $('history').className=all?'active':''
 show('<div id="studio"></div>')
 window.renderStudio($('studio'),{data,details,all,setup,open:openSession,remove:removeSession,history:()=>home(true)})
}
const back='<button class="back" onclick="home()">← Overview</button>'
function setup(i){
 voice=false
 show(`<div class="narrow">${back}<h1>Set up your interview</h1><div class="card gap">
 <label for="track">Practice track</label><select id="track" onchange="configure()">${data.tracks.map((t,j)=>'<option '+(i===j?'selected':'')+'>'+esc(t)+'</option>').join('')}</select>
 <div id="personal"><p class="gap">Add project details to prioritize relevant topics. Past scores guide your next session.</p>
 <label for="pdf">Résumé PDF · up to 3 MB, first four pages</label><input id="pdf" type="file" accept=".pdf" onchange="readPDF(this)">
 <textarea id="resume" rows="4" maxlength="10000" placeholder="Or paste your skills and project experience"></textarea>
 <label for="job">Job description</label><textarea id="job" rows="3" maxlength="6000" placeholder="Paste the role requirements"></textarea>
 <label><input type="checkbox" id="ai" ${data.ai?'':'disabled'}> Use AI feedback ${data.ai?'':'(model not installed)'}</label>
 <small>Local practice checks keywords only. AI mode uses Qwen on this computer. Generating questions and reviews can take a minute on CPU.</small></div>
 <p class="gap">Answers are saved to your profile.</p><button id="begin" class="primary" onclick="begin()">Begin practice →</button></div></div>`)
 configure()
}
function configure(){$('personal').hidden=$('track').value.endsWith(' Lab')}
async function readPDF(input){
 if(!input.files.length)return
 $('begin').disabled=true
 try{$('resume').value=(await api('pdf',input.files[0])).text}
 finally{$('begin').disabled=false}
}
async function begin(){
 $('begin').disabled=true
 $('begin').textContent='Preparing interview…'
 try{openSession(await api('start',{track:$('track').value,resume:$('resume').value,job:$('job').value,ai:$('ai').checked}))}
 finally{if($('begin')){$('begin').disabled=false;$('begin').textContent='Begin practice →'}}
}
function openSession(s){
 current=s
 if(s.score!==null)return report(s)
 const q=s.items[s.step],py=s.track==='Python Lab',sql=s.track.endsWith(' Lab')
 show(`<div class="narrow">${back}<div class="row"><h2>${esc(s.track)}</h2><span class="push tag">Question ${s.step+1} of ${s.items.length}</span></div>
 <progress value="${s.step}" max="${s.items.length}"></progress>
 <div class="card"><div class="kicker">${q.follow?'Follow-up':sql?'Code challenge':s.ai?'AI review':'Local · keyword coverage'}</div>
 ${q.follow?'<p>Previous question · '+esc(s.items[s.step-1].q)+'</p>':''}
 <h2 id="question">${esc(q.q)}</h2>
 ${py?'<small>Python subset · One return expression. Use slicing, comparisons, +, −, %, one list comprehension, len, set, list, sum, sorted or reversed.</small>':sql?'<pre>candidates(name, score)\nAda  90   Sam  60   Jo  80   Tia  90</pre>':'<button class="outline" onclick="speak()">▷ Read aloud</button> <button class="outline" id="mic" onclick="dictate()">Dictate</button> <button id="voice" class="outline" onclick="toggleVoice()">Voice interview</button><p><small>Voice mode reads the question, listens and submits after a pause. Speech may use your browser’s online service.</small></p>'}
 <textarea aria-label="Answer" id="answer" rows="7" maxlength="4000" placeholder="${sql?'SELECT ...':'Type your answer here…'}"></textarea>
 <p id="output"></p><div class="row">${sql?'<button class="outline" onclick="testQuery()">Run '+(py?'tests':'query')+'</button>':''}<button id="skip" onclick="sendAnswer(true)">Skip</button><button class="primary push" id="submit" onclick="sendAnswer(false)">Submit answer →</button></div>
 <button id="fallback" hidden onclick="sendAnswer(false,'local')">Continue with local review</button></div>
 <p class="gap">Submitted answers are saved automatically. You can resume from History.</p></div>`)
 if(!sql&&data.speech){
   const controls=document.createElement('div')
   controls.className='row'
   $('answer').before(controls)
   for(const live of data.livekit?[false,true]:[false]){
     const btn=document.createElement('button')
     btn.className='outline'
     btn.textContent=live?'LiveKit room':'Offline Whisper'
     btn.onclick=()=>offlineSpeech(btn,$('answer'),live)
     controls.append(btn)
   }
   controls.insertAdjacentHTML('beforeend','<small>Pause to transcribe, then review before submitting.</small>')
 }
 if(py)$('answer').value='def solve('+(q.index?'nums':'words')+'):\n    return '
 if(sql)$('answer').style.fontFamily='Consolas,monospace'
 if(!sql&&voice)listenTurn()
}
function speak(){
 if(!window.speechSynthesis)return warn('Read aloud is unavailable in this browser.')
 speechSynthesis.cancel()
 speechSynthesis.speak(new SpeechSynthesisUtterance($('question').textContent))
}
function dictate(auto=false){
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
 if(!Speech)return warn('Dictation is unavailable. Try Chrome or type your answer.')
 if(recording)return recording.stop()
 window.speechSynthesis?.cancel()
 const box=$('answer'),mic=$('mic')
 recording=new Speech()
 recording.lang='en-US'
 recording.onresult=e=>{
    if(!box.isConnected)return
    box.value+=(box.value?' ':'')+e.results[0][0].transcript
    if(auto&&voice)sendAnswer(false)
 }
 recording.onerror=e=>{if(e.error!=='aborted')voice=false;if(e.error!=='aborted')warn('Microphone: '+e.error+'. You can type instead.')}
 recording.onend=()=>{recording=null;mic.textContent='Dictate'}
 recording.start()
 mic.textContent='Stop listening'
}
async function testQuery(){
 $('output').textContent=(await api('session/'+current.id+'/run',{step:current.step,answer:$('answer').value})).output
}
async function sendAnswer(skip,action='answer'){
 if($('submit').disabled)return
 const answer=skip?'':$('answer').value.trim()
 if(!skip&&!answer)return warn('Write an answer or choose Skip.')
 $('submit').disabled=true
 $('skip').disabled=true
 window.stopLocal?.()
 $('submit').textContent=current.ai?'Reviewing with local AI…':'Reviewing…'
 const session=current,box=$('answer')
 try{
 const result=await api('session/'+session.id+'/'+action,{answer,step:session.step})
 if(box.isConnected)openSession(result)
 }catch(e){
 if(!box.isConnected)return
 $('submit').disabled=false
 $('skip').disabled=false
 $('submit').textContent='Retry'
 $('fallback').hidden=!session.ai
 warn(e.message)
 }
}
function report(s){
 voice=false
 show('<div id="studio"></div>')
 window.renderStudio($('studio'),{report:s,home:()=>home(),again:()=>setup(data.tracks.indexOf(s.track)),replay})
}
home()
function toggleVoice(){
 if(voice){
   voice=false;window.speechSynthesis?.cancel();recording?.abort()
   $('voice').textContent='Voice interview'
 }else{
   if(!window.speechSynthesis||!(window.SpeechRecognition||window.webkitSpeechRecognition))return warn('Voice mode requires a supported browser such as Chrome.')
   voice=true;listenTurn()
 }
}
function listenTurn(){
 const el=$('voice')
 el.textContent='End voice mode'
 const u=new SpeechSynthesisUtterance($('question').textContent)
 u.onend=()=>{if(el.isConnected&&voice)dictate(true)}
 u.onerror=()=>{if(el.isConnected&&voice){toggleVoice();warn('Read aloud unavailable. Try Dictate.')}}
 speechSynthesis.cancel()
 speechSynthesis.speak(u)
}
function profile(){
 voice=false
 const history=data.sessions.filter(x=>x.score!==null)
 show(`<div class="narrow">${back}<h1>${esc(data.name||'Guest profile')}</h1>
 <section class="card gap">${data.name?'<button class="outline" onclick="auth(\'logout\')">Sign out</button>':`
 <p>Create an account to keep this browser’s guest history. Signing into another account leaves guest sessions behind.</p>
 <form onsubmit="event.preventDefault();auth('login')">
 <label for="handle">Username</label><input id="handle" required minlength="3" maxlength="30" autocomplete="username">
 <label for="pass">Password · at least 10 characters</label><input type="password" required id="pass" minlength="10" maxlength="128" autocomplete="current-password">
 <div class="row gap"><button type="button" class="primary" onclick="auth('register')">Create account</button><button class="outline">Sign in</button></div></form>`}
 <label for="focus">Preferred track</label><select id="focus" onchange="saveFocus()">${data.tracks.map(t=>'<option '+(t===data.focus?'selected':'')+'>'+esc(t)+'</option>').join('')}</select></section>
 <section class="card gap"><h2>Progress by track</h2>${history.length?'':'<p>Complete an interview to see progress.</p>'}${data.tracks.map(t=>{
 const group=history.filter(x=>x.track===t)
 if(!group.length)return ''
 const avg=Math.round(group.reduce((n,x)=>n+x.score,0)/group.length)
 return '<strong>'+esc(t)+'</strong> · '+group.length+' completed · '+avg+'% average<progress value="'+avg+'" max="100"></progress>'
 }).join('')}</section></div>`)
}
async function auth(action){
 await api('account/'+action,action==='logout'?{}:{name:$('handle').value,password:$('pass').value})
 await home()
}
async function saveFocus(){
 await api('focus/'+encodeURIComponent($('focus').value),{})
 data.focus=$('focus').value
}
function replay(){
 if(!window.speechSynthesis)return warn('Speech playback is unavailable.')
 const button=$('replay')
 if(button.textContent==='Stop playback'){
    speechSynthesis.cancel()
    button.textContent='Listen to transcript'
    return
 }
 const lines=current.items.flatMap((x,i)=>['Question '+(i+1)+'. '+x.q,x.answer||'Skipped'])
 button.textContent='Stop playback'
 function next(){
   if(!button.isConnected||button.textContent==='Listen to transcript')return
   if(!lines.length){button.textContent='Listen to transcript';return}
   const u=new SpeechSynthesisUtterance(lines.shift())
   u.onend=next
   u.onerror=()=>button.textContent='Listen to transcript'
   speechSynthesis.speak(u)
 }
 next()
}
