"use strict";
const hiveSettings=Object.freeze(JSON.parse(document.documentElement.dataset.settings));
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");

function banner(message=""){
    $("banner").textContent=message;
    $("banner").hidden=!message;
}
async function api(id,input={}){
    const headers={"Content-Type":"application/yaml"};
    if(id==="library-control"&&input.section==="knowledge"&&input.change?.action==="save")
        headers["X-Hive-Transfer"]="knowledge";
    const response=await fetch("/api/rpc/demand_engine/run",{
        method:"POST", cache:"no-store", headers,
        body:JSON.stringify({id,input})
    });
    if(response.status===401 && !$("login")) location.replace("/login.html"+location.hash);
    const body=jsyaml.load(await response.text(),{schema:jsyaml.JSON_SCHEMA});
    const result=body?.result?.result ?? body?.result ?? body;
    if(!response.ok || body?.ok===false || result?.ok===false){
        const error=Error(body?.error?.message || body?.error || result?.error || body?.code || response.statusText);
        error.code=body?.code||result?.code;
        throw error;
    }
    return result;
}
function handle(fn){
    return async event=>{
        event?.preventDefault();
        banner();
        try{ await fn(event); }catch(e){
            document.body.classList.remove("booting");
            banner(e.message);
        }
    };
}
function cookie(token){
    document.cookie="hive_token="+encodeURIComponent(token)+"; Path=/; SameSite=Strict"+
        (location.protocol==="https:"?"; Secure":"")+(token?"":"; Max-Age=0");
    localStorage.removeItem("ai_new_token");
}
function signIn(){
    $("login").querySelector("i").innerHTML=icon("hive");
    $("login").onsubmit=handle(async e=>{
        const form=e.target, button=form.querySelector("button");
        button.disabled=true;
        try{
            const r=await api("auth-login",Object.fromEntries(new FormData(form)));
            if(!r.token) throw Error("No session issued.");
            cookie(r.token);
            location.replace("/"+location.hash);
        }finally{button.disabled=false;}
    });
}
const json=value=>{
    if(typeof value!=="string")return value;
    try{return JSON.parse(value);}catch{return value;}
};
function fold(label,path,contents,style="",open=false,ref=""){
    return '<details class="'+style+'"'+(open?" open":"")+'><summary><b>'+esc(label)+'</b>'+
        (path?'<small>'+esc(path)+'</small>':"")+'</summary>'+(ref?'<code>'+esc(ref)+'</code>':"")+contents+'</details>';
}
function piece(label,path,value,style="",open=true,ref=""){
    const text=typeof value==="string"?value:JSON.stringify(value,null,2)??"";
    const raw='<div class="value" dir="auto">'+esc(text).replaceAll("\r","&#13;")+'</div>';
    const long=Array.from(text).length>hiveSettings.value_fold_chars||text.split("\n").length>hiveSettings.value_fold_lines;
    return fold(label,path,raw,"piece "+style,open&&!long,ref);
}
function modelText(value){
    const data=json(value);
    if(data&&Object.keys(data).length===1){
        if(typeof data.reply==="string")return piece("Reply","",data.reply,"user")+
            piece("Original model output","",value,"",false);
        if(Array.isArray(data.calls)&&data.calls.length&&data.calls.every(call=>
                typeof call?.name==="string"&&call.arguments&&typeof call.arguments==="object")){
            return data.calls.map((call,i)=>piece("Requested "+call.name,"calls["+i+"]",call.arguments,"call",
                JSON.stringify(call.arguments).length<=hiveSettings.intent_fold_chars)).join("")+
                piece("Original model output","",value,"",false);
        }
    }
    return piece("Model text","",value);
}
const fromRound=n=>n?"Round "+n+" · ":"";
const checklistNoteTitle="Skills · optional references";
const ticketPathsTitle="Chat Files · paths at request start";
function systemSections(d,value,index){
    const o=d.origins||{};
    const ends=o.system_ends,order=o.system_order;
    if(typeof value!=="string"||!Array.isArray(order)||ends?.length!==order.length)return [];
    const split=o.system_split?order.indexOf(o.system_split)+1:0;
    if(index>Number(Boolean(split)))return [];
    const first=index?split:0,offset=first?ends[first-1]:0,last=!index&&split?split:order.length;
    const chars=Array.from(value);
    if(ends[last-1]-offset!==chars.length||ends.some((e,i)=>!Number.isInteger(e)||e<(ends[i-1]||0)))return [];
    const sources={base:"How Hive works",rules:d.decision_mode==="json_schema"?"Response format and tool signatures":"Response rules",state:"Current task and workspace",
        tools:o.parts?"Tool discovery":"Round instruction",
        notes:"System notices",
        guidance:"Guidance for this turn"};
    const selected=selectedTools(d);
    if(selected.length)sources.tools+=" · Selected "+selected.join(", ");
    return order.slice(first,last).map((key,j)=>{
        const i=j+first;
        return {title:sources[key]||key,text:chars.slice((ends[i-1]||0)-offset,ends[i]-offset).join("")};
    }).filter(row=>row.text);
}
function systemRows(d,value,path,index=0){
    const rows=systemSections(d,value,index);
    if(!rows.length)return piece("System prompt",path,value,"",false);
    const system=rows.map(({title,text})=>piece(title,"",text,"",false)).join("");
    return fold(index?"Current system context":"System prompt",path,system,"group");
}
const toolReasonLabels={
    direct:"Direct tool",selected:"Automatic match",checklist_index:"Checklist for Note",
    entry_selection:"Match retained from this Todo's entry",
    active_checklist:"Active Checklist step",reflection:"Private reflection",lookup:"Offered by an explicit lookup",
    lookup_action:"Action from an explicit lookup",previous_lookup:"Action kept from the previous lookup",
    recent_tool:"Recently loaded or used in this Todo",
    failed_call:"Failed call",unconfirmed_call:"Unconfirmed result",receipt_action:"Action from a receipt",workspace_file:"Publish workspace files",
    search_reader:"Read search results",argument_reader:"Read archived arguments",
    manager:"Manage a returned tool",result_reader:"Read a tool result",
    published_file:"Reader for a published file",cursor:"Continue a paged result",memory_search:"Reader for a Memory receipt",
    ticket_files:"Chat files at request start",inventory_error:"File listing unavailable",conversation:"Read prior turns",
    conversation_index:"Read a visible conversation index",memory_index:"Read visible Memory",window:"Read archived input",
    registered:"Bound command receipt",correction:"Kept for correction",requested:"Named in a rejected call",
    requested_action:"Requested action",rejection:"Inspect a rejection",required:"Required before completion",
    frame:"Grant in this Todo",directory:"Discovery directory",lookup_reference:"Search result"
};
function toolReasons(d,name,section="tools"){
    const table=d.origins?.[section];
    const reasons=table&&Object.hasOwn(table,name)?table[name]:null;
    if(!Array.isArray(reasons))return [];
    const valid=r=>r&&typeof r==="object"&&!Array.isArray(r)&&typeof r.kind==="string"&&
        Object.hasOwn(toolReasonLabels,r.kind)&&
        ["number","search","candidate","index"].every(k=>!(k in r)||Number.isSafeInteger(r[k])&&r[k]>0)&&
        ["operation","invocation","action"].every(k=>!(k in r)||typeof r[k]==="string"&&r[k].length>0);
    return reasons.every(valid)?reasons:[];
}
function toolReason(reason,lookup){
    const fields=[toolReasonLabels[reason.kind]||"Source not recorded"];
    if(reason.kind==="selected"){
        const backend=lookup?.rerank?.backend;
        if(backend==="vector")fields[0]="Vector match";
        if(backend==="chat")fields[0]="Chat selector match";
    }
    if(reason.index)fields[0]+=" "+reason.index;
    if(reason.action)fields.push("Action "+reason.action);
    if(reason.candidate)fields.push("Candidate "+reason.candidate);
    if(reason.operation)fields.push(reason.operation);
    if(reason.invocation)fields.push("Receipt "+reason.invocation);
    if(reason.search)fields.push("Search "+reason.search);
    return fields.join(" \u00b7 ");
}
function toolRow(d,tool,i){
    const fn=tool.function?.name??tool.name;
    const reasons=toolReasons(d,fn);
    const label=reasons.map(r=>fromRound(r.number)+toolReason(r,d.tool_lookup)).join(" / ")||"Source not recorded";
    return piece(fn+" \u00b7 "+label,"tools["+i+"]",tool,reasons.some(r=>r.kind==="selected")?"recall schema":"schema",false);
}
function messageRows(d,list,system,split=-1,tools=""){
    const o=d.origins||{},input=d.input?.messages||[];
    const handoff=o.state?.handoff_from;
    const user=o.system_split?2:1;
    let cursor=system!=null?user:0;
    function matches(m,role){
        const k=input.findIndex((a,j)=>j>=cursor&&role===a.role&&(!m.tool_call_id||a.tool_call_id===m.tool_call_id));
        if(k>=0)cursor=k+1;
        return k;
    }
    const byId=new Map();
    const rows=list.map((m,i)=>{
        const path="messages["+i+"] · "+m.role;
        if(m.role==="user"&&Array.isArray(m.content)){
            return m.content.map(block=>{
                if(block.type!=="tool_result")return piece(block.type==="text"?(handoff?"Handoff from #"+handoff:"User input"):"Input block",path,block.text??block);
                const call=byId.get(block.tool_use_id);
                const src=o.messages?.[matches({tool_call_id:block.tool_use_id},"tool")]||{};
                const name=call?.name||src.operation||"Tool";
                return piece(fromRound(src.returned||call?.number||src.number)+name+(src.rejected?" · not executed":" result"),path,block.content,
                    src.rejected||block.is_error?"bad":"result",false,block.tool_use_id);
            }).join("");
        }
        const k=matches(m,m.role);
        const src=o.messages?.[k]||{};
        const plain=typeof m.content==="string"&&Object.keys(m).every(key=>["role","content","tool_call_id","tool_name"].includes(key));
        const text=plain?m.content:m;
        if(m.role==="system")return systemRows(d,text,path,i);
        const spans=k===user?o.parts:src.parts;
        if(m.role==="user"&&plain&&spans?.length&&text===input[k].content){
            const chars=Array.from(text);
            let offset=0;
            const latest=spans.findLast(part=>part.kind==="result");
            const rows=spans.map(part=>{
                const content=chars.slice(offset,offset+=part.length).join("");
                const labels={
                    input:handoff?"Handoff assignment":part.number?"Todo input":"User input",
                    evidence:part.name?"Execution receipt · "+part.name:"No operation ran",
                    memory_quote:"Memory · earlier practices",
                    knowledge_quote:"Knowledge · project documents",
                    checklist_notes:checklistNoteTitle,
                    ticket_paths:ticketPathsTitle,
                    proposal:"Proposed Todo "+(part.slot+1),
                    proposed_done:"Proposed Done · pending review",
                    rejected_output:"Rejected submission · not executed",
                    diagnostic:part.submitted?"Rejected submission":"Rejection reason",
                    return_guide:"Hive · return guidance",
                    response_format:"Hive response format",
                    pointer:"Archived input",
                    received:"Received from sibling Todo "+(part.slot+1)+" · reply",
                    assignment:"Your assignment to Todo "+(part.slot+1),
                    done:"Child Todo "+(part.slot+1)+" · reply",
                    result:"Tool "+(part.slot+1)+" · "+part.name+(part.outcome_unknown?" unconfirmed":part.ok?" returned":" failed")
                };
                const label=fromRound(part.number)+(labels[part.kind]||part.kind);
                const back=part.number&&part.number!==d.practice_id?jump(part.number,"Source"):"";
                if(part.kind==="memory_quote")return memoryRows(d,content,label);
                if(part.kind==="knowledge_quote")return piece(label,path,content,"recall",false);
                if(part.kind==="checklist_notes")return piece(label,path,content,"recall noteList",false);
                const style=part.kind==="input"?"user":part.kind==="result"&&!part.ok&&!part.outcome_unknown?"bad":part.kind==="memory_quote"||part.kind==="result"&&part.name==="memory"?"recall":"result";
                const text='<div class="value" dir="auto">'+esc(content).replaceAll("\r","&#13;")+'</div>';
                return fold(label,path,text+back,"piece "+style,(part.kind==="input"||part===latest)&&content.length<=hiveSettings.input_fold_chars);
            });
            if(offset===chars.length)return rows.join("");
        }
        if(m.role==="user"&&k===user&&handoff)return piece("Handoff from #"+handoff,path,text,"user");
        if(m.role==="user"&&k===user&&o.caller){
            const label=fromRound(o.caller)+(o.task==="memory"?"Memory query":"Delegated task");
            if(plain&&o.evidence_start&&!o.shortened&&text===input[k].content){
                const parts=Array.from(text);
                return piece(label,path,parts.slice(0,o.evidence_start).join(""))+
                    piece(fromRound(o.caller)+"Recalled memory",path,parts.slice(o.evidence_start).join(""),"recall");
            }
            return piece(label,path,text);
        }
        if(m.role==="user"){
            const label=(src.origin||(k===user?o.entry:null))==="assignment"?"Assignment":"User input";
            return piece(label+(k===user&&o.shortened?" · Window reference":""),path,text,"user");
        }
        if(m.role==="assistant"&&k<0&&plain&&text==="\n"&&i===list.length-1){
            return piece("Ollama final channel prefill",path,JSON.stringify(text),"prior");
        }
        if(m.role==="assistant"){
            const calls=m.tool_calls||(Array.isArray(m.content)?m.content.filter(b=>b.type==="tool_use")
                .map(b=>({id:b.id,function:{name:b.name}})):[]);
            for(const call of calls)if(call.id)byId.set(call.id,{name:call.function?.name,number:src.number,index:i});
            const names=calls.map(c=>c.function?.name).filter(Boolean);
            const title=fromRound(src.number)+(names.length?(src.rejected?"Rejected proposal · ":"Model called ")+names.join(", "):"Model output");
            return piece(title,path,m,"prior",false,calls.map(c=>c.id).filter(Boolean).join(", "));
        }
        if(m.role==="tool"){
            const call=byId.get(m.tool_call_id);
            const name=call?.name||src.operation||m.tool_name||m.name||"Tool";
            if(src.rejected)return piece(fromRound(src.number)+name+" · not executed",path,text,"bad",true,m.tool_call_id);
            const label=src.returned?"Child result":src.outcome_unknown?name+" unconfirmed":src.error?"Hive error":name+" result";
            const at=src.returned||call?.number||src.number;
            return piece(fromRound(at)+label,path,text,src.error?"bad":name==="means"?"recall":"result",Boolean(src.error),m.tool_call_id);
        }
        return piece("Request",path,m);
    });
    if(tools)rows.splice(split,0,tools);
    return rows.join("");
}
function inputView(d,body,response){
    const messages=body.messages||[];
    const split=messages.findIndex(m=>m.role!=="system");
    const base=body.system!=null?systemRows(d,body.system,"system"):"";
    const label=body.native?"Machine-readable tool schemas":"Native tool definitions";
    const native=body.tools?.length?fold(label,"tools",body.tools.map((tool,i)=>toolRow(d,tool,i)).join(""),"group"):"";
    const tools=methodLinks(d)+native;
    const rows=base+messageRows(d,messages,body.system,split<0?messages.length:split,tools);
    if(!body.native)return rows;
    const first=typeof response==="string"?json(response.trimStart().split("\n",1)[0]):null;
    const prompt=first?.decoder_request?.prompt;
    const recorded=typeof prompt==="string"&&prompt.trim()?
        piece("Recorded decoder prompt","decoder_request.prompt",prompt,"decoderPrompt",false):
        '<small>Decoder prompt not recorded</small>';
    return recorded+'<div class="reading">Adapter request</div>'+rows;
}
function responseBlocks(frames,structured){
    const blocks=new Map();
    for(const event of frames){
        if(Array.isArray(event?.content))event.content.forEach((item,i)=>blocks.set(i,{...item}));
        if(event?.type==="content_block_start")blocks.set(event.index,{...event.content_block});
        if(event?.type!=="content_block_delta")continue;
        const delta=event.delta||{};
        const block=blocks.get(event.index);
        if(!block)continue;
        for(const key of ["text","thinking","partial_json"]){
            if(typeof delta[key]==="string")block[key]=(block[key]||"")+delta[key];
        }
    }
    let calls=0;
    return [...blocks.keys()].sort((a,b)=>a-b).map(index=>{
        const block=blocks.get(index);
        if(block.type==="text")return structured?modelText(block.text):piece("Assistant","",block.text);
        if(block.type==="thinking")return piece("Reasoning","",block.thinking,"",false);
        if(block.type==="tool_use")return piece("Requested "+block.name,"Call "+(++calls),block.partial_json??block.input,"call",true,block.id);
        return piece("Response block","",block,"",false);
    }).join("");
}
function outputView(d,wire){
    const values=[];
    const raw=wire?.response;
    const lines=typeof raw==="string"?raw.split(/\r?\n/).filter(s=>s.trim()):[];
    const request=json(wire?.request);
    const structured=request?.format||request?.response_format||d.decision_mode==="json_schema";
    const ollama=json(lines[0])?.message && request?.options?.num_ctx;
    const frames=ollama?
        lines.map(line=>json(line)).filter(item=>item?.message).map(item=>({choices:[{delta:item.message}]})):
        lines.some(s=>s.startsWith("data:"))?lines.filter(s=>s.startsWith("data:")).map(s=>json(s.slice(5).trim())):[json(raw)];
    const blocks=responseBlocks(frames,structured);
    if(blocks)return blocks;
    const choices=new Map();
    for(const frame of frames){
        for(const choice of frame?.choices||[]){
            const block=choice.message||choice.delta;
            if(!block)continue;
            const key=choice.index??0;
            if(!choices.has(key))choices.set(key,{});
            const current=choices.get(key);
            for(const [name,value] of Object.entries(block)){
                if(name==="tool_calls"&&Array.isArray(value)){
                    const calls=current.tool_calls??=[];
                    if(ollama){calls.push(...value);continue;}
                    value.forEach((v,i)=>{
                        const item=calls[v.index??i]??={};
                        for(const [field,data] of Object.entries(v)){
                            if(field==="index")continue;
                            if(field!=="function"){item[field]=data;continue;}
                            const fn=item.function??={};
                            for(const [k,x] of Object.entries(data||{}))
                                fn[k]=k==="arguments"&&typeof x==="string"?(fn[k]||"")+x:x;
                        }
                    });
                }else if(value!=null){
                    current[name]=name!=="role"&&typeof value==="string"?(current[name]||"")+value:value;
                }else if(!(name in current))current[name]=null;
            }
        }
    }
    for(const msg of choices.values()){
        for(const [key,value] of Object.entries(msg)){
            if(key==="role"||value==null||value==="")continue;
            if(key==="tool_calls"&&Array.isArray(value)){
                for(const [position,call] of value.entries()){
                    if(!call)continue;
                    const fn=call.function;
                    values.push(fn?piece("Tool call · "+fn.name,"Call "+(position+1)+" · arguments",fn.arguments,"call",true,call.id):piece("Model","tool_calls",call));
                }
            }else if(key==="content"){
                values.push(structured?modelText(value):piece("Assistant","",value));
            }else if(key==="thinking"||key==="reasoning_content"){
                values.push(piece("Reasoning",key,value,"",false));
            }else values.push(piece("Model",key,value));
        }
    }
    if(values.length)return values.join("");
    if(choices.size)return piece("Model","assistant",Array.from(choices.values()));
    if(raw)return piece("Provider","response",raw);
    return esc(d.status==="doing"?"Waiting for the model…":d.error||"No recorded response.");
}

