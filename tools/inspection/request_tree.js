"use strict";
const byId = id => document.getElementById(id);
const {traces, requests} = JSON.parse(byId("data").textContent);
const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const pretty = value => typeof value === "string" ? value : JSON.stringify(value, null, 2);
const tag = (v, cls="") => '<span class="tag '+cls+'">'+esc(v)+'</span>';
const block = (title, value, open=false) => value == null ? "" :
    '<details class="card"'+(open ? " open" : "")+'><summary>'+esc(title)+'</summary><pre>'+esc(pretty(value))+'</pre></details>';
const button = (label, target, cls="") => '<button class="'+cls+'" data-go="'+target+'">'+label+'</button>';
const groups = new Map(), branches = new Map(), manuals = new Map();
const match = new Map(), protocols = new Map();
let current = 0, position = 0, tab = "Messages";
const tokens = obj => JSON.stringify(obj).toLowerCase();
for (const [id, body] of Object.entries(requests)) match.set(id,tokens(body));
const text = traces.map((trace,i) => {
    if (!groups.has(trace.group)) groups.set(trace.group,[]);
    groups.get(trace.group).push(i);
    if (trace.group === "Manuals") manuals.set(trace.title,i);
    if(trace.group==="Transitions"){
        const j=trace.scenario.steps.length-1;
        const key=trace.turns[j].protocol;
        if(!protocols.has(key)) protocols.set(key,[]);
        protocols.get(key).push([i,j]);
    }
    trace.turns.forEach((turn,j) => {
        if (!turn.response) return;
        if (!branches.has(turn.request)) branches.set(turn.request,[]);
        branches.get(turn.request).push([i,j]);
    });
    return tokens(trace);
});
const target = (i,j) => i+"/"+j;
const final = i => target(i,Math.max(0,traces[i].turns.length-1));
const action = turn => {
    if (!turn.response) return "Request captured";
    const calls = turn.response.tool_calls;
    return calls?.length ? calls.map(c => c.function?.name || "?").join(" + ") : turn.response.finish || turn.response.code || "response";
};
function list(){
    const q = byId("search").value.trim().toLowerCase();
    const nav = byId("nav");
    let count = 0, html = "";
    for (const [name,ids] of groups) {
        const rows = ids.filter(i => !q || text[i].includes(q) || traces[i].turns.some(t => match.get(t.request).includes(q)));
        if (!rows.length) continue;
        count += rows.length;
        const open = q || rows.includes(current) || name === "Call stack";
        html += '<details'+(open?" open":"")+'><summary>'+esc(name)+' · '+rows.length+'</summary><div>';
        let section;
        for (const i of rows) {
            const tr = traces[i];
            if(name==="Transitions"){
                const frame=tr.turns[tr.scenario.steps.length-1].protocol;
                if(section!==frame){
                    if (section) html+="</div></details>";
                    section=frame;
                    const selected=protocols.get(frame).some(([id])=>id===current);
                    html+='<details'+(q||selected?" open":"")+'><summary>'+esc(frame)+'</summary><div>';
                }
            }
            const j = q && !tr.title.toLowerCase().includes(q) ? tr.turns.findIndex(t => match.get(t.request).includes(q)) : -1;
            const jump = j >= 0 ? target(i,j) : ["Call stack","Todo","Memory","Responses","Means"].includes(name) ? target(i,0) : final(i);
            html += button(esc(section ? tr.title.split(" → ").at(-1) : tr.title),jump,i===current?"active":"");
        }
        if (section) html+="</div></details>";
        html += '</div></details>';
    }
    nav.innerHTML = '<h4>'+count+' / '+traces.length+' traces</h4>'+html;
    nav.querySelector(".active")?.scrollIntoView({block:"nearest"});
}
function tree(trace){
    return trace.turns.map((turn,i) => {
        const label = "#"+turn.number+" · "+esc(turn.kind)+" → "+esc(action(turn));
        const caller = turn.stack.at(-1)?.caller;
        const status = turn.event?.status || "open boundary";
        const detail = (caller ? "From #"+caller+" · " : "") + status;
        return '<div style="padding-left:'+Math.min(turn.stack.length*16,112)+'px">'+
            button(label+"<small>"+esc(detail)+"</small>",target(current,i),"step "+(position===i?"active":""))+"</div>";
    }).join("");
}
function choices(turn){
    const cases = (branches.get(turn.request) || []).filter(([i,j]) => current!==i || position!==j);
    const sets = new Map();
    for (const [i,j] of cases) {
        const key = action(traces[i].turns[j]);
        if (!sets.has(key)) sets.set(key,[]);
        sets.get(key).push([i,j]);
    }
    let html = '<h4>Same encoded input · '+cases.length+'</h4>';
    if (!cases.length) return html+'<p>No other scripted response here.</p>';
    html += '<p>Open another trace at the identical request. Earlier events and external fixtures may differ.</p>';
    for (const [key,rows] of sets) {
        html += '<details><summary>'+esc(key)+' · '+rows.length+'</summary>';
        for(const [i,j] of rows){
            const tr = traces[i];
            html += button(esc(tr.group+" / "+tr.title+" · #"+(j+1)),target(i,j));
        }
        html += '</details>';
    }
    return html;
}
function related(turn){
    const cases=protocols.get(turn.protocol)||[];
    if(!cases.length) return "";
    return '<details><summary>Explore '+esc(turn.protocol)+' · '+cases.length+'</summary>'+
        '<p>First recorded example for this frame and input kind. Contents can differ.</p>'+
        cases.map(([i,j])=>button(esc(traces[i].title.split(" → ").at(-1)),target(i,j))).join("")+'</details>';
}
function side(tr,t){
    let html = '<h4>Call tree · '+tr.turns.length+' requests</h4>'+tree(tr);
    if(t) html += related(t);
    html += '<hr><h4>Trace boundary</h4>'+tag(tr.outcome||"—",tr.outcome==="blocked"?"bad":"");
    if (tr.turns.length && !tr.turns.at(-1).response) html += '<p>Script ends before the next model reply.</p>';
    if (tr.delivery.length) html += block("Delivery",tr.delivery,true);
    if (tr.notes.length) html += block("Ticket notes",tr.notes,true);
    if (t) {
        html += '<hr><h4>Response at #'+t.number+'</h4>'+block("Simulated model",t.response,true);
        if (!t.response) html += '<p>Awaiting a model response.</p>';
        if (t.event?.error) html += block("Hive error",t.event.error,true);
        if (t.stack.at(-1)?.caller) html += button("↖ Caller #"+t.stack.at(-1).caller,target(current,t.stack.at(-1).caller-1));
        const prior = tr.turns.slice(0,position).findLastIndex(r => r.kind===t.kind && r.stack.at(-1)?.kind===t.stack.at(-1)?.kind);
        if (prior>=0) html += button("↖ Same transition kind at #"+(prior+1),target(current,prior));
        html += '<hr>'+choices(t);
    }
    byId("side").innerHTML=html;
}
function messages(t,body){
    let html = "";
    const prev = traces[current].turns[position-1];
    if (prev) {
        html += block("Trigger · response at #"+prev.number,prev.response,true);
        if(prev.observation) html += block(prev.fixture?"External fixture · "+prev.fixture:"Hive tool result",prev.observation);
        if(prev.event?.return_to) html += block("Return to caller",prev.event.return_to,true);
        const during=traces[current].scenario.steps[position-1];
        if(during?.incoming) html += block("Incoming message",during.incoming,true);
        if (prev.event?.error) html += block("Previous error · executor",prev.event.error,true);
    }
    if(t.note || t.omitted || t.note_error) html += block("Checklist trigger",{match:t.note,omitted:t.omitted,error:t.note_error});
    for(const [i,message] of body.chat.messages.entries()){
        const {role,content,...rest} = message;
        html += '<section class="card"><div class="top line">'+tag((i+1)+" · "+role)+
            '<small>'+esc(message.tool_call_id || "")+'</small></div>';
        if (content != null) html += '<pre>'+esc(pretty(content))+'</pre>';
        if (Object.keys(rest).length) html += '<pre>'+esc(pretty(rest))+'</pre>';
        html += '</section>';
    }
    html += '<h2>Callable functions · '+t.offered.length+'</h2>';
    for (const {function:fn} of body.chat.tools){
        const i=manuals.get(fn.name);
        html += '<details class="card"><summary>'+esc(fn.name)+'</summary><pre>'+esc(pretty(fn))+'</pre>';
        if (i!=null) html += '<div class="top">'+button("Open manual trace · "+esc(fn.name), final(i),"slim")+'</div>';
        html += '</details>';
    }
    return html;
}
function events(tr,t){
    const next=tr.turns[position+1];
    return block("Simulated model output",t.response,true) +
        block("Dispatch · Hive",t.dispatch,true)+
        block(t.fixture?"Fixture · "+t.fixture:"In-memory tool result",t.observation,true)+
        block("Recorded practice · Hive",t.event,true)+
        (next ? button("Next request · #"+next.number+" · "+esc(next.kind),target(current,position+1),"green") :
        block("End of trace",{state:tr.outcome,notes:tr.notes,delivery:tr.delivery},true));
}
function show(){
    const tr=traces[current], t=tr.turns[position], body=t && requests[t.request];
    let html = '<div class="trail"><span>Direct ticket</span> / '+esc(tr.group)+' / '+(current+1)+'</div><h1>'+esc(tr.title)+'</h1>';
    if(t){
        const last=position===tr.turns.length-1;
        html += '<div class="controls row"><button id="prev" '+(!position?"disabled":"")+' data-go="'+target(current,position-1)+'">←</button>'+
            '<select aria-label="Captured request" id="turn">'+tr.turns.map((r,j) =>
                '<option value="'+j+'" '+(j===position?"selected":"")+'>'+("· ".repeat(r.stack.length))+"#"+r.number+" "+esc(r.kind)+" → "+esc(action(r))+'</option>').join("")+
            '</select><button id="next" class="green" '+(last?"disabled":"")+' data-go="'+target(current,position+1)+'">Next →</button></div>';
        html += '<div class="tabs row">'+["Messages","Execution","Chat JSON","Messages API","Fixtures"].map(k =>
            '<button data-tab="'+k+'" class="'+(tab===k?"active":"")+'">'+k+'</button>').join("")+'</div>';
        html += '<div class="row">'+tag("Frame "+t.stack.length)+tag(t.kind)+tag(t.request.slice(0,10))+
            (t.event?tag(t.event.status,t.event.error?"bad":""):"")+
            (t.window?tag((t.window.exact?"":"≈ ")+t.window.input_tokens+" / "+t.window.capacity+" tokens","warm"):"")+'</div>';
        if(tab==="Messages") html += messages(t,body);
        if(tab==="Execution") html += events(tr,t)+block("Stack",t.stack,true)+block("Window",t.window,true)+
            block("Checklist note match",t.note)+block("Note omitted",t.omitted);
        if(tab==="Chat JSON") html += block("Chat Completions · encoded body",body.chat,true);
        if(tab==="Messages API") html += block("Messages API · encoded alternative",body.messages,true);
    }else html += block("Blocked before model invocation",tr.notes,true);
    if(!t || tab==="Fixtures") html += block("Ticket script · --scenario",tr.scenario,true);
    html += '<p class="note">Offline replay · Hive assembles the requests, validates calls and routes returns. Model replies, vector values and external effects are fixtures. No provider, shell command or live ticket is used. An open boundary is a captured request with no scripted reply.</p>';
    byId("main").innerHTML=html;
    side(tr,t);
    byId("side").scrollTop=0;
    window.scrollTo(0,0);
}
function navigate(){
    const [i,j,view]=location.hash.slice(1).split("/");
    current=traces[Number(i)] ? Number(i) : 0;
    position=traces[current].turns[Number(j)] ? Number(j) : 0;
    tab=["Execution","Chat JSON","Messages API","Fixtures"].find(v=>encodeURI(v)===view)||"Messages";
    list();
    show();
}
function go(path,view="Messages"){
    byId("nav").classList.remove("visible");
    location.hash=path+"/"+view;
}
document.addEventListener("click",e=>{
    const b=e.target.closest("button");
    if(!b)return;
    if(b.id==="menu") byId("nav").classList.toggle("visible");
    if(b.dataset.tab) go(target(current,position),b.dataset.tab);
    if(b.dataset.go) {
        if(!b.closest("nav") && !b.id) byId("search").value="";
        go(b.dataset.go,b.id==="next"||b.id==="prev"?tab:"Messages");
    }
});
document.addEventListener("change",e=>{if(e.target.id==="turn") go(target(current,e.target.value),tab)});
byId("search").addEventListener("input",list);
window.addEventListener("hashchange",navigate);
navigate();