const paths={
 clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
 chat:"M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 3v-3a2 2 0 0 1-1-2V6a2 2 0 0 1 2-2z",
 pulse:"M2 12h5l3-8 4 16 3-8h5",chevron:"m6 9 6 6 6-6",
 account:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM6 18a7 7 0 0 1 12 0",
 books:"M3 4h4v16H3zM10 4h3v16h-3zM15 5l3-1 4 15-3 1z",
 copy:"M9 9h11v12H9a2 2 0 0 1-2-2V11a2 2 0 0 1 2-2ZM4 15V5a2 2 0 0 1 2-2h10v3",
 download:"M12 3v11m-4-4 4 4 4-4M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3",
 nodes:"M3 4h18v6H3zM3 14h18v6H3zM7 7h1m-1 10h1",
 alert:"M12 3 2 21h20z M12 9v5m0 3v.1",
 grid:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",more:"M5 12h.1M12 12h.1M19 12h.1",plus:"M12 4v16M4 12h16",settings:"M4 7h9m4 0h3M4 17h3m4 0h9M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
 hive:"M12 2 21 7v10l-9 5-9-5V7z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v5",
 new:"M12 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-6M9 15l1-4L19 2l3 3-9 9z",
 side:"M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16",
 search:"M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5",
 folder:"M3 7a2 2 0 0 1 2-2h5l2 2h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2z",
 list:"M9 6h12M9 12h12M9 18h12M2 5l2 2 2-3M2 11l2 2 2-3M2 17l2 2 2-3",
 refresh:"M21 11a9 9 0 1 0-2 7M21 4v7h-7", close:"M6 6l12 12M6 18 18 6",
 model:"M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5",
 up:"M12 20V4m-7 7 7-7 7 7",down:"M12 4v16m-7-7 7 7 7-7",
 back:"m15 5-7 7 7 7",forward:"m9 5 7 7-7 7",
 file:"M6 3h8l5 5v13H6zM14 3v5h5M9 13h7M9 17h5"
};
const icon=name=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[name]+'"/></svg>';
const state={id:"",tickets:[],timeline:null,number:0,version:0};
let sending=false,refreshing=false,revision=0,drawn="",lastDetail="",lastFiles="",listVersion=0;
let storedDrafts={};
try{storedDrafts=JSON.parse(sessionStorage.getItem("hive.drafts")||"{}")||{};}catch{}
const drafts=new Map(Object.entries(storedDrafts)),mobile=matchMedia("(max-width:"+hiveSettings.mobile_px+"px)");
const project=()=>$("project").value;
const draftKey=()=>state.id||"new/"+state.project;
const capacity=n=>n?(n%1024===0?n/1024+"K":n.toLocaleString()):"";
const setURL=()=>routeURL();
const overlay=matchMedia("(max-width:"+hiveSettings.medium_px+"px)");
function syncLayers(){
    const front=overlay.matches&&!$("detail").hidden;
    document.querySelector("main").inert=front||document.body.classList.contains("nav-open");
    $("side").inert=front;
    if(front&&!$("detail").contains(document.activeElement))$("close").focus();
}
function sidebar(open){
    document.body.classList.toggle("nav-open",open&&mobile.matches);
    document.body.classList.toggle("folded",!open&&!mobile.matches);
    $("veil").hidden=!open||!mobile.matches;
    $("open").setAttribute("aria-expanded",String(open));
    syncLayers();
    if(open)$("tickets").querySelector(".ticket.on")?.scrollIntoView({block:"nearest"});
}
function closeMobileDrawer(){
    if(mobile.matches&&document.body.classList.contains("nav-open"))sidebar(false);
}
function searchFields(t){
    return [["Title",t.title||t.name],["ID",t.id],["Request",t.goal],["Summary",t.summary],["Note",t.workspace_note],["Path",t.root]];
}
function matchingField(t,q){
    return q&&searchFields(t).find(([,s])=>typeof s==="string"&&s.toLowerCase().includes(q));
}
const titleSegments=new Intl.Segmenter(undefined,{granularity:"grapheme"});
function highlightedExcerpt(text,query,context){
    const start=text.toLowerCase().indexOf(query),limit=start+query.length;
    let cursor=0,before=[],match="",after=[],leading=false,trailing=false;
    for(const {segment} of titleSegments.segment(text)){
        // Search offsets belong to the folded string. Display only whole original graphemes.
        const end=cursor+segment.toLowerCase().length;
        if(end<=start){
            before.push(segment);
            if(before.length>context){before.shift();leading=true;}
        }else if(cursor<limit)match+=segment;
        else if(after.length<context)after.push(segment);
        else{trailing=true;break;}
        cursor=end;
    }
    return (leading?"…":"")+esc(before.join(""))+"<mark>"+esc(match)+"</mark>"+esc(after.join(""))+(trailing?"…":"");
}
function ticketLabel(t,q,peers,index){
    const title=t.title||t.name||t.id,context=hiveSettings.search_context_chars;
    const hit=matchingField(t,q);
    let compact;
    if(hit){
        const [name,text]=hit;
        compact=(name==="Title"?"":name+" · ")+highlightedExcerpt(text,q,context);
    }else{
        const chars=Array.from(titleSegments.segment(title),part=>part.segment);
        let prefix=0;
        for(const peer of [peers[index-1],peers[index+1]]){
            if(!peer?.title||peer.title===title)continue;
            let at=0;
            for(const {segment} of titleSegments.segment(peer.title)){
                if(chars[at]!==segment)break;
                at++;
            }
            prefix=Math.max(prefix,at);
        }
        if(prefix>context+context){
            const start=chars.slice(0,context).join("").replace(/\s+\S*$/u,"");
            const tail=chars.slice(prefix-context,prefix).join(""),suffix=(tail.includes(" ")?tail.slice(tail.indexOf(" ")+1):tail)+chars.slice(prefix).join("");
            compact=esc(start)+" … "+esc(suffix);
        }
    }
    return compact?'<i class="excerpt">'+compact+'</i><i class="fullTitle">'+esc(title)+'</i>':esc(title);
}
function chatOrder(a,b){
    return String(b.updated||b.created).localeCompare(String(a.updated||a.created))||b.id.localeCompare(a.id);
}
function selectHistory(archived){
    state.showArchived=archived;
    paintTickets();
}
function paintTickets(){
    const selected=$("tickets").querySelector(".ticket.on")?.dataset.id;
    const expanded=new Set([...$("tickets").querySelectorAll('.revealTitle[aria-expanded="true"]')].map(el=>el.previousElementSibling.dataset.id));
    const q=$("filter").value.trim().toLowerCase();
    const archived=!!state.showArchived;
    $("recentChats").setAttribute("aria-pressed",String(!archived));
    $("archivedChats").setAttribute("aria-pressed",String(archived));
    $("filter").placeholder=archived?"Search archived chats":"Search chats";
    $("filter").setAttribute("aria-label",$("filter").placeholder+" in this project");
    const scope=state.tickets.filter(t=>!!t.archived===archived);
    const matched=scope.filter(t=>!q||matchingField(t,q));
    $("count").textContent=q?matched.length+" of "+scope.length:String(scope.length);
    $("manage").disabled=!state.tickets.length||!!currentProject()?.archived;
    const html=matched.map((t,index)=>{
        const active=t.id===state.id;
        const status=active&&state.timeline?phase(state.timeline):ticketStatus(t);
        const number="#"+esc(t.id.replace(/^T-/,"")),open=expanded.has(t.id);
        return '<div class="ticketRow"><button class="ticket '+(active?"on":"")+'" data-id="'+esc(t.id)+'" aria-current="'+(active?"page":"false")+'" title="'+esc(t.id+" · "+status+" · "+t.title)+'">'+
           '<span>'+ticketLabel(t,q,matched,index)+'</span><small data-phase="'+esc(status)+'">'+esc(status)+'</small><small class="short">'+number+'</small></button>'+
           '<button class="revealTitle" aria-label="'+(open?"Collapse":"Show full title of")+' '+number+'" aria-expanded="'+open+'">'+icon("chevron")+'</button></div>';
    }).join("")||"<p>"+(q?"No matching chats":archived?"No archived chats":"No chats yet")+"</p>";
    if(state.sidebarHTML!==html){
        const focus=document.activeElement,row=focus.closest(".ticketRow");
        const id=row?.querySelector(".ticket").dataset.id;
        $("tickets").innerHTML=state.sidebarHTML=html;
        const target=id&&$("tickets").querySelector('[data-id="'+CSS.escape(id)+'"]');
        if(target)(focus===row.firstElementChild?target:target.nextElementSibling).focus({preventScroll:true});
        else if(state.id&&selected!==state.id)$("tickets").querySelector(".ticket.on")?.scrollIntoView({block:"nearest"});
    }
    if(!state.id&&!state.page)recentTicket();
}
async function tickets(){
    const key=++listVersion, name=project();
    if(!name){state.tickets=[];paintTickets();return;}
    const r=await api("ticket-list",{project:name});
    if(key!==listVersion||project()!==name)return;
    state.tickets=r.items.sort(chatOrder);
    paintTickets();
}
function phase(tr){
    const state=tr.state||tr.phase;
    if(tr.status==="closed")return "Closed";
    if(tr.status==="frozen"||tr.frozen)return tr.pausing?"Pausing…":"Paused";
    if(tr.issue||state==="blocked")return "Needs attention";
    if(tr.interrupting)return "Interrupting…";
    if((tr.queued||tr.status==="queued")&&state!=="working")return "Queued";
    if(state==="completed")return "Ready";
    if(state==="working")return "Working";
    return tr.status==="open"?"Open":"Starting";
}
function usageAmount(value){
    return value==null?"—":value.toLocaleString(undefined,{maximumFractionDigits:hiveSettings.usage_decimals});
}
function resourceSummary(tr){
    const totals=tr.lifetime||{};
    const current=[],lifetime=[];
    for(const [key,label] of Object.entries(limitLabels)){
        const cap=tr.limits?.[key];
        if(cap)current.push(label+" "+usageAmount(tr.consumed?.[key])+" / "+usageAmount(cap));
        if(totals[key]!=null)lifetime.push(label+" "+usageAmount(totals[key])+" total");
    }
    return [current.length?"This allowance · "+current.join(" · "):"",lifetime.length?"Lifetime · "+lifetime.join(" · "):""].filter(Boolean).join("\n");
}
function pauseReason(value){
    const reason=value?.trim();
    return reason==="manual_freeze"?"":reason;
}
function pausedText(tr){
    if(tr.pausing)return "Pausing. Waiting for the current operation to release the chat.";
    const reason=pauseReason(tr.pause_reason);
    if(tr.exceeded){
        const key=tr.exceeded;
        return limitLabels[key]?limitLabels[key]+" limit reached ("+usageAmount(tr.consumed?.[key])+" of "+usageAmount(tr.limits?.[key])+").":
            "Automatic pause · "+key+".";
    }
    return "Paused manually"+(reason?" · "+reason:"");
}
function pausePanel(tr){
    const panel=$("pauseNotice"),paused=tr?.status==="frozen";
    panel.hidden=!paused;
    const button=$("pause");
    if(!paused){
        if(button.parentElement===panel)$("info").before(button);
        return;
    }
    if(state.view==="activity"||state.view==="files"){
        if(panel.parentElement===$("conversation"))$("history").before(panel);
    }else if(panel.parentElement!==$("conversation"))$("conversation").append(panel);
    if(button.parentElement!==panel)panel.insertBefore(button,$("usageDetails"));
    $("pauseReason").textContent=pausedText(tr);
    const grants=Object.entries(tr.limits||{}).map(([key,value])=>
        (limitLabels[key]||key)+" "+usageAmount(value));
    $("renewal").textContent=tr.exceeded&&grants.length?"New allowance on resume · "+grants.join(" · "):"";
    const totals=resourceSummary(tr);
    $("usageDetails").hidden=!totals;
    $("pauseTotals").textContent=totals;
}
function roundActionLabel(t){
    if(t.status==="rejected")return "Submission rejected";
    if(t.status==="failed")return "Round failed";
    if(t.status==="interrupted")return "Interrupted";
    if(t.handoff)return "Handed off";
    if(t.delivered)return "Reply sent";
    if(t.collected)return "Returned to #"+t.caller;
    if(t.slots)return "Planned "+plural(t.slots,"Todo");
    if(t.status==="doing")return "Waiting for model";
    if(t.failures?.length)return "Tool error";
    if(t.unconfirmed?.length)return "Unconfirmed result";
    if(t.operation==="todo.here"||t.operation==="batch")return "Tool calls";
    return t.operation||t.kind||"Round";
}
function step(t){
    const tools=operationsOf(t).join(", "),action=roundActionLabel(t);
    const bad=roundIssue(t);
    const branch=t.depth?"↳":"";
    const timings=t.timings_ms;
    const elapsed=timings?.model!=null?" · "+(Object.values(timings).reduce((s,n)=>s+n,0)/1000).toFixed(2)+"s":"";
    const meta=(t.kind==="handoff"?"Handoff from #"+t.handoff_from:t.caller?"From #"+t.caller:"Root")+elapsed;
    const extra=(t.failures?.length&&action!=="Tool error"?" · Tool error":t.status==="waiting"?" · Waiting":"")+
        (t.unconfirmed?.length&&action!=="Unconfirmed result"?" · Unconfirmed result":"");
    const role=t.todo?.role&&t.todo.role!=="root"?" · "+t.todo.role:"";
    return '<button class="step '+(bad?"bad ":"")+(state.number===t.number?"selected":"")+'" style="--depth:'+(t.depth||0)+'" data-round="'+t.number+'">'+
        '<span class="num">#'+t.number+'</span><span class="path">'+branch+'</span><b>'+esc(action+(tools&&tools!==action&&!(tools==="done"&&(t.collected||t.delivered))?" · "+tools:""))+
        '</b><small>'+esc(meta+role+extra)+'</small>'+icon("forward")+'</button>';
}
const markdown = window.markdownit && window.markdownit({html:false,breaks:true,linkify:false}).disable("image");
if(markdown){
    markdown.validateLink=url=>/^https?:\/\//i.test(url);
    markdown.renderer.rules.link_open=(tokens,i,options,env,self)=>{
        tokens[i].attrSet("rel","noopener noreferrer nofollow");
        tokens[i].attrSet("target","_blank");
        return self.renderToken(tokens,i,options);
    };
    for(const type of ["fence","code_block"]){
        const render=markdown.renderer.rules[type];
        markdown.renderer.rules[type]=(tokens,index,...args)=>{
            const language=tokens[index].info.trim().split(/\s+/)[0]||"Code";
            return '<div class="codeBlock"><div><span>'+esc(language)+'</span><button type="button" data-code>'+
                icon("copy")+'Copy code</button></div>'+render(tokens,index,...args)+'</div>';
        };
    }
}
function renderText(text){
    try{if(markdown)return markdown.render(String(text??""));}
    catch{}
    return "<pre>"+esc(text)+"</pre>";
}
function replyAttachments(message){
    return (message?.attachments||[]).filter(file=>file.revision);
}
const byteSize=new Intl.NumberFormat("en",{style:"unit",unit:"byte",unitDisplay:"long"});
function fileActions({path,revision,size,source},reply){
    const name=esc(path);
    const attrs=' data-path="'+name+'"'+(reply!=null?' data-file-reply="'+reply+'"':"");
    const meta=Number.isFinite(size)?[byteSize.format(size)]:[];
    if(source==="workspace")meta.push("Published from workspace");
    if(source==="text"||source==="lines")meta.push("Published directly");
    return '<div class="fileActions"><button class="file"'+attrs+' aria-label="Preview '+name+'"><i>'+icon("file")+'</i><span class="fileName">'+name+
        '<small>'+esc([...meta,"Preview"].join(" · "))+'</small></span></button>'+
        '<button class="saveFile"'+attrs+' data-download title="Download '+name+'" aria-label="Download '+name+'">'+icon("download")+'Download</button></div>';
}
async function originalBytes(id,path,revision){
    const data=await api("ticket-download",{id,path,revision});
    const file=data.result||data;
    if(!file.exists||typeof file.value!=="string")throw Error("This file is no longer available.");
    return Uint8Array.from(atob(file.value),c=>c.charCodeAt(0));
}
async function downloadOriginal(id,path,revision){
    saveBytes(path.split("/").at(-1),await originalBytes(id,path,revision));
}
function saveBytes(name,bytes){
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([bytes],{type:"application/octet-stream"}));
    link.download=name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(link.href),hiveSettings.download_release_ms);
}
function evidenceSummary({evidence}){
    if(!evidence)return "Execution history unavailable";
    if(!evidence.events.length)return "No tool calls recorded";
    return [
        evidence.failed&&'<span class="issueCount">'+plural(evidence.failed,"tool error")+'</span>',
        evidence.rejected&&'<span class="issueCount">'+plural(evidence.rejected,"rejected submission")+'</span>',
        evidence.unconfirmed&&'<span class="uncertain">'+plural(evidence.unconfirmed,"unconfirmed result")+'</span>',
        evidence.succeeded&&plural(evidence.succeeded,"successful call")
    ].filter(Boolean).join(" · ");
}
function fileChecksum(file){
    return file.sha256?'<details class="fileChecksum" data-file="'+esc(file.path)+'"><summary>SHA-256</summary><code>'+esc(file.sha256)+'</code></details>':"";
}
function disclosureKey(el){
    return JSON.stringify([el.closest(".reply")?.dataset.message,el.dataset.first,el.className,el.dataset.file]);
}
function workspaceSnapshot({workspace},privateRun){
    if(!workspace)return "";
    const scope={checkpoint:"Checkpoint workspace",private:"Chat workspace",project:"Project workspace",unknown:"Workspace"}[workspace.scope];
    const state={absent:"Absent",complete:plural(workspace.files.length,"file"),partial:"Partial listing",unavailable:"Unavailable"}[workspace.state];
    return fold(scope+" at reply",state,'<p>Files visible at this point may predate the request. '+
        (privateRun?"Branch files stay private.":"Only published attachments appear in Chat Files.")+'</p>'+
        '<ul>'+workspace.files.map(f=>'<li>'+esc(f.path)+' · '+esc(byteSize.format(f.size))+
            fileChecksum(f)+'</li>').join("")+'</ul>',"workspaceSnapshot");
}
function replyActions(message,scope,privateRun=false){
    const log=message.evidence;
    if(!log)return "";
    const files=workspaceSnapshot(log,privateRun);
    if(!log.events.length)return files;
    const labels={succeeded:"Succeeded",failed:"Tool error",unconfirmed:"Unconfirmed",rejected:"Rejected"};
    const filter=log.failed||log.rejected?'<label><input type="checkbox"> Only errors and rejections</label>':"";
    return '<section class="receiptList"><p>'+esc(scope)+'</p>'+filter+
        '<ol aria-label="Recorded activity" tabindex="0">'+log.events.map((event,index)=>{
            const {name,state,practice}=event;
            const label="Round "+practice;
            const link=privateRun?label:'<button data-round="'+practice+'" data-execution="'+esc(event.invocation||"")+'">'+label+'</button>';
            return '<li value="'+(index+1)+'" data-state="'+esc(state)+'"><div>'+link+'<span>'+esc(name||"Submission")+'</span><span>'+
                esc(labels[state])+'</span></div></li>';
        }).join("")+'</ol></section>'+files;
}
function thread(tr){
    const inbound=[{content:tr.input||tr.goal},...tr.messages.filter(m=>m.kind!=="delivery")];
    const delivery=tr.messages.filter(m=>m.kind==="delivery");
    const entries=new Map();
    for(const [index,m] of delivery.entries()){
        if(!entries.has(m.practice))entries.set(m.practice,[]);
        entries.get(m.practice).push({...m,index});
    }
    let sequence=0,html="",batch=[],rootRound;
    const bubble=text=>'<div class="bubble" dir="auto">'+esc(text)+'</div>';
    const add=()=>{
        const msg=inbound[sequence++];
        const queued=sequence>inbound.length-tr.queued;
        const label=msg.superseded?"Replaced before execution":queued?(msg.interrupt?"Interrupt pending":"Queued"):msg.interrupt?"New instruction":"";
        if(label)html+='<small class="queueLabel">'+label+'</small>';
        html+=bubble(msg?.content||tr.input);
    };
    const flush=message=>{
        if(!batch.length&&!message)return;
        const last=batch.at(-1), label=batch.length+" round"+(batch.length===1?"":"s");
        const tools=batch.flatMap(operationsOf);
        const lookups=tools.filter(name=>name==="means").length;
        const actions=lookups?plural(lookups,"lookup")+" · "+plural(tools.length-lookups,"other call"):plural(tools.length,"tool call");
        const errors=batch.filter(roundIssue).length;
        const stops=batch.filter(t=>t.status==="interrupted").length;
        const live=last===tr.turns.at(-1)&&phase(tr)==="Working";
        const running=live&&runningTool(tr);
        const status=running?(tools.length?actions+" recorded · ":"")+"Running "+esc(running):actions;
        const note=(stops?" · "+stops+" interrupted":"")+" · "+status+(errors?' · <span class="issueCount">'+plural(errors,"round")+' with errors</span>':"");
        const title=message?'<span>'+evidenceSummary(message)+'</span>':live?'<span class="dot"></span>Working':"Activity";
        const scope=last?.caller?"Subtask at round #"+message?.practice+" · Calls may also appear in the parent reply.":
            (rootRound===message?.practice?"Round #"+rootRound:"Rounds #"+rootRound+"–"+message?.practice)+" for this request, including subtasks.";
        const receipts=message?replyActions(message,scope):"";
        const heading=message?"Round history · "+label:label+note;
        const details=batch.length?'<small>'+heading+'</small><div class="replyRounds">'+batch.map(step).join("")+'</div>':"";
        html+='<details class="activity'+(message?' actionLog':'')+'" data-first="'+(message?'reply-'+message.index:batch[0].number)+'"><summary>'+
            title+'</summary>'+receipts+details+'</details>';
        batch=[];
    };
    for(const t of tr.turns){
        if(t.kind==="user"||!rootRound)rootRound=t.number;
        if(!sequence)add();
        if(t.kind==="user"&&t.number>1){
            flush();
            while(inbound[sequence]?.superseded)add();
            const next=inbound[sequence];
            if(sequence<inbound.length-tr.queued&&(!next?.root_round||next.root_round===t.number))add();
        }
        batch.push(t);
        for(const m of entries.get(t.number)||[]){
            const text=String(m.content??"");
            const content='<div class="prose markdown" dir="auto">'+renderText(text)+'</div>';
            const attachments=replyAttachments(m);
            const count='<span class="attachmentCount">'+plural(attachments.length,"attachment")+'</span>';
            const files=attachments.length?'<div class="attachments">'+count+attachments.map(f=>fileActions(f,m.index)).join("")+'</div>':"";
            html+='<article class="reply" aria-label="Hive reply" data-message="'+m.index+'">'+(t.caller?'<small>Partial reply</small>':"")+
                (t.caller&&(text.length>hiveSettings.reply_fold_chars||text.split("\n").length>hiveSettings.value_fold_lines)?fold("View full reply",text.length.toLocaleString()+" characters",content,"long"):content)+
                files+'<div class="replyTools"><div class="replyExports"><button data-copy="'+m.index+'" aria-label="Copy reply from round '+t.number+'" title="Copy reply">'+icon("copy")+'</button>'+
                '<button class="saveReply" data-reply="'+m.index+'" aria-label="Download reply .md from round '+t.number+'" title="Download reply as Markdown">'+icon("download")+
                '<span><span class="downloadVerb">Download </span>reply .md</span></button></div>'+(files?"":count);
            flush(m);
            html+='</div></article>';
        }
    }
    flush();
    if(!sequence)add();
    while(sequence<inbound.length)add();
    for(const m of entries.get(undefined)||[])html+='<article class="reply markdown">'+renderText(m.content)+'</article>';
    if(!["frozen","closed"].includes(tr.status)&&!delivery.length&&tr.turns.length)
        html+='<p class="pauseNotice">'+esc(phase(tr))+' · '+plural(tr.turns.length,"round")+' recorded. No reply yet. Open Activity to see the work.</p>';
    return html;
}
function position(){
    const el=$("scroll");
    $("latest").hidden=el.scrollHeight-el.scrollTop-el.clientHeight<hiveSettings.follow_margin_px;
}
const draftOptions=new Map();
for(const [key,draft] of drafts){
    if(draft?.pending?.signature)draft.pending=[draft.pending];
    if(key.startsWith("new/")&&draft?.options&&hasTicketOptions(draft.options))
        draftOptions.set(key.slice("new/".length),draft.options);
}
function hasTicketOptions(options){
    return !!(options&&(options.title||options.task||options.tool_access||options.limits&&Object.keys(options.limits).length||
        options.before_done?.length));
}
function rememberDraft(){
    if(state.page||!state.project)return;
    const key=draftKey(),active=$("model").selectedOptions[0],text=$("message").value;
    const previous=drafts.get(key)||{};
    const profile=active?.value||previous.profile;
    const model=active?.dataset.model||previous.model;
    const options=!state.id?draftOptions.get(project()):undefined;
    const optionsSaved=hasTicketOptions(options);
    const baseline=state.id?(state.timeline?modelChoice(state.timeline):""):(state.defaultProfile||"");
    const customModel=!!profile&&profile!==baseline;
    const pending=previous.pending||[];
    if(text||optionsSaved||customModel)drafts.set(key,{text,profile,model,pending,...(optionsSaved?{options}: {})});
    else if(pending.length)drafts.set(key,{pending});
    else drafts.delete(key);
    persistDrafts();
}
function persistDrafts(){
    try{sessionStorage.setItem("hive.drafts",JSON.stringify(Object.fromEntries(drafts)));return true;}
    catch{return false;}
}
function draftModel(tr){
    const draft=drafts.get(draftKey());
    if(!draft?.profile)return modelChoice(tr);
    return Array.from($("model").options).find(o=>o.value===draft.profile&&o.dataset.model===draft.model)?.value||"";
}
function composer(){
    const tr=state.timeline;
    const locked=currentProject()?.archived||state.id&&(!tr||["closed","frozen","archived"].includes(tr.status));
    $("send").hidden=!!locked;
    const picker=$("model");
    picker.disabled=!!locked||sending;
    picker.title=state.id?"Model for your next message":"Model for this chat";
    $("message").placeholder=state.id?"Send a follow-up…":"Message Hive…";
    const options=!state.id?draftOptions.get(project()):undefined;
    $("ticketOptions").hidden=!!state.id;
    $("ticketOptions").disabled=sending;
    const summary=state.id?"":[options?.title,options?.task&&"Separate task",options?.tool_access&&accessLabel(options.tool_access),
        options?.limits?"Resource limits on":"",options?.before_done?.length?"Required · "+options.before_done.join(", "):""].filter(Boolean).join(" · ");
    $("draftOptions").textContent=summary;
    $("draftOptions").hidden=!summary||!!locked;
    $("submit").disabled=!!locked||sending||!($("message").value.trim()||options?.title||options?.task)||!project()||!picker.value;
    const busy=tr&&["Working","Starting","Queued","Needs attention"].includes(phase(tr));
    $("redirect").hidden=!busy;
    $("redirect").disabled=$("submit").disabled;
    $("submit").disabled||=!!tr?.uncertain||!!tr?.interrupting||!!tr?.issue;
    $("submit").setAttribute("aria-busy",String(sending));
    $("submit").setAttribute("aria-label",sending?"Sending…":busy?"Queue message":"Send");
    $("submit").title=sending?"Sending…":busy?"Queue after current work":"Send";
    const changed=tr&&picker.value!==modelChoice(tr);
    const used=!changed&&tr?.turns.findLast(t=>t.usage?.total_tokens)?.usage.total_tokens;
    const size=Number(picker.selectedOptions[0]?.dataset.capacity);
    $("context").textContent=(used?used.toLocaleString()+" / ":"")+capacity(size);
    $("context").title="Most recent recorded round usage and configured context capacity";
    const hint=tr?.issue&&!tr?.uncertain&&!locked?"Pause and resume to retry an interrupted request, or interrupt to replace unfinished work.":tr?.uncertain?"Check the last tool’s effects before replacing unfinished work. It will not be replayed.":busy&&!locked?
        (tr.queued?tr.queued+" queued · ":"")+"Enter queues a follow-up. Interrupt replaces unfinished work at the next safe point.":!state.id&&$("model").value==="pc"?"Model on your PC · Files and commands on this server":"";
    const change=locked?"":!picker.value?"Model unavailable or changed. Select a model before sending.":
        changed||!tr&&picker.value!=="pc"?(changed?(busy?"Running on ":"Last model ")+tr.model+". Selection applies to your next message. ":"")+
        "This provider receives your request, retrieved records, method descriptions and tool data. Charges may apply.":"";
    $("hint").textContent=[hint,change].filter(Boolean).join(" ")||(state.id&&locked&&tr?.status!=="frozen"?(tr?"Read only":"Loading…"):"");
}
let modelRequest=0;
function modelOption(m){
    const option=new Option(m.model+" · "+(m.profile==="pc"?"PC":m.profile)+(m.reasoning?" · think "+m.reasoning:""),m.profile);
    option.dataset.model=m.model;
    option.dataset.capacity=m.capacity??"";
    return option;
}
async function refreshModels(){
    const serial=++modelRequest;
    const {items}=await api("ticket-models");
    if(serial!==modelRequest)return;
    const picker=$("model"),active=picker.selectedOptions[0];
    const signature=JSON.stringify(items);
    if(state.modelList===signature)return;
    const initial=state.modelList==null;
    state.modelItems=items;
    state.modelList=signature;
    const keep=items.find(m=>m.profile===active?.value&&m.model===active.dataset.model);
    picker.replaceChildren(...items.map(modelOption));
    const fallback=modelChoice(null);
    state.defaultProfile=fallback;
    picker.value=initial?fallback:keep?.profile||"";
    if(!picker.value){
        const pending=new Option("Select model…","");
        pending.disabled=true;
        picker.prepend(pending);
        picker.value="";
    }
    composer();
}
function modelChoice(tr){
    const options=Array.from($("model").options);
    if(!tr)return options.find(o=>o.value==="default")?.value||options.find(o=>o.value)?.value||"";
    const profile=tr.profile||"default";
    return options.find(o=>o.value===profile)?.value||
        (profile==="default"&&options.some(o=>o.value==="pc"&&o.dataset.model===tr.model)?"pc":"");
}
function paint(tr){
    followUp.ticket(tr);
    if(tr&&!state.timeline)$("model").value=draftModel(tr);
    state.timeline=tr;
    document.body.classList.toggle("empty",!state.id&&!state.page);
    $("welcome").hidden=!!state.id;
    if(tr){
        if(!$("title").firstElementChild)$("title").innerHTML='<button type="button"></button>';
        const button=$("title").firstElementChild;
        button.textContent=tr.title;
        button.title=tr.status==="closed"||currentProject()?.archived?"Chat details":"Edit chat title";
        button.onclick=handle(async()=>{
            await ticketEditor(state.id);
            $("editor").querySelector("[name=title]")?.focus();
        });
    }else $("title").textContent=state.id?"Loading…":"New chat";
    $("title").title=tr?.title||"";
    document.title=$("title").textContent+" · Hive";
    $("status").textContent=tr?(phase(tr)==="Ready"?"Ready to chat":phase(tr)):(state.id?"Loading…":"");
    $("status").title=tr&&phase(tr)==="Ready"?"Ready for another message. See the reply for execution and attachments.":"";
    $("pause").hidden=!tr||currentProject()?.archived||!["running","open","frozen"].includes(tr.status)||phase(tr)==="Ready";
    $("pause").textContent=state.pausingAction==="resume"?"Resuming…":(tr?.pausing||state.pausingAction==="pause")?"Pausing…":tr?.status==="frozen"?"Resume":"Pause";
    $("pause").disabled=!!tr?.pausing||!!state.pausing;
    $("info").hidden=!tr;
    $("status").dataset.phase=tr?phase(tr):"";
    updateShell();
    paintMeter(tr);
    monitor(tr);
    const stamp=tr?JSON.stringify([tr.turns.length,tr.turns.at(-1),tr.messages.length,tr.queued,tr.interrupting,tr.messages.at(-1)?.content?.length,
        tr.messages.map(m=>[m.files,m.attachments,m.evidence]),phase(tr),runningTool(tr),tr.exceeded,tr.pause_reason,tr.consumed,tr.pausing]):"";
    const html=stamp===state.threadStamp?drawn:tr?thread(tr):"";
    state.threadStamp=stamp;
    if(html!==drawn){
        const open=new Set([...$("messages").querySelectorAll("details[open]")].map(disclosureKey));
        const errorsOnly=new Set([...$("messages").querySelectorAll(".receiptList input:checked")].map(el=>el.closest("details").dataset.first));
        const follow=($("latest").hidden||!drawn)&&!open.size;
        const scroll=$("scroll").scrollTop;
        $("messages").innerHTML=drawn=html;
        for(const el of $("messages").querySelectorAll(".receiptList input"))el.checked=errorsOnly.has(el.closest("details").dataset.first);
        for(const el of $("messages").querySelectorAll("details"))el.open=open.has(disclosureKey(el));
        $("scroll").scrollTop=follow?$("scroll").scrollHeight:scroll;
        position();
    }
    composer();
    if(state.scrollNew&&tr&&state.view==="chat"){
        state.scrollNew=false;
        $("scroll").scrollTop=$("scroll").scrollHeight;
        position();
    }
    paintTickets();
    if(state.number)navigation();
}
async function refresh(){
    const id=state.id,version=state.version,key=++revision;
    if(!id)return;
    let tr;
    try{tr=await api("ticket-replay",{id});}
    catch(e){
        if(version!==state.version||key!==revision)return;
        state.stale=true;
        if(state.timeline)monitor(state.timeline);
        throw Error("Could not refresh this chat. "+e.message);
    }
    if(version!==state.version||key!==revision)return;
    if(state.stale)banner();
    state.stale=false;
    state.synced=new Date();
    paint(tr);
    if(state.number&&tr.turns.length)await inspect(state.follow?tr.turns.at(-1).number:state.number,true);
    if(version!==state.version||key!==revision)return;
    await loadFiles();
}
async function openTicket(id="",route){
    closeMobileDrawer();
    rememberDraft();
    state.version++;
    state.page="";
    state.id=id;
    state.showArchived=!!(id&&state.tickets.find(row=>row.id===id)?.archived);
    state.project=project();
    if(!id)$("model").value=draftModel(null);
    $("message").value=drafts.get(draftKey())?.text||"";
    closeDetail();
    lastFiles="";
    state.scrollNew=true;
    resetMonitor();
    $("latest").hidden=true;
    paint(null);
    if(!route)setURL();
    await refresh();
    if(!id&&!mobile.matches)$("message").focus();
}
function jump(n,text){
    return n?'<button class="jump" data-round="'+n+'">'+esc(text+" #"+n)+'</button>':"";
}
function memoryRows(d,content,label){
    const retained=d.origins?.state?.retained_memory;
    const shown=d.memory_lookup?.shown||retained?.shown||[];
    if(!shown.length)return piece(label,"",content,"recall",false);
    const refs=shown.map(row=>{
        const name=Number.isInteger(row.index)?"Memory "+row.index:"Source";
        return '<li>'+esc(name)+' · '+esc(row.origin||row.view)+' '+jump(row.number,"Round")+'</li>';
    }).join("");
    const rounds=[...new Set(shown.map(r=>r.number).filter(Boolean))];
    const sources=rounds.length?"From "+(rounds.length===1?"round ":"rounds ")+rounds.join(", "):"";
    const status=retained?" retained from round "+retained.source:" recalled";
    return fold("Memory · "+shown.length+status,sources,'<ul>'+refs+'</ul><div class="value" dir="auto">'+
        esc(content).replaceAll("\r","&#13;")+'</div>',"recall");
}
function wireChannel(body){
    if((body?.format&&typeof body.format==="object")||body?.response_format?.type==="json_schema")return "JSON Schema sent";
    if(body?.tools?.length)return body.tools.every(t=>t?.function?.parameters||t?.input_schema)?
        "Native tools sent · argument schemas":"Native tools sent";
    if(body?.response_format?.type==="json_object")return "JSON mode sent";
    return "No wire schema recorded";
}
function submittedCall(receipt){
    return Number.isSafeInteger(receipt.submission_index)?"Call "+(receipt.submission_index+1):"";
}
function requiresRebuild(d,body){
    if(body.format)return true;
    const names=d.operation_names;
    return Array.isArray(names)&&Array.isArray(body.tools)&&
        (names.length!==body.tools.length||names.some((name,i)=>name!==body.tools[i]?.function?.name));
}
function checklistEvidence(d){
    const message=d.messages?.at(-1);
    const raw=json(message?.content);
    const calls=message?.tool_calls?.length?message.tool_calls:d.decision_mode==="json_schema"&&Array.isArray(raw?.calls)?raw.calls:[];
    const proposals=[];
    for(const [position,item] of calls.entries()){
        const fn=item?.function||item;
        if(!["skill","checklist"].includes(fn?.name))continue;
        const args=json(fn.arguments);
        proposals.push(piece("Requested "+fn.name+(args?.action?"."+args.action:""),
            Number.isInteger(args?.index)?"Skill "+args.index:"Call "+(position+1),args,"call",false));
    }
    const receipts=Object.values(d.observations||{}).filter(r=>["skill","checklist"].includes(r.name)||r.operation?.startsWith("skill.")||r.operation?.startsWith("checklist."));
    if(!proposals.length&&!receipts.length&&!d.origins?.state?.checklist_choices?.length)return "";
    const summary=proposals.length?plural(proposals.length,"Skill request"):
        message?"No Skill request identified":"No recorded decision";
    const receiptStatus=receipts.length?receipts.map(r=>(r.operation||r.name)+(r.outcome_unknown?" unconfirmed":r.ok===true?" succeeded":r.ok===false?" failed":" unknown")).join(", "):"No Skill receipt recorded";
    return '<div class="checklistEvidence"><b>'+esc(summary)+'</b> · '+esc(receiptStatus)+'<small>This round only. Reading a Skill does not start a Todo or run a script.</small>'+proposals.join("")+'</div>';
}
function methodLinks(d){
    const offered=new Set(d.offered||[]);
    const references=new Set(Object.keys(d.origins?.references||{}).filter(name=>!offered.has(name)));
    const rows=[];
    for(const name of [...offered,...references]){
        const reference=references.has(name);
        const reasons=toolReasons(d,name,reference?"references":"tools").map(r=>{
            const source=Number.isInteger(r.number)&&r.number!==d.practice_id?jump(r.number,"Round"):"";
            return "<div>"+esc(toolReason(r,d.tool_lookup))+(source?" "+source:"")+"</div>";
        });
        const title=reference?"Reference · "+name:name;
        rows.push('<li><b>'+esc(title)+'</b>'+(reasons.join("")||" Source not recorded")+'</li>');
    }
    if(!rows.length)return "";
    const title=offered.size+" available tools"+(references.size?" · "+plural(references.size,"reference"):"");
    return fold(title,[...offered].join(", "),'<section class="methodLinks"><ul>'+rows.join("")+
        '</ul><small>'+(references.size?"References name tools without callable forms. ":"")+
        'Check receipts for execution.</small></section>',"inventory");
}
function selectionStage(trace,batch,i){
    const final=trace?.batches?.at(-1)?.comparison;
    const preliminary=Boolean(final&&!batch?.comparison);
    const label=batch?.comparison?"Final choice":(preliminary?"Preliminary batch ":"Batch ")+(i+1);
    return {label:trace?.batches?label:"",preliminary};
}
function selectionReason({reason,template}){
    if(reason==="disabled")return "Automatic selection is disabled.";
    if(reason==="not_configured")return "Automatic selection is not configured.";
    if(reason==="no_candidates")return "No candidates to select.";
    if(reason==="no_local_reranker")return "The dedicated reranker needs a local PC endpoint. Check the node's local model settings.";
    if(reason==="reranker_unavailable")return "The local reranker did not return a successful response.";
    if(reason==="reranker_model_mismatch")return "The local reranker did not identify the expected model and template. Restart the PC resident from the same Hive release.";
    if(reason==="invalid_ranking"||reason==="incomplete_ranking")return "The reranker response did not provide one valid score for every document.";
    return reason&&typeof template==="string"&&template.trim()?reason+" · Template "+template:reason;
}
function rankEvidence(trace,lookup={}){
    if(trace?.backend==="vector"){
        const rows=(trace.scores||[]).map(({number,score})=>{
            const entry=lookup.shortlist?.[number-1];
            const name=typeof entry==="string"?entry:entry?.name;
            const selected=trace.selected?.includes(number)?" · Selected":"";
            return "Candidate "+number+(name?" · "+name:"")+" · cosine "+score+selected;
        });
        return piece("Full-query cosine similarity","Highest score first · No scoring model call",
            rows.join("\n")||"No scores recorded","",false)+
            (trace.reason?piece("Reason","",selectionReason(trace),"",false):"");
    }
    if(trace?.backend!=="reranker")return "";
    // Stored offsets count Unicode code points in the unformatted lookup query.
    const query=typeof lookup.query==="string"&&trace.scores?.some(row=>row.query_ranges?.length)
        ?Array.from(lookup.query):null;
    function bestMatch(ranges){
        if(!Array.isArray(ranges))return "";
        return ranges.map(span=>{
            if(!Array.isArray(span))return "";
            const [start,end]=span;
            if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||end<=start)return "";
            const label=" ["+start+", "+end+")";
            if(!query||end>query.length)return " · Query range"+label;
            if(start===0&&end===query.length)return " · Full query"+label;
            return " · Fragment"+label+" · “"+query.slice(start,end).join("")+"”";
        }).join("");
    }
    const scores=(trace.scores||[]).map(({number,score,query_ranges})=>{
        const item=trace.documents?.[number-1];
        const range=item?.start===undefined?"":" · source ["+item.start+", "+item.end+")";
        return "Document "+number+" → candidate "+(item?.number??number)+(item?.operation?" · "+item.operation:"")+range+" · "+score+bestMatch(query_ranges);
    });
    const expected=trace.expected_model_sha256;
    const model=trace.model?(expected?"Base model · "+trace.model:trace.model):"Model not recorded";
    const threshold=Number.isFinite(trace.threshold)?" · threshold "+trace.threshold:"";
    const details=[piece("Reranker relevance scores",model+threshold,
        scores.length?scores.join("\n"):"No validated scores","",false)];
    if(trace.instruction)details.push(piece("Reranker instruction","",trace.instruction,"",false));
    if(expected)details.push(piece("Expected model and template","SHA-256",expected,"",false));
    if(trace.reason)details.push(piece("Reason","",selectionReason(trace),"bad",false));
    for(const [n,batch] of (trace.batches||[]).entries()){
        const label="Batch "+(n+1)+" · ";
        const timings=[Number.isFinite(batch.pair_bytes)?batch.pair_bytes+" pair bytes":"",batch.reused?"Reused":"",
            Number.isFinite(batch.queued_ms)?"Queue "+batch.queued_ms+" ms":"",
            Number.isFinite(batch.request_ms)?"Request "+batch.request_ms+" ms":""].filter(Boolean).join(" · ");
        if(typeof batch.request?.query==="string")
            details.push(piece(label+"Reranker query","Text in this request",batch.request.query,"",false));
        details.push(piece(label+"Reranker input",timings,batch.request,"selectorInput",false));
        if(batch.error)details.push(piece(label+"Transport error",batch.code||"",batch.error,"bad",false));
        details.push(piece(label+"Source ranges","Character positions in the original query and documents",
            {sources:trace.sources,query:batch.query_ranges,documents:batch.document_ranges},"",false));
        if(typeof batch.response==="string"){
            const verified=expected&&batch.state==="selected"?"Model alias verified · ":"";
            details.push(piece(label+"Reranker output",verified+"Response indices start at zero",
                batch.response,"selectorAnswer",false));
        }
    }
    return details.join("");
}
function citedSources(batch,prefix="",open=true){
    let body="";
    if(batch.unresolved_sources?.length)
        body+=piece(prefix+"Unresolved source references","Candidate numbers",batch.unresolved_sources,"bad",open);
    for(const [id,row] of Object.entries(batch.cited_sources||{})){
        const numbers=row.candidates.map(n=>"Candidate "+n).join(", ");
        body+=piece(prefix+"Cited source "+id+" · "+row.origin,numbers,row.text,"",open);
    }
    return body;
}
function selectedReasons(reasons){
    return Array.isArray(reasons)?reasons.filter(r=>r?.kind==="selected"):[];
}
function selectedPosition(lookup,position){
    const trace=lookup?.rerank;
    return Number.isSafeInteger(position)&&trace?.state==="selected"&&Array.isArray(trace.selected)&&trace.selected.includes(position);
}
function selectedTools(row){
    if(row.tool_lookup?.rerank?.state!=="selected")return [];
    return (row.tool_lookup?.matches||[]).flatMap(name=>
        selectedReasons(row.tool_sources?.[name]).length?[name]:
        selectedReasons(row.tool_references?.[name]).length?["Reference · "+name]:[]);
}
function selectorActions(row,includeReasons=false){
    const trace=row.tool_lookup?.rerank;
    if(!trace){
        const retained=[];
        for(const [kind,table] of [["Tool",row.tool_sources],["Reference",row.tool_references]]){
            for(const [name,reasons] of Object.entries(table||{})){
                if(!Array.isArray(reasons))continue;
                for(const reason of reasons)if(reason?.kind==="entry_selection")
                    retained.push(kind+" · "+name+" · "+toolReason(reason));
            }
        }
        return retained.length?'<div class="value">'+esc(retained.join("\n"))+'</div>':"";
    }
    const offered=new Set();
    for(const [name,reasons] of Object.entries(row.tool_sources||{})){
        for(const r of selectedReasons(reasons))if(r.action)offered.add(name+"."+r.action);
    }
    const operations=trace.state==="selected"?trace.operations||[]:[];
    const lines=operations.map(op=>op+" · "+(offered.has(op)?"Offered by this selection":
        row.tool_sources?"Suggested · No offer from this selection":"Source not recorded"));
    for(const [i,batch] of (trace.batches||[trace]).entries()){
        const stage=selectionStage(trace,batch,i);
        const prefix=stage.label?stage.label+" · ":"";
        if(includeReasons&&batch.reason)lines.push("Tools selection · "+prefix+selectionReason(batch));
        for(const item of batch.unresolved_operations||[])
            lines.push(prefix+"Unresolved action "+item.position+" · "+item.reason);
    }
    return lines.length?'<div class="value">'+esc(lines.join("\n"))+'</div>':"";
}
function recallSelection(label,lookup,candidates,shown,times,actions=""){
    if(!lookup||lookup.state==="opened"&&!lookup.rerank)return "";
    const trace=lookup.rerank;
    const picks=trace?.state==="selected"?trace.selected:null;
    const unresolved=(trace?.batches||[trace]).some((batch,i)=>
        !selectionStage(trace,batch,i).preliminary&&batch?.unresolved_sources?.length);
    const status=picks?(picks.length?"Selected "+picks.join(", "):unresolved?"No resolved citations":"Empty selection"):
        trace?.state==="unavailable"?"Selection unavailable":(trace?.state||lookup.state).replaceAll("_"," ");
    const timings=[];
    if(lookup.vector_error)timings.push("Vector lookup failed");
    if(lookup.vector_error&&lookup.fulltext?.passages)timings.push("Full text available");
    for(const [phase,ms] of [["Embedding",times?.embedding_ms],["Selector",trace?.elapsed_ms]])
        if(Number.isFinite(ms))timings.push(phase+" "+ms+" ms");
    let body="";
    if(lookup.vector_error)body+=piece("Vector lookup failed","",lookup.vector_error,"bad");
    if(Number.isFinite(times?.embedding_queue_ms)||Number.isFinite(times?.embedding_transport_ms))
        body+=piece("Query embedding","Shared requests overlap. Transport starts after admission.",
            ["Queue wait","Transport"].map((phase,i)=>{
                const ms=[times.embedding_queue_ms,times.embedding_transport_ms][i];
                return phase+" · "+(Number.isFinite(ms)?ms+" ms":"Not measured");
            }).join("\n"));
    if(lookup.query_mode==="combined"&&lookup.query){
        body+=piece("Vector query","Text for matching",lookup.query,"",false);
        if(lookup.query_prefix)body+=piece("Embedding prefix","Added before the query",lookup.query_prefix,"",false);
        if(lookup.triggers?.length){
            const sources=lookup.triggers.map((row,i)=>piece("Source "+(i+1),
                [row.origin,row.invocation,row.excerpted?"Excerpt":""].filter(Boolean).join(" · "),row.query));
            body+=fold("Query sources",plural(sources.length,"source"),sources.join(""),"piece");
        }
    }else if(Array.isArray(lookup.triggers)&&lookup.triggers.length>1&&
        lookup.triggers.every(row=>typeof row?.query==="string")){
        const queries=lookup.triggers.map((row,i)=>piece("Trigger "+(i+1),
            [row.origin,row.invocation].filter(Boolean).join(" · "),row.query));
        body+=fold("Vector queries",plural(queries.length,"trigger"),queries.join(""),"piece");
    }else if(lookup.query)body+=piece("Vector query","",lookup.query,"",false);
    if(lookup.failure?.query)body+=piece("Failure query","",lookup.failure.query,"",false);
    if(lookup.repeat?.query)body+=piece("Repeat query","",lookup.repeat.query,"",false);
    if(candidates.length&&trace?.backend!=="vector")body+=piece(label==="Memory"?"Memory candidates":"Vector candidates","Shortlist positions in retrieval order",candidates.join("\n"));
    if(trace?.oversized?.length)body+=piece("Too large to review","Candidate numbers",trace.oversized,"bad");
    body+=rankEvidence(trace,lookup);
    for(const [i,batch] of (trace?.backend==="reranker"||trace?.backend==="vector"?[]:trace?.batches||(trace?[trace]:[])).entries()){
        const stage=selectionStage(trace,batch,i);
        const prefix=stage.label?stage.label+" · ":"";
        if(batch.reason)body+=piece(prefix+"Reason","",selectionReason(batch),"bad");
        if(batch.reused)body+="<p>Same request and model. Reused the previous selection in this run. No new generation.</p>";
        const message=batch.request?.messages?.[0]?.content;
        if(typeof message==="string")body+=piece(prefix+"Selection input","Independent local request",message,"",false);
        if(batch.selected)body+=piece(prefix+"Selected candidate numbers","Positions in this shortlist",batch.selected);
        if(!stage.preliminary)body+=citedSources(batch,prefix);
    }
    if(lookup.error&&lookup.error!==lookup.vector_error&&!trace?.reason)body+=piece("Reason","",lookup.error,"bad");
    body+=actions+piece("Visible in this request","From this selection only",shown.length?shown.join("\n"):"None");
    return fold(label+" selection",[status,...timings].join(" · "),body,"piece");
}
function noteMatch(d,choice){
    return d.note_matches?.find(n=>n.id===choice.id&&n.revision===choice.revision&&n.index===choice.index);
}
function recallSelections(d){
    const tools=d.tool_lookup,notes=d.note_lookup,memory=d.memory_lookup,knowledge=d.knowledge_lookup;
    const selectedNotes=(d.origins?.state?.checklist_choices||[]).flatMap(choice=>{
        const match=noteMatch(d,choice);
        if(match?.source==="opened"||!selectedPosition(notes,match?.candidate_number))return [];
        return ["Candidate "+match.candidate_number+" → Skill "+choice.index+" · "+(match.path?.join(" / ")||"Name unavailable")];
    });
    const selectedMemory=(memory?.shown||[]).filter(m=>selectedPosition(memory,m.position));
    const trigger=n=>Number.isSafeInteger(n)?" · Trigger "+n:"";
    const toolRows=(tools?.shortlist||[]).map((name,i)=>(i+1)+" · "+name+trigger(tools.shortlist_triggers?.[i]));
    const noteRows=(notes?.shortlist||[]).map((n,i)=>(i+1)+" · "+n.name+" · "+n.source+" · "+n.cosine+trigger(n.trigger));
    const memoryRows=(memory?.candidates||[]).filter(c=>c.position).map(c=>{
        const fields=[c.position,"Round "+c.number,c.origin||c.view];
        if(Number.isSafeInteger(c.vector_rank))fields.push("Vector rank "+c.vector_rank);
        if(Number.isFinite(c.cosine))fields.push("Cosine "+c.cosine);
        if(Number.isSafeInteger(c.lexical_rank))fields.push("Full text rank "+c.lexical_rank);
        return fields.filter(Boolean).join(" · ")+trigger(c.trigger);
    });
    const times=d.retrieval_ms||{};
    return recallSelection("Tools",tools,toolRows,selectedTools(d),times.tools,selectorActions(d))+
        recallSelection("Skills",notes,noteRows,selectedNotes,times.checklists)+
        recallSelection("Memory",memory,memoryRows,selectedMemory.map(m=>"Candidate "+m.position+" → Memory "+m.index+" · Round "+m.number),times.memory)+
        recallSelection("Knowledge",knowledge,(knowledge?.candidates||[]).map((ref,i)=>(i+1)+" · "+ref),knowledge?.shown||[],times.knowledge);
}
function roundView(d,t){
    const wires=d.wire?.length?d.wire:[{}];
    const selections=recallSelections(d);
    let diagnostics="";
    let html='<div class="trail">'+jump(t.caller,"Caller")+jump(t.previous,"Previous in Todo")+'<small>'+esc(t.kind+" · "+t.status)+'</small></div>';
    const usage=usageStats([t]);
    if(t.usage)diagnostics+='<div class="tokens"><span>Main model</span><span>'+numberLabel(usage.input)+' in</span><span>'+numberLabel(usage.output)+' out</span><span>'+(usage.measured?numberLabel(usage.hit)+" cached ("+usage.pct+")":"Cache not measured")+'</span></div>';
    const ancestors=[],known=new Map(state.timeline.turns.map(x=>[x.number,x]));
    let cursor=t;
    while(cursor.caller&&cursor.caller<cursor.number&&known.has(cursor.caller)){
        cursor=known.get(cursor.caller);
        ancestors.push(cursor);
    }
    if(ancestors.length>1){
        const chain=ancestors.reverse();
        let trail="";
        for(let index=0;index<chain.length;index+=hiveSettings.history_group){
            const slice=chain.slice(index,index+hiveSettings.history_group);
            const links=slice.map(x=>jump(x.number,"Round")).join("");
            trail+=chain.length<=hiveSettings.history_group?links:fold("Depth "+index+"–"+(index+slice.length-1),"",links);
        }
        html+=fold("Todo path","Depth "+chain.length,trail);
    }
    for(const [i,wire] of wires.entries()){
        const body=json(wire.request);
        const tag=wires.length>1?" · "+(i+1)+" of "+wires.length:"";
        html+='<h2 data-anchor="input">'+icon("down")+'Model input'+tag+'</h2><div class="modelHeader">';
        if(!i&&selections)html+='<button class="selectionJump" data-selections>Recall selections</button>';
        if(body?.model)html+='<div class="reading">'+esc(body.model)+' · '+esc(wireChannel(body))+'</div>';
        if(body?.options && body?.messages && body.tools?.length && !requiresRebuild(d,body) && !body.response_format){
            html+='<button class="compareOpen" data-compare="'+i+'">Compare prompts'+icon("forward")+'</button>';
            const recorded=body.model||wire.model,pc=state.modelItems?.find(m=>m.profile==="pc")?.model;
            const later=recorded&&pc&&pc!==recorded?" Current PC model "+esc(pc)+" differs. Continuation may be unavailable.":"";
            html+='<button class="compareOpen" data-fork="'+i+'" aria-describedby="forkNotice'+i+'">Fork checkpoint</button>'+
                '<small class="forkNotice" id="forkNotice'+i+'">One private branch resends the recorded input to PC'+
                (recorded?" · "+esc(recorded):"")+"."+later+' Tools run in a separate workspace. Provider charges may apply.</small>';
        }else if(body?.options && body?.messages && requiresRebuild(d,body) && !i){
            html+='<button class="compareOpen" data-compare="'+i+'">Rebuild checkpoint'+icon("forward")+'</button>'+
                '<small class="forkNotice">Archived request format. Review the recording or rebuild this checkpoint with current prompts and native tools.</small>';
        }
        html+='</div>';
        if(body?.messages)html+=inputView(d,body,wire.response);
        else if(wire.request)html+=piece("Request","",wire.request);
        else if(d.input?.messages?.length)html+=inputView(d,d.input);
        else html+='<small>Request not yet recorded</small>';
        if(body){
            const {system,messages,tools,...settings}=body;
            diagnostics+=piece("Request settings"+tag,body.model||"",settings,"",false);
        }
        html+='<h2 data-anchor="output">'+icon("hive")+'Model output'+tag+'</h2>';
        if(wire.response)html+=outputView(d,wire);
        else if(d.messages?.length)html+=piece("Assistant","",d.messages);
        else html+=t.status==="doing"?'<small>Waiting for a response</small>':'<small>No response recorded</small>';
        if(wire.inference)diagnostics+=piece("Ollama inference"+tag,"",wire.inference,"",false);
        if(wire.timing_ms)diagnostics+=piece("Transport timing (ms)"+tag,"",wire.timing_ms,"",false);
        if(wire.request||wire.response)diagnostics+=fold("Raw exchange"+tag,"",piece("Request","",wire.request)+piece("Response","",wire.response));
    }
    html+='<h2 data-anchor="effects">'+icon("forward")+'What happened next</h2>';
    html+=checklistEvidence(d);
    if(d.copied_receipt)html+=piece("Output copied from receipt","",d.copied_receipt);
    const repairs=d.format_repairs||d.format_changes;
    if(repairs?.length)html+=piece("Format handling","",repairs,"",false);
    if(d.tool_lookup?.error)html+=piece("Tool lookup error","",d.tool_lookup.error,"bad");
    if(d.note_error||d.note_omitted)html+=piece("Skill notice","",d.note_error||d.note_omitted,"bad");
    for(const r of Object.values(d.observations||{})){
        const outcome=r.outcome_unknown?"Unconfirmed result for ":r.ok===true?"Executed ":r.ok===false?"Failed ":"Unknown status for ";
        const detail=[submittedCall(r),r.elapsed_ms!=null?r.elapsed_ms+" ms":""].filter(Boolean).join(" · ");
        html+=piece(outcome+(r.operation||r.name),detail,r.output??r,
            r.ok===false&&!r.outcome_unknown?"bad":"result",r.ok===false,r.invocation);
    }
    if(d.dispatch?.slots)html+=piece("Todo dispatch","",d.dispatch,"",false);
    if(d.delivery)html+=piece("Delivered to user","",d.delivery.output,"",false);
    if(d.return_to)html+=jump(d.return_to.caller,"Returned to caller");
    if(d.error||d.provider_error)html+=piece(t.status==="rejected"?"Rejection reason":"Error","",d.error||d.provider_error,"bad");
    if(d.issues?.length)html+=piece("Archive notice","",d.issues);
    if(d.transitions?.length)diagnostics+=piece("State transitions","",d.transitions,"",false);
    if(d.timings_ms)diagnostics+=piece("Round timing (ms)","Model includes transport. Prepare excludes recall. Tool durations belong to the round that issued the calls.",d.timings_ms,"",false);
    if(d.retrieval_ms)diagnostics+=piece("Retrieval timing (ms)","Overlapping queries share work. Index includes new entries.",d.retrieval_ms,"",false);
    const vectors={};
    for(const [name,lookup] of Object.entries({tools:d.tool_lookup,checklists:d.note_lookup,memory:d.memory_lookup,knowledge:d.knowledge_lookup})){
        if(lookup?.cache){
            const {hits,indexed,changed,backend,disabled,pending_ranges,pending_owners,range_failure}=lookup.cache;
            vectors[name]={hits,indexed,changed,backend,disabled,pending_ranges,pending_owners,range_failure};
        }
    }
    if(Object.keys(vectors).length)diagnostics+=piece("Vector cache","Hits count reused document vectors. Indexed counts new document vectors.",vectors,"",false);
    if(selections)html+=fold("Recall selections","Candidates, selections and visible input",selections,"selectionTrace");
    if(d.usage)diagnostics+=piece("Token usage","",d.usage,"",false);
    if(d.window)diagnostics+=piece("Context window","Before generation",d.window,"",false);
    const turns=state.timeline.turns;
    const children=turns.filter(x=>x.caller===t.number);
    const next=turns.find(x=>x.number>t.number);
    html+='<div>'+children.map(x=>jump(x.number,"Child")).join("")+jump(t.returned,"Resumed in")+jump(next?.number,"Next input")+'</div>';
    if(!next&&t.status==="doing")html+="<small>In progress</small>";
    if(diagnostics)html+=fold("Diagnostics","Raw exchange, timing & cache",diagnostics,"inspectorStats");
    return html;
}
function navigation(){
    const turns=state.timeline.turns;
    const i=turns.findIndex(t=>t.number===state.number);
    if($("goRound").hidden&&document.activeElement!==$("round"))$("round").value=String(state.number);
    $("round").title="Jump to a round · Latest #"+turns.at(-1).number;
    $("prev").disabled=i<=0;
    $("next").disabled=i===turns.length-1;
    for(const el of document.querySelectorAll(".step.selected,.todoRound.selected"))el.classList.remove("selected");
    for(const el of document.querySelectorAll('.step[data-round="'+state.number+'"],.todoRound[data-round="'+state.number+'"]'))el.classList.add("selected");
}
function showRoundSection(name,invocation=""){
    const trace=$("trace");
    let target;
    if(name==="selections"){
        target=trace.querySelector(".selectionTrace");
        if(target)target.open=true;
    }else{
        const ref=invocation&&[...trace.querySelectorAll("details>code")].find(el=>el.textContent===invocation);
        if(ref){
            target=ref.parentElement;
            target.open=true;
        }else target=trace.querySelector('[data-anchor="'+name+'"]');
    }
    target?.scrollIntoView({block:"start"});
}
let detailKey=0;
let inspectorOrigin;
async function inspect(number,update=false,route){
    if(!update)setTracking(false);
    const t=state.timeline?.turns.find(row=>row.number===number);
    if(!t)return;
    const key=JSON.stringify([t,state.timeline.turns.some(x=>x.number>number),state.timeline.turns.filter(x=>x.caller===number).length]);
    if(lastDetail===key||state.loadingRound===key)return;
    state.loadingRound=key;
    const serial=++detailKey;
    if(state.number!==number){
        $("trace").textContent="Loading round…";
        $("expandRound").textContent="Expand all";
        $("goRound").hidden=true;
        $("round").setCustomValidity("");
        $("round").value=String(number);
        $("trace").scrollTop=0;
        lastDetail="";
    }
    state.number=number;
    if(!route)setURL();
    if($("detail").hidden)inspectorOrigin=document.activeElement;
    $("detail").hidden=false;
    syncLayers();
    navigation();
    let r;
    try{r=await api("ticket-replay",{id:state.id,number,pair:true});}
    catch(e){
        if(serial!==detailKey)return;
        lastDetail="";
        $("trace").textContent="Could not load round "+number+". "+e.message;
        return;
    }finally{
        if(serial===detailKey)state.loadingRound="";
    }
    if(serial!==detailKey)return;
    const open=[...$("trace").querySelectorAll("details")].map(el=>el.open);
    const top=$("trace").scrollTop;
    $("trace").innerHTML=roundView(r.detail,t);
    for(const button of $("trace").querySelectorAll("[data-compare],[data-fork]")){
        const chat=state.id;
        button.onclick=handle(()=>comparePrompts(chat,r.detail,Number(button.dataset.fork??button.dataset.compare),
            button.hasAttribute("data-fork")));
    }
    [...$("trace").querySelectorAll("details")].forEach((el,i)=>{el.open=i<open.length?open[i]:$("roundMode").getAttribute("aria-pressed")==="true"&&el.open;});
    $("trace").scrollTop=top;
    if(t.status!=="doing")lastDetail=key;
}
function closeDetail(){
    detailKey++;
    state.loadingRound="";
    state.number=0;
    lastDetail="";
    $("detail").hidden=true;
    syncLayers();
    if(inspectorOrigin){
        const n=inspectorOrigin.dataset.round;
        const target=inspectorOrigin.isConnected?inspectorOrigin:n&&document.querySelector('main button[data-round="'+Number(n)+'"]:not([hidden])');
        if(target&&target.getClientRects().length)target.focus();
        else document.querySelector('#views [aria-pressed="true"]')?.focus();
        inspectorOrigin=null;
    }
    $("trace").textContent=$("round").value="";
    setTracking(false);
    for(const el of document.querySelectorAll(".step.selected,.todoRound.selected"))el.classList.remove("selected");
}
function automaticTitle(source,settings=hiveSettings){
    const cap=Math.min(settings.title_preview_chars,settings.title_chars);
    const chars=Array.from(source);
    const preview=chars.slice(0,cap).join("");
    return chars.length>cap?preview.replace(/\s+\S*$/,""):preview;
}
async function submit(interrupt=false){
    const text=$("message").value,id=state.id,version=state.version;
    if(sending||$(interrupt===true?"redirect":"submit").disabled)return;
    if(interrupt===true&&!confirm("Replace the unfinished task and any queued messages with this instruction? Completed actions will not be undone. Check any unconfirmed tool effects first."))return;
    sending=true;
    composer();
    try{
        let created=id;
        const profile=$("model").value;
        const acknowledge=interrupt===true?state.timeline?.uncertain:undefined;
        const options=!id&&draftOptions.get(project())||{};
        const {title,task,tool_access,before_done,limits}=options;
        const input=id?{id,text,llm_profile:profile,interrupt:interrupt===true,acknowledge}:
            {project:project(),goal:text.trim()?text:undefined,title:title||automaticTitle(text.trim()||task||title),
                task,meta:{llm_profile:profile,tool_access,before_done,limits}};
        rememberDraft();
        const draft=draftKey(),saved=drafts.get(draft),signature=JSON.stringify(input);
        let request_id=saved.pending.find(item=>item.signature===signature)?.key;
        if(!request_id){
            request_id=Array.from(crypto.getRandomValues(new Uint32Array(hiveSettings.request_id_words)),n=>n.toString(16).padStart(8,"0")).join("");
            saved.pending.push({signature,key:request_id});
        }
        if(!persistDrafts())banner("Draft storage is unavailable. Check the chat before retrying after a reload.");
        const result=await api(id?"ticket-message":"ticket-create",{...input,request_id});
        if(!id){
            created=result.id||result.rec?.id;
            if(!created)throw Error("Creation was not acknowledged. Refresh chats.");
        }
        const current=drafts.get(draft);
        if(current?.pending===saved.pending){
            const pending=current.pending.filter(item=>item.key!==request_id);
            if(current.text!==text||current.profile!==profile||current.options!==saved.options)
                drafts.set(draft,{...current,pending});
            else{
                if(pending.length)drafts.set(draft,{pending});
                else drafts.delete(draft);
                if(!id)draftOptions.delete(input.project);
                if(draftKey()===draft&&$("message").value===text)$("message").value="";
            }
            persistDrafts();
        }
        if(state.version!==version)return;
        state.quickUntil=performance.now()+hiveSettings.quick_refresh_ms;
        await Promise.all([id?refresh():openTicket(created),tickets()]);
    }finally{sending=false;composer();}
}
const boxes=()=>[...$("selection").querySelectorAll("input")];
const checked=()=>boxes().filter(x=>x.checked).map(x=>x.value);
function selection(){
    const n=checked().length;
    $("all").indeterminate=n>0&&n!==boxes().length;
    $("all").checked=n>0&&n===boxes().length;
    const rows=state.tickets.filter(t=>checked().includes(t.id));
    $("bulkPause").disabled=!n||rows.some(t=>!["Working","Starting","Queued","Needs attention"].includes(phase(t)));
    $("bulkArchive").disabled=!n||rows.some(t=>t.archived);
    $("bulkRestore").disabled=!n||rows.some(t=>!t.archived);
    $("review").disabled=!n;
    $("review").textContent=n?"Delete selected ("+n+")":"Delete selected";
}
let removal;
async function manage(){
    await tickets();
    const archived=state.tickets.filter(t=>t.archived).length;
    $("scope").textContent=currentProject()?.name+" · "+plural(state.tickets.length,"chat")+
        (archived?" including "+archived+" archived":"");
    $("selection").innerHTML=state.tickets.map(t=>'<label><input type="checkbox" value="'+esc(t.id)+'"><span>'+
        esc(t.title)+'<small>'+esc(t.id)+(t.archived?" · Archived":"")+" · "+esc(ticketStatus(t))+'</small></span></label>').join("");
    selection();
    $("manager").showModal();
}
function review(){
    removal={project:project(),ids:checked(),owners:owners(state.tickets.filter(t=>checked().includes(t.id))),permanent:true};
    const n=removal.ids.length;
    $("question").textContent="Permanently delete "+n+" chat"+(n===1?"":"s")+"?";
    $("warning").textContent=deleteText(removal.project,n,false);
    const active=state.tickets.filter(t=>removal.ids.includes(t.id)&&busyTicket(t));
    $("erase").disabled=!!active.length;
    $("problem").textContent=active.length?"Pause first · "+active.map(t=>t.id).join(", "):"";
    $("confirm").showModal();
    $("confirm").querySelector("[data-dismiss]").focus();
}
async function erase(){
    $("erase").disabled=true;
    try{
        const r=await api("ticket-delete",removal);
        if(r.deleted?.length!==removal.ids.length)throw Error("Deletion not confirmed. Refresh the chat list.");
        $("confirm").close();
        $("manager").close();
        if(removal.ids.includes(state.id))await showPage("project");
        for(const id of removal.ids){drafts.delete(id);}persistDrafts();
        await tickets();if(state.page)await showPage(state.page);flash("Deleted "+plural(removal.ids.length,"chat"));
    }catch(e){if($("confirm").open)$("problem").textContent=e.message;else banner(e.message);}
    finally{$("erase").disabled=false;}
}
const nodeLabels={online:"Online",draining:"Draining",offline:"Offline"};
function showAccount(auth){
    $("logout").hidden=!auth.enabled;
    $("identity").textContent=auth.username||(auth.enabled?"Signed in":"Login disabled");
    $("account").textContent=[auth.enabled?"Login enabled":"Login disabled",auth.username&&"Account "+auth.username].filter(Boolean).join(" · ");
    const warning=auth.default_password?"Default or empty password. Change the password before exposing this console to others.":auth.warning;
    $("authWarning").hidden=!warning;
    $("authWarning").textContent=warning||"";
    $("authWarning").title=auth.warning||"";
}
function nodeTime(value){
    if(!value)return "never";
    return new Date(Number(value)*1000).toLocaleString();
}
function paintCluster(result){
    const rows=Array.isArray(result?.nodes)?result.nodes:[];
    if(!rows.length){
        $("clusterList").innerHTML='<p class="reading">No nodes registered yet.</p>';
        return;
    }
    $("clusterList").innerHTML='<p>Heartbeat expiry · '+esc(result.ttl_seconds)+' s</p>'+rows.map(n=>{
        const actions=[];
        if(n.state!=="online")
            actions.push('<button data-node-action="online" data-node-id="'+esc(n.id)+'">Bring online</button>');
        if(n.state==="online"||!n.alive&&n.desired_state!=="draining")
            actions.push('<button data-node-action="drain" data-node-id="'+esc(n.id)+'">Drain</button>');
        if(n.desired_state!=="offline")
            actions.push('<button data-node-action="offline" data-node-id="'+esc(n.id)+'">Take offline</button>');
        if(n.removable)
            actions.push('<button class="danger" data-node-action="remove" data-node-id="'+esc(n.id)+'">Remove</button>');
        const chats=(Array.isArray(n.leases)?n.leases:[]).map(l=>esc(l.ticket||l.owner)).join(", ");
        const load=n.load||{},event=n.last_event;
        return '<section class="intent"><small>'+esc(nodeLabels[n.state]||n.state)+(n.is_self?" · this node":"")+
            '</small><h2>'+esc(n.name||n.id)+'</h2><p><code>'+esc(n.id)+'</code>'+
            (n.endpoint?' · '+esc(n.endpoint):'')+'</p><small>Heartbeat '+esc(nodeTime(n.last_seen))+
            ' · active chats '+esc(n.active_tickets)+' · sessions '+esc(load.active_sessions??"")+'</small>'+
            '<small>Desired · '+esc(nodeLabels[n.desired_state]||n.desired_state)+' · '+(n.alive?"Alive":"Not alive")+
            ' · heartbeat age '+esc(n.heartbeat_age_s==null?"unknown":Math.ceil(n.heartbeat_age_s)+" s")+'</small>'+
            '<p>Last event · '+(event?esc(event.action)+" · "+esc(nodeTime(event.at))+(event.reason?" · "+esc(event.reason):""):"None")+'</p>'+
            (chats?'<p>Chats: '+chats+'</p>':'')+
            (n.reason?'<small>'+esc(n.reason)+'</small>':'')+
            (actions.length?'<label class="field">Reason for state change (optional)<input name="reason"></label><div class="line">'+actions.join("")+'</div>':'')+'</section>';
    }).join("");
}
async function refreshCluster(){
    $("clusterError").hidden=true;
    paintCluster(await api("nodes-list"));
}
async function showCluster(){
    await refreshCluster();
    $("clusterDialog").showModal();
}
async function clusterAction(button){
    const id=button.dataset.nodeId, action=button.dataset.nodeAction;
    if(action==="remove"&&!confirm("Delete the stopped node record for "+id+"? Its event history will be removed."))return;
    const reason=action==="remove"?undefined:button.closest("section").querySelector('[name="reason"]').value.trim()||undefined;
    button.disabled=true;
    $("clusterError").hidden=true;
    try{
        await api("nodes-control",{id,action,reason});
        await refreshCluster();
    }catch(e){
        $("clusterError").textContent=e.message;
        $("clusterError").hidden=false;
    }finally{button.disabled=false;}
}
let previewFile;
async function start(){
    if(/Mac|iPhone|iPad/.test(navigator.platform))$("searchKey").textContent="⌘ K";
    for(const el of document.querySelectorAll("[data-icon]"))el.innerHTML=icon(el.dataset.icon);
    for(const el of document.querySelectorAll("[data-dismiss]"))el.onclick=()=>el.closest("dialog").close();
    $("open").onclick=()=>{sidebar(true);$("menu").focus();};
    $("menu").onclick=$("veil").onclick=()=>{sidebar(false);$("open").focus();};
    mobile.onchange=()=>sidebar(!mobile.matches);
    overlay.onchange=syncLayers;
    $("close").onclick=$("roundBack").onclick=backToTicket;
    $("scroll").onscroll=position;
    $("latest").onclick=()=>{$("scroll").scrollTop=$("scroll").scrollHeight;};
    setupWorkspace();
    $("open-settings").onclick=handle(()=>window.openSettings());
    $("open-library").onclick=handle(()=>window.openLibrary());
    $("ticketOptions").onclick=handle(ticketOptions);
    $("new").onclick=handle(()=>openTicket());
    $("filter").oninput=paintTickets;
    $("filter").onkeydown=e=>{
        if(e.isComposing)return;
        const rows=$("tickets").querySelectorAll(".ticket");
        if(e.key==="ArrowDown"&&rows.length){
            e.preventDefault();
            rows[0].focus();
        }else if(e.key==="Enter"&&rows.length===1){
            e.preventDefault();
            rows[0].click();
        }
    };
    $("manage").onclick=handle(manage);
    $("bulkPause").onclick=()=>bulkAction("pause");
    $("bulkArchive").onclick=()=>bulkAction("archive");
    $("bulkRestore").onclick=()=>bulkAction("restore");
    $("recentChats").onclick=()=>selectHistory(false);
    $("archivedChats").onclick=()=>selectHistory(true);
    $("cluster").onclick=handle(showCluster);
    $("clusterRefresh").onclick=handle(refreshCluster);
    $("clusterList").onclick=e=>{
        const button=e.target.closest("[data-node-action]");
        if(button)clusterAction(button);
    };
    $("selection").onchange=selection;
    $("all").onchange=()=>{for(const b of boxes())b.checked=$("all").checked;selection();};
    $("review").onclick=review;
    $("erase").onclick=erase;
    $("refresh").onclick=handle(async()=>{
        if(!state.initialized)return location.reload();
        lastFiles="";
        await Promise.all([refreshModels(),state.page?showPage(state.page):Promise.all([tickets(),refresh()])]);
    });
    $("project").onchange=handle(async()=>{
        localStorage.setItem("hive.project",project());
        $("filter").value="";
        state.tickets=[];
        state.showArchived=false;
        await showPage("project");
    });
    $("tickets").onclick=handle(e=>{
        const reveal=e.target.closest(".revealTitle");
        if(reveal){
            const open=reveal.getAttribute("aria-expanded")!=="true";
            reveal.setAttribute("aria-expanded",String(open));
            reveal.setAttribute("aria-label",(open?"Collapse":"Show full")+" title of "+reveal.previousElementSibling.querySelector(".short").textContent);
            return;
        }
        const el=e.target.closest("[data-id]");
        if(el)return openTicket(el.dataset.id);
    });
    let fileVersion=0;
    const openFile=handle(async e=>{
        const el=e.target.closest("[data-path]");
        if(!el)return;
        const {path,fileReply:reply}=el.dataset;
        const row=reply!=null?replyAttachments(state.timeline.messages.filter(m=>m.kind==="delivery")[Number(reply)]).find(f=>f.path===path):{path};
        if(!row)throw Error("Attachment unavailable. Refresh this chat to check the reply.");
        if(el.hasAttribute("data-download"))return downloadOriginal(state.id,path,row.revision);
        return previewFile(path,row.revision,reply);
    });
    $("preview").onclose=()=>{
        if(!state.preview||$("preview").open)return;
        state.preview=null;
        if(history.state?.parent===routeHash())history.back();
        else routeURL(true);
    };
    previewFile=async(path,revision,reply,route)=>{
        const id=state.id;
        const dialog=$("preview"), preview=$("contents"), history=[];
        const current=++fileVersion;
        let serial=0, active=null;
        $("filename").textContent=path;
        $("fileVersionLabel").textContent=revision?"Attached to this reply":"Current version";
        $("fileQuery").value="";
        $("download").onclick=handle(()=>downloadOriginal(id,path,revision));
        preview.textContent="";
        $("fileFind").open=false;
        $("fileFind").hidden=$("filePaging").hidden=true;
        dialog.showModal();
        state.preview={path,reply};
        if(!route)routeURL();
        const imageType=/\.(png|jpe?g|webp)$/i.exec(path)?.[1].toLowerCase();
        if(imageType){
            $("filePosition").textContent="Loading image…";
            preview.classList.remove("markdown");
            let bitmap;
            const fresh=()=>current===fileVersion&&id===state.id&&dialog.open;
            try{
                const bytes=await originalBytes(id,path,revision);
                if(!fresh())return;
                const type="image/"+(imageType==="jpg"?"jpeg":imageType);
                bitmap=await createImageBitmap(new Blob([bytes],{type}));
                if(!fresh())return;
                const canvas=document.createElement("canvas");
                canvas.width=bitmap.width;
                canvas.height=bitmap.height;
                canvas.setAttribute("role","img");
                canvas.setAttribute("aria-label",path);
                canvas.getContext("2d").drawImage(bitmap,0,0);
                preview.replaceChildren(canvas);
                preview.scrollTop=preview.scrollLeft=0;
                $("filePosition").textContent=bitmap.width+" × "+bitmap.height+" · "+bytes.length.toLocaleString()+" bytes";
                $("download").onclick=handle(()=>saveBytes(path.split("/").at(-1),bytes));
            }catch(error){
                if(fresh())$("filePosition").textContent="Preview unavailable. Download the original to inspect it.";
            }finally{bitmap?.close();}
            return;
        }
        async function read(offset=0,keyword="",back=false){
            const attempt=++serial;
            const fresh=()=>attempt===serial&&current===fileVersion&&id===state.id&&dialog.open;
            $("filePosition").textContent="Reading…";
            try{
                const r=await api("ticket-file",{id,path,revision,offset,limit:Math.max(hiveSettings.file_page_chars,keyword.length),keyword:keyword||undefined});
                if(!fresh())return;
                const file=r.result||r;
                if(!file.exists)throw Error("File no longer available.");
                if(back)history.pop();
                else if(active)history.push(active);
                active={offset,keyword};
                const text=file.encoding==="utf8";
                $("fileFind").hidden=!text||!file.total;
                $("filePaging").hidden=!text||!(history.length||file.has_more||keyword);
                const end=file.offset+Array.from(file.text).length;
                $("filePosition").textContent=!text?"Binary file":file.matched===false?"No match in this file.":
                    !file.total?"Empty file":"Characters "+(file.offset+1).toLocaleString()+"–"+end.toLocaleString()+" of "+file.total.toLocaleString();
                const rich=text&&!keyword&&/\.(md|markdown)$/i.test(path);
                preview.classList.toggle("markdown",rich);
                if(rich)preview.innerHTML=renderText(file.text);
                else if(file.matched){
                    const mark=document.createElement("mark");
                    mark.textContent=keyword;
                    preview.replaceChildren(mark,file.text.slice(keyword.length));
                }else preview.textContent=text?file.text:"Download this file to open it.";
                preview.scrollTop=preview.scrollLeft=0;
                $("fileBack").disabled=!history.length;
                $("fileNext").disabled=!file.has_more;
                $("fileMatch").hidden=!keyword;
                $("fileMatch").disabled=file.next_match_offset==null;
                $("fileNext").onclick=()=>read(file.next_offset);
                $("fileMatch").onclick=()=>read(file.next_match_offset,keyword);
            }catch(err){if(fresh())$("filePosition").textContent=err.message;}
        }
        $("fileBack").onclick=()=>{const prev=history.at(-1);if(prev)read(prev.offset,prev.keyword,true);};
        $("fileSearch").onsubmit=event=>{event.preventDefault();read(0,$("fileQuery").value);};
        await read();
    };
    $("fileRows").onclick=openFile;
    function go(e){
        if(e.target.closest("[data-path]"))return openFile(e);
        const codeButton=e.target.closest("button[data-code]");
        if(codeButton)return handle(async()=>{
            const code=codeButton.closest(".codeBlock").querySelector("code");
            try{
                await navigator.clipboard.writeText(code.textContent);
                codeButton.textContent="Copied";
            }catch{
                window.getSelection().selectAllChildren(code);
                codeButton.textContent="Selected";
            }
            setTimeout(()=>codeButton.innerHTML=icon("copy")+"Copy code",hiveSettings.flash_ms);
        })(e);
        const copy=e.target.closest("button[data-copy]");
        if(copy)return handle(async()=>{
            const message=state.timeline.messages.filter(m=>m.kind==="delivery")[Number(copy.dataset.copy)];
            if(!message)return;
            try{
                await navigator.clipboard.writeText(message.content??"");
                flash("Reply copied");
            }catch{
                const selection=window.getSelection();
                selection.selectAllChildren(copy.closest(".reply").querySelector(".prose"));
                flash("Clipboard access unavailable. Copy the selected text.");
            }
        })(e);
        const reply=e.target.closest("button[data-reply]");
        if(reply){
            const index=Number(reply.dataset.reply);
            const message=state.timeline.messages.filter(m=>m.kind==="delivery")[index];
            if(message)saveBytes(state.id+"-round-"+(message.practice??index+1)+".md",message.content??"");
            return;
        }
        if(e.target.closest("[data-selections]"))return showRoundSection("selections");
        const el=e.target.closest("button[data-round]");
        if(el)return handle(async()=>{
            const number=Number(el.dataset.round);
            await inspect(number);
            if(state.number===number&&el.hasAttribute("data-execution"))showRoundSection("effects",el.dataset.execution);
        })(e);
    }
    $("messages").onclick=$("trace").onclick=$("contents").onclick=go;
    const relative=delta=>()=>{
        const turns=state.timeline.turns;
        const target=turns[turns.findIndex(t=>t.number===state.number)+delta];
        if(target)return inspect(target.number);
    };
    $("prev").onclick=handle(relative(-1));
    $("next").onclick=handle(relative(1));
    $("message").oninput=()=>{composer();rememberDraft();};
    $("model").onchange=()=>{composer();rememberDraft();};
    window.addEventListener("pagehide",rememberDraft);
    $("message").onkeydown=e=>{
        if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&!mobile.matches){
            e.preventDefault();$("send").requestSubmit();
        }
    };
    document.onkeydown=e=>{
        if(e.key==="Tab"&&overlay.matches&&!$("detail").hidden&&!document.querySelector("dialog[open]")){
            const tabs=[...$("detail").querySelectorAll("button:enabled,input:enabled,summary,a[href],[tabindex='0']")]
                .filter(el=>el.tabIndex>=0&&(el.checkVisibility?.({visibilityProperty:true})??
                    (el.getClientRects().length&&!el.closest("details:not([open]) > :not(summary)"))));
            if(document.activeElement===(e.shiftKey?tabs[0]:tabs.at(-1))){
                e.preventDefault();
                (e.shiftKey?tabs.at(-1):tabs[0]).focus();
            }
        }
        if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!state.number&&!document.querySelector("dialog[open]")){
            e.preventDefault();
            sidebar(true);
            $("filter").focus();
            $("filter").select();
            return;
        }
        if(e.key==="Escape"&&!document.querySelector("dialog[open]")){
            if(state.number)backToTicket();
            else if(mobile.matches&&document.body.classList.contains("nav-open")){
                sidebar(false);
                $("open").focus();
            }
        }
    };
    $("send").onsubmit=handle(()=>submit());
    $("redirect").onclick=handle(()=>submit(true));
    async function changePause(id,resume,reason){
        state.pausing=true;
        state.pausingAction=resume?"resume":"pause";
        $("pause").disabled=true;
        $("pause").textContent=resume?"Resuming…":"Pausing…";
        try{
            await api(resume?"ticket-unfreeze":"ticket-freeze",{id,reason});
            if(id!==state.id)return;
            if(!resume)$("editor").close();
            await refresh();await tickets();
        }finally{
            state.pausing=false;
            state.pausingAction="";
            const tr=state.timeline;
            $("pause").disabled=!!tr?.pausing;
            $("pause").textContent=tr?.pausing?"Pausing…":tr?.status==="frozen"?"Resume":"Pause";
        }
    }
    $("pause").onclick=handle(()=>{
        const id=state.id;
        if(state.timeline.status==="frozen")return changePause(id,true);
        editForm("Pause chat?",form('<p>'+esc(state.timeline.title)+'</p><label class="field">Pause reason (optional)<input name="reason"></label>',"Pause chat"),
            values=>changePause(id,false,values.reason.trim()||undefined));
    });
    $("logout").onclick=handle(async()=>{
        try{await api("auth-logout",{token:decodeURIComponent(document.cookie.split("; ").find(x=>x.startsWith("hive_token="))?.slice("hive_token=".length)||"")});}
        finally{cookie("");location.replace("/login.html");}
    });
    const [projects,auth,access]=await Promise.all([api("projects-list"),api("auth-status"),
        api("library-control",{section:"access"}).catch(()=>null),refreshModels()]);
    toolAccessModes=access?.access_modes||[];
    populateProjects(projects.items);
    showAccount(auth);
    await locate(projects);
    state.initialized=true;
    document.body.classList.remove("booting");
    let nextRefresh=0;
    setInterval(async()=>{
        if(refreshing||pendingRoute||sending||document.hidden||state.page||document.querySelector("dialog[open]"))return;
        const active=state.timeline&&["Starting","Working","Queued"].includes(phase(state.timeline));
        const fast=active&&state.view==="chat"&&!state.number&&performance.now()<(state.quickUntil||0);
        if(!fast&&performance.now()<nextRefresh)return;
        nextRefresh=performance.now()+(active?hiveSettings.active_ms:hiveSettings.idle_ms);
        if(!state.id||state.timeline?.status==="closed"){
            if(state.tickets.some(t=>busyTicket(t))){
                refreshing=true;
                try{await tickets();}catch(e){banner(e.message);}finally{refreshing=false;}
            }
            return;
        }

        refreshing=true;
        try{await refresh();}catch(e){banner(e.message);}finally{refreshing=false;}
    },hiveSettings.poll_ms);
}
if($("login"))signIn();
else document.addEventListener("DOMContentLoaded",()=>handle(start)());

function operationsOf(turn){return (turn.executed||[]).filter(name=>name!=="done")}
