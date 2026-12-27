"use strict";

function promptFields(detail,body){
    const fields=[], labels={base:"Hive prompt",rules:"Response rules",tools:"Available tools",
        notes:"Checklist Notes",state:"Current state",guidance:"Turn guidance"};
    const add=(title,original,address)=>fields.push({title,original,baseline:original,text:original,address});
    for(const [message,m] of body.messages.entries()){
        if(typeof m.content!=="string" || !["system","user"].includes(m.role))continue;
        const rows=m.role==="system"?systemSections(detail.origins||{},m.content,message):[];
        if(rows.length)rows.forEach(({key,text})=>add(labels[key]||key,text,{message}));
        else add(m.role==="system"?"System prompt":"Task and receipts",m.content,{message});
    }
    for(const {function:fn} of body.tools||[]){
        const tool=fn.name;
        add(tool+" · Description",fn.description||"",{tool});
        function parameters(schema,path){
            for(const [key,prop] of Object.entries(schema.properties||{})){
                const parameter=[...path,key];
                add(tool+" · "+parameter.join("."),prop.description||"",{tool,parameter});
                parameters(prop,parameter);
            }
        }
        parameters(fn.parameters,[]);
    }
    return fields;
}

function promptEdits(fields,side){
    const edits=[],messages=new Map();
    for(const field of fields){
        const {original,address}=field,text=field[side];
        if(address.message!==undefined){
            const n=address.message;
            if(!messages.has(n))messages.set(n,{message:n,original:"",text:""});
            const m=messages.get(n);
            m.original+=original;
            m.text+=text;
        }else if(text!==original)edits.push({...address,original,text});
    }
    return edits.concat([...messages.values()].filter(e=>e.text!==e.original));
}

function sampleLabel(sample){
    const names=sample.calls.map(c=>(c.function||c).name||"Unknown").join(" → ");
    return sample.verdict==="Proposed"?names:sample.verdict;
}

function comparePair(a,b){
    if(a.verdict!==b.verdict)return a.verdict+" vs "+b.verdict;
    if(a.verdict==="Reply")return a.text===b.text?"Identical replies":"Different replies";
    if(a.verdict!=="Proposed")return a.verdict+" on both sides";
    const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==="object"?
        Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
    if(sampleLabel(a)!==sampleLabel(b))return "Different calls";
    return JSON.stringify(canonical(a.calls))===JSON.stringify(canonical(b.calls))?
        "Same calls and arguments":"Same calls, different arguments";
}

function callPreview(op){
    const args=op.arguments;
    if(!args||typeof args!=="object"||Array.isArray(args))return piece(op.name||"Call","",args);
    const fields=Object.entries(args).map(([key,v])=>{
        const text=typeof v==="string"?v:JSON.stringify(v,null,2);
        return '<dt>'+esc(key)+'</dt><dd dir="auto">'+esc(text)+'</dd>';
    }).join("");
    return fold(op.name||"Call","",'<dl>'+fields+'</dl>',"",fields.length<hiveSettings.call_fold_chars);
}

function sampleOutput(sample){
    const stats=[sample.finish, sample.usage?.completion_tokens!=null?sample.usage.completion_tokens+" output tokens":"",
        sample.inference?.generation_ms!=null?(sample.inference.generation_ms/1000).toFixed(2)+" s generation":""];
    let html="<small>"+esc(stats.filter(Boolean).join(" · "))+"</small>";
    if(sample.diagnostic)html+='<p class="sampleError">'+esc(sample.diagnostic)+'</p>';
    for(const [index,response] of Object.entries(sample.note_responses||{}))
        html+=fold("Note "+index,"Validated response",publicNoteResponse(response));
    for(const row of sample.calls){
        const op=row.function||row;
        html+=callPreview(op);
    }
    if(sample.text)html+=piece("Text","",sample.text);
    if(sample.usage)html+=piece("Token usage",sample.target_profile||"",sample.usage,"",false);
    if(sample.repairs?.length)html+=piece("Format repairs","",sample.repairs);
    return html;
}

function comparePrompts(id,detail,exchange){
    const dialog=$("compare"),picker=$("promptField"),edit=$("editedPrompt"),count=$("pairCount"),
        status=$("compareStatus"),results=$("compareResults"),run=$("samplePrompts"),stop=$("stopSamples");
    const number=detail.practice_id,body=json(detail.wire[exchange].request),fields=promptFields(detail,body);
    const saved=detail.messages?.at(-1);
    if(!fields.length)throw Error("No editable text was recorded for this round.");
    const baseline=$("originalPrompt"),session={};dialog.comparison=session;
    const target=$("compareProfile"),notice=$("profileNotice"),once=$("sampleOnce");
    target.replaceChildren(new Option("Recorded PC · "+body.model,"pc"));
    for(const option of $("model").options){
        if(option.value&&option.value!=="pc")target.add(new Option(option.textContent,option.value));
    }
    const warning=()=>{
        notice.textContent=target.selectedOptions[0].textContent+" receives the messages, Memory, Notes, tool definitions and receipts. Provider charges may apply for each decision. Continuing a fork keeps its starting profile.";
    };
    target.onchange=()=>{
        warning();
        if(target.value!=="pc"&&$("forkStudy").value!=="selector"){
            $("forkStudy").value="control";$("forkStudy").onchange();
        }
    };
    warning();
    $("compareTitle").textContent="Compare prompts · Round "+number;
    const thinking=typeof body.think==="boolean"?(body.think?"on":"off"):body.think??"default";
    $("compareSource").textContent=body.model+" · "+wireChannel(body)+" · "+(body.options.num_ctx??"Default")+" context · Thinking "+thinking;
    $("recordedOutput").innerHTML=saved && detail.wire.length===1?
        fold("Recorded output",detail.operation||detail.status,sampleOutput({
            calls:saved.tool_calls||[],text:saved.content,finish:saved.finish,usage:detail.usage,note_responses:detail.note_responses,
            inference:detail.wire[exchange].inference,diagnostic:detail.error})):"";
    picker.replaceChildren(...fields.map((field,i)=>new Option(field.title,i)));
    const preferred=fields.findIndex(f=>f.title==="Response rules");
    picker.selectedIndex=preferred<0?0:preferred;
    function select(){
        const field=fields[picker.selectedIndex];
        baseline.value=field.baseline;edit.value=field.text;
    }
    function changes(){
        const changed=[0,0];
        fields.forEach((field,i)=>{
            const a=field.baseline!==field.original,b=field.text!==field.original;
            if(a)changed[0]++;
            if(b)changed[1]++;
            const badge=a&&b?"AB":a?"A":b?"B":"";
            picker.options[i].text=(badge?badge+" · ":"")+field.title;
        });
        $("editCount").textContent="Edits · A "+changed[0]+" · B "+changed[1];
        $("resetPrompt").disabled=!changed.some(Boolean);
        run.disabled=fields.every(f=>f.baseline===f.text);
        status.textContent="";results.replaceChildren();
    }
    picker.onchange=select;
    baseline.oninput=()=>{fields[picker.selectedIndex].baseline=baseline.value;changes();};
    edit.oninput=()=>{fields[picker.selectedIndex].text=edit.value;changes();};
    $("resetPrompt").onclick=()=>{for(const f of fields)f.baseline=f.text=f.original;select();changes();};
    function busy(on){
        $("forkMode").disabled=target.disabled=on;run.hidden=once.hidden=on;
        stop.hidden=!on;stop.disabled=false;
        count.disabled=baseline.disabled=edit.disabled=$("resetPrompt").disabled=on;
    }
    count.value=hiveSettings.comparison_pairs;busy(false);select();changes();
    let stopped=false;
    const closeFork=checkpointFork(dialog,session,{id,number,exchange});
    dialog.onclose=()=>{stopped=true;dialog.comparison=null;closeFork();};
    stop.onclick=()=>{stopped=true;stop.disabled=true;status.textContent="Stopping after this sample…";};
    once.onclick=async()=>{
        stopped=false;busy(true);results.replaceChildren();
        status.textContent="Sampling A…";
        try{
            const sample=await api("ticket-compare",{id,number,exchange,target_profile:target.value,edits:promptEdits(fields,"baseline")});
            if(dialog.comparison!==session)return;
            status.textContent=sample.target_profile+" · "+sampleLabel(sample);
            results.innerHTML=sampleOutput(sample)+(sample.request?piece("Submitted request","",sample.request,"",false):"");
        }catch(e){
            if(dialog.comparison===session)status.textContent="Replay interrupted. "+e.message;
        }finally{
            if(dialog.comparison===session)busy(false);
        }
    };
    run.onclick=async()=>{
        if(!count.reportValidity())return;
        const total=count.valueAsNumber,edits=["baseline","text"].map(key=>promptEdits(fields,key));
        if(!Number.isSafeInteger(total)||total<1||run.disabled)return;
        stopped=false;busy(true);results.replaceChildren();
        const sides=["A","B"],counts=[new Map(),new Map()];
        let samples=0;
        try{
            for(let i=0;i<total&&!stopped;i++){
                const group=document.createElement("section"),pair=[];
                group.innerHTML="<h2>Pair "+(i+1)+"</h2>"+'<div class="comparison"><div></div><div></div></div>';
                results.append(group);
                for(const side of i%2?[1,0]:[0,1]){
                    if(stopped)break;
                    status.textContent="Running "+sides[side]+" · Pair "+(i+1)+" of "+total;
                    const sample=await api("ticket-compare",{id,number,exchange,target_profile:target.value,edits:edits[side]});
                    if(!dialog.open||dialog.comparison!==session)return;
                    pair[side]=sample;
                    if(pair[0]&&pair[1])group.firstElementChild.textContent+=" · "+comparePair(...pair);
                    const label=sampleLabel(sample);
                    counts[side].set(label,(counts[side].get(label)||0)+1);
                    group.lastElementChild.children[side].innerHTML="<strong>"+sides[side]+" · "+esc(label)+"</strong>"+sampleOutput(sample)+
                        (sample.request?piece("Submitted request",sample.target_profile,sample.request,"",false):"");
                    samples++;
                }
            }
            const summary=counts.map((map,i)=>sides[i]+" · "+[...map].map(([k,n])=>n+" × "+k).join(", "));
            status.textContent=[(stopped?"Stopped · ":"")+samples+" samples",...summary].join("\n");
        }catch(e){
            if(dialog.comparison===session)status.textContent="Comparison interrupted. "+e.message;
        }finally{
            if(dialog.comparison===session)busy(false);
        }
    };
    dialog.showModal();dialog.scrollTop=0;
}

function publicNoteResponse(response){
    if(response&&typeof response.applies_to_current_practice==="string"&&
        typeof response.use_checklist==="string"&&(response.how===null||typeof response.how==="string")){
        return '<p><b>Applies here</b> '+esc(response.applies_to_current_practice)+
            ' · <b>Would use Checklist</b> '+esc(response.use_checklist)+'</p>'+
            '<p dir="auto"><b>How</b> '+(response.how===null?'<i>Unspecified (null)</i>':esc(response.how))+'</p>';
    }
    return '<p class="absent">No validated response recorded</p>';
}

function decisionNotes(row){
    const required=row.note_response_indices||[],responses=row.note_responses||{};
    const shown=(row.notes||[]).filter(m=>m.shown);
    const indices=row.note_responses_enabled?required:shown.map(m=>m.index);
    const title=row.note_responses_enabled?"Note responses · "+required.length+" required":"Control · standard response format · Optional Notes";
    const rows=indices.map(index=>{
        const match=shown.find(m=>m.index===index),response=responses[index];
        const question=row.note_responses_enabled&&row.note_questions?.[index];
        const prompt=typeof question==="string"&&question.trim()?
            '<p class="noteQuestion" dir="auto">'+esc(question)+'</p>':
            '<strong>Note '+esc(String(index))+'</strong> '+esc(match?.overview||"Description unavailable");
        const value=row.note_responses_enabled?publicNoteResponse(response):"";
        return '<div>'+prompt+value+'</div>';
    });
    return '<div class="decisionNotes"><b>'+title+'</b>'+(rows.join("")||
        '<p>No visible Notes recorded.</p>')+'</div>';
}

function selectorTrace(row){
    const events=Array.isArray(row.recall_events)?row.recall_events:null;
    function publicRequest(request){
        const publicFields=({reasoning_content,reasoning_details,...fields})=>{
            for(const key of ["thinking","reasoning"])if(typeof fields[key]==="string")delete fields[key];
            return fields;
        };
        const copy=publicFields(request);
        if(Array.isArray(copy.messages))copy.messages=copy.messages.map(message=>{
            const fields=publicFields(message);
            if(Array.isArray(fields.content))fields.content=fields.content.filter(
                part=>!["thinking","redacted_thinking","reasoning"].includes(part.type));
            return fields;
        });
        return copy;
    }
    const details=row.request?[piece("Model input","",publicRequest(row.request),"forkInput",false)]:[];
    function selection(source,label,lookup){
        const trace=lookup?.rerank, batches=trace?.batches||[trace];
        for(const [index,batch] of batches.entries()){
            if(!batch?.request)continue;
            const name=label+(trace.batches?" · Batch "+(index+1):"");
            const status=batch.reused?"Reused":batch.state==="selected"?"":"No validated answer";
            details.push(piece(name+" selector input",status,publicRequest(batch.request),"selectorInput",false));
            details.push(citedSources(batch,name+" · ",false));
            if(batch.state==="selected"&&typeof batch.response==="string")
                details.push(piece(name+" public answer",status,batch.response,"selectorAnswer",false));
        }
        const candidates=trace?.shortlisted??lookup?.shortlist?.length??
            lookup?.candidates?.filter(c=>Number.isInteger(c.position)).length;
        const count=Number.isSafeInteger(candidates)?plural(candidates,"candidate"):
            lookup?.state==="no_history"?"0 candidates":"Count unavailable";
        const records=events?.filter(e=>e.source===source)||[];
        const calls=records.filter(e=>e.state==="answered"||e.state==="failed");
        const failed=calls.filter(e=>e.state==="failed").length;
        const reused=records.filter(e=>e.state==="reused").length;
        const picks=trace?.state==="selected"&&Array.isArray(trace.selected)&&
            trace.selected.every(Number.isSafeInteger)?trace.selected:null;
        const unresolved=batches.some(batch=>batch?.unresolved_sources?.length);
        const result=picks?(picks.length?"Positions "+picks.join(", "):unresolved?"No resolved citations":"Selected none"):
            !lookup?"No selection record":lookup.state==="no_history"?"No history":trace?.state==="no_candidates"?"No candidates":
            trace?.reason==="disabled"||lookup.state==="disabled"?"Selection disabled":
            trace?.state==="unavailable"||lookup.state==="failed"?"Selection unavailable":"No selection";
        const activity=[];
        if(calls.length){
            activity.push(plural(calls.length,"request"));
            const modes=new Set(batches.filter(b=>b?.request&&!b.reused).map(b=>b.request.local_think));
            if(modes.has(false))activity.push("thinking off");
            if(modes.has(true))activity.push("thinking on");
            if(failed)activity.push(failed+" failed");
        }else activity.push(events?"No request sent":"Requests not recorded");
        if(reused)activity.push(reused+" reused");
        if(Number.isFinite(trace?.elapsed_ms))activity.push(trace.elapsed_ms+" ms");
        const usage=usageStats(calls);
        const tokens=(n,reports)=>numberLabel(n)+(reports&&reports<calls.length?" ("+reports+"/"+calls.length+")":"");
        const totals=calls.map(e=>e.usage?.total_tokens).filter(Number.isSafeInteger);
        const measured=usage.inputs||usage.outputs?tokens(usage.input,usage.inputs)+' in / '+tokens(usage.output,usage.outputs)+' out':
            totals.length?tokens(totals.reduce((a,b)=>a+b),totals.length)+' total':'unreported';
        return '<dt>'+label+'<small>'+count+'</small></dt><dd data-source="'+source+'"><b'+(picks?' class="selected"':'')+'>'+esc(result)+
            '</b><small>'+esc(activity.join(" · "))+'</small>'+(calls.length?'<small>Tokens · '+measured+'</small>':'')+'</dd>';
    }
    const offered=row.tool_sources&&Object.keys(row.tool_sources), memory=row.memory_lookup?.shown;
    const notes=row.notes?.filter(n=>n.shown);
    const visible=[offered?plural(offered.length,"tool")+" offered":"Offers not recorded",
        notes?plural(notes.length,"Note")+" shown":"", memory?"Memory shown "+memory.length:""].filter(Boolean);
    const candidate=n=>Number.isSafeInteger(n)?" (candidate "+n+")":"";
    const menu=[offered?.join(", "),notes?.map(n=>"Note "+n.index+candidate(n.candidate_number)+" · "+n.overview).join("\n"),
        memory?.map(m=>"Memory "+m.index+candidate(m.position)+" · Round "+m.number).join("\n")].filter(Boolean).join("\n");
    return '<dl class="selectorTrace" aria-label="Local PC selection">'+selection("tools","Tools",row.tool_lookup)+
        selection("notes","Notes",row.note_lookup)+selection("memory","Memory",row.memory_lookup)+
        '</dl>'+fold("Visible input",visible.join(" · "),'<p class="decisionAction">Check receipts for execution.</p>'+
            '<div class="value">'+esc(menu)+'</div>'+details.join(""));
}

function branchFiles(rows){
    return rows.reduce((total,row)=>total+(row.files?.length||0),0);
}
function forkTrace(row,paired=false,selector=false){
    const names=row.calls.map(c=>(c.function||c).name).join(" → ");
    const status=[row.rebuilt?"Rebuilt input":"",row.layout==="unchanged"?"Original layout":row.layout,row.layout_reason,row.note_omitted?"Note omitted":"",
        row.restored?"Restored read · no new inference":"",row.returned?"Child returned":"",row.delivered?"Private reply":"",
        row.diagnostic?"Diagnostic":"",row.repairs?.length?"Repaired":""].filter(Boolean);
    for(const r of row.receipts){
        if(r.continued_from)status.push("Continued "+r.continued_from);
        if(r.repeat_of)status.push("Same content as "+r.repeat_of);
        if(r.cursor)status.push("Next "+r.cursor.field+" "+r.cursor.value);
    }
    let html=selector?selectorTrace(row):piece("Model input","",row.request,"",false);
    if(!selector&&row.memory_lookup)html+=piece("Memory · before this decision",row.memory_lookup.state,row.memory_lookup,"",false);
    if(paired||row.note_responses_enabled){
        if(!selector||row.note_responses_enabled)html+=decisionNotes(row);
        const body=json(row.text),requested=Array.isArray(body?.calls)?body.calls.filter(c=>typeof c?.name==="string"):[];
        const decision=names||requested.map(c=>c.name).join(" → ")||(row.operation==="text"?"Reply":row.operation);
        html+='<p class="decisionAction"><b>Decision</b> '+esc(decision||"No decision recorded")+
            ' · '+esc(row.receipts.length+(row.receipts.length===1?" receipt":" receipts"))+'</p>';
        if(typeof body?.reply==="string"&&body.reply!==row.output)html+=piece("Proposed reply","",body.reply);
        if(!row.calls.length)for(const call of requested)html+=callPreview(call);
        for(const call of row.calls)html+=callPreview(call.function||call);
        if(row.diagnostic)html+='<p class="sampleError">'+esc(row.diagnostic)+'</p>';
    }else{
        if(row.notes?.length)html+=piece("Checklist Notes","Matched and shown",row.notes,"",false);
        html+=sampleOutput(row);
    }
    for(const r of row.receipts){
        html+=fold(r.invocation+" · "+r.name,r.outcome_unknown?"Unconfirmed":r.ok?"OK":"Error",
            piece("Arguments","",r.arguments)+piece("Receipt","",r.header+"\n"+r.text));
    }
    if(row.delivery){
        html+=piece("Private reply","Branch only",row.delivery.content)+
            '<div>'+evidenceSummary(row.delivery)+'</div>'+replyActions(row.delivery,"Includes activity before the checkpoint in this request.",true);
    }else if(row.output!=null)html+=piece("Root output","Private",row.output);
    if(paired||row.note_responses_enabled){
        html+=fold("Decision details",row.finish||"",sampleOutput({...row,calls:[],diagnostic:null,text:"",note_responses:null})+
            (row.text?piece("Original model output","",row.text):""));
    }
    return fold((row.phase?row.phase+" · ":"")+"Round "+row.number+" · "+(names||row.operation||row.finish),
        [row.path?"Todo "+row.path:"Root",...status].join(" · "),html,"",paired);
}

function checkpointFork(dialog,session,origin){
    const start=$("forkNew"),stop=$("forkStop"),more=$("forkMore"),save=$("forkExport"),
        count=$("forkCount"),prompt=$("forkPrompt"),note=$("forkNote"),status=$("forkStatus"),
        results=$("forkResults"),single=$("singleMode"),fork=$("forkMode");
    const current=()=>dialog.open&&dialog.comparison===session;
    const automatic=$("forkAuto"),file=$("forkImport"),saved=$("forkSaved"),restore=$("forkRestore");
    file.value="";saved.replaceChildren();
    let choices=[];
    $("forkLifetime").textContent=hiveSettings.idle_minutes;
    automatic.checked=hiveSettings.until_return;
    automatic.onchange=()=>{count.disabled=automatic.checked;};
    let branches=[],stopping=false,busy=false;
    function mode(on){
        single.setAttribute("aria-pressed",String(!on));fork.setAttribute("aria-pressed",String(on));
        $("singlePanel").hidden=on;$("forkPanel").hidden=!on;
    }
    single.onclick=()=>mode(false);fork.onclick=()=>mode(true);mode(false);
    const study=$("forkStudy"),responses=$("forkResponses");
    for(const option of study.options)option.disabled=origin.exchange!==0&&["rebuild","learn","selector"].includes(option.value);
    responses.checked=false;
    study.value="text";
    function studyOptions(){
        const rebuilt=study.value==="rebuild",selector=study.value==="selector";
        if(!rebuilt)responses.checked=false;
        $("forkResponsesOption").hidden=!rebuilt;
        $("forkResponsesInfo").hidden=!responses.checked;
        $("forkEdits").hidden=responses.checked;
        $("forkText").hidden=selector||["control","layout","learn"].includes(study.value);
        $("forkSelector").hidden=!selector;
        $("forkControl").hidden=selector;
        $("forkLearning").hidden=study.value!=="learn";
        start.textContent=selector||responses.checked?"Run two branches":study.value==="control"?"Run one branch":study.value==="learn"?"Run learning experiment":"Run three branches";
        $("forkLayout").hidden=study.value!=="layout";
        $("forkSource").textContent=study.value==="rebuild"?
            "Rebuild from the same checkpoint with current prompts, tools and Notes, including the first decision.":
            "Start with the recorded input. Later rounds use current retrieval and tools.";
    }
    responses.onchange=study.onchange=studyOptions;
    studyOptions();
    function controls(on){
        busy=on;start.hidden=on;stop.hidden=!on;stop.disabled=false;
        $("compareProfile").disabled=single.disabled=study.disabled=responses.disabled=automatic.disabled=prompt.disabled=note.disabled=on;
        count.disabled=on||automatic.checked;
        file.disabled=saved.disabled=on;
        restore.disabled=on||!choices.length||branches.some(b=>b.cursor);
        save.hidden=on||!branches.some(b=>b.rows.length);
        more.hidden=on||!branches.some(b=>b.cursor);
    }
    prompt.value=note.value=status.textContent="";results.replaceChildren();results.classList.remove("paired");count.value=hiveSettings.sample_decisions;controls(false);
    function discard(){
        stopping=true;
        for(const b of branches)if(b.cursor){
            api("ticket-fork",{...origin,cursor:b.cursor,discard:true}).catch(()=>{});
            b.cursor=null;
        }
    }
    function paint(b){
        const label={ready:busy?"Ready":"Paused",returned:"Root returned",blocked:"Blocked"};
        const last=b.rows.at(-1),header=results.children[branches.indexOf(b)].firstElementChild;
        const published=branchFiles(b.rows);
        const unchanged=b.edit.prompt===""||b.edit.note==="";
        header.textContent=b.name+" · "+b.edit.target_profile+(last?.phase?" · "+(last.next_phase||last.phase):unchanged?" (no edit)":"")+" · "+(b.error?"Interrupted":label[last?.state]||"Waiting")+
            (last?" · "+plural(b.rows.length,"decision")+" · revision "+last.revision+
                (published||b.edit.selector_think==null?" · "+plural(published,"private download"):""):"");
    }
    async function run(fresh){
        if(busy||(!automatic.checked&&(!count.reportValidity()||!Number.isSafeInteger(count.valueAsNumber))))return;
        if(fresh){
            discard();
            const tests=study.value==="control"?[]:study.value==="layout"?
                [{name:"Task first",edit:{layout:"task_first"}},{name:"Native",edit:{layout:"native"}}]:
                [{name:"Prompt",edit:{prompt:prompt.value}},{name:"Note",edit:{note:note.value}}];
            const source=study.value==="rebuild"?{rebuild:true}:{};
            const paired=source.rebuild&&responses.checked,selector=study.value==="selector";
            results.classList.toggle("paired",selector||!!paired);
            branches=selector?[false,true].map(think=>({name:"PC selector thinking "+(think?"on":"off"),
                edit:{rebuild:true,selector_think:think},rows:[]})):
                paired?[{name:"Control",edit:{rebuild:true,note_responses:false},rows:[]},
                             {name:"Note responses",edit:{rebuild:true,note_responses:true},rows:[]}]:
                study.value==="learn"?[{name:"Private",edit:{rebuild:true,learn:true},rows:[]}]:
                [{name:"Control",edit:{}},...tests].map(b=>({...b,edit:{...source,...b.edit},rows:[]}));
            for(const b of branches)b.edit.target_profile=$("compareProfile").value;
            results.innerHTML=branches.map(()=>"<section><h2></h2></section>").join("");
            branches.forEach(paint);
        }
        controls(true);stopping=false;
        try{
            for(let i=0;(automatic.checked||i<count.valueAsNumber)&&!stopping;i++){
                for(const b of branches){
                    if(stopping||!current())return;
                    if(b.error||b.rows.length&&!b.cursor)continue;
                    const dest=results.children[branches.indexOf(b)];
                    status.textContent="Running "+b.name+" · Decision "+(b.rows.length+1);
                    const args=b.cursor?{cursor:b.cursor,target_profile:b.edit.target_profile}:b.edit;
                    b.cursor=null;
                    try{
                        const {cursor,...row}=await api("ticket-fork",{...origin,...args});
                        b.cursor=cursor;
                        if(!current()){discard();return;}
                        b.rows.push(row);
                        dest.insertAdjacentHTML("beforeend",forkTrace(row,results.classList.contains("paired"),
                            typeof b.edit.selector_think==="boolean"));
                        for(const file of row.files||[]){
                            const download=document.createElement("button");
                            download.textContent="Download · "+file.path+" · "+file.size+" bytes";
                            download.onclick=()=>{
                                const a=document.createElement("a");
                                const bytes=Uint8Array.from(atob(file.content),c=>c.charCodeAt(0));
                                a.href=URL.createObjectURL(new Blob([bytes],{type:"application/octet-stream"}));
                                a.download=file.path.split("/").pop();
                                a.click();
                                setTimeout(()=>URL.revokeObjectURL(a.href),hiveSettings.compare_release_ms);
                            };
                            dest.append(download);
                            dest.insertAdjacentHTML("beforeend",'<div>'+fileChecksum(file)+'</div>');
                        }
                    }catch(error){
                        if(!current())return;
                        b.error=error.message;
                        dest.insertAdjacentHTML("beforeend",'<p class="sampleError">'+esc(b.error)+'</p>');
                    }
                    paint(b);
                }
                if(!branches.some(b=>b.cursor))break;
            }
        }finally{
            if(current()){
                controls(false);
                branches.forEach(paint);
                status.textContent=branches.some(b=>b.cursor)?"Paused between decisions. Continue uses the original edits.":
                    "Branches stopped. A root reply does not verify the deliverables.";
            }
        }
    }
    file.onchange=async()=>{
        choices=[];saved.replaceChildren();restore.disabled=true;
        const source=file.files[0];
        if(!source)return;
        try{
            const trace=JSON.parse(await source.text());
            if(!current()||file.files[0]!==source)return;
            if(!["id","number","exchange"].every(k=>trace.origin[k]===origin[k]))throw Error("Select this checkpoint's trace.");
            choices=trace.branches.filter(({edit,rows})=>{
                const row=rows?.[0],receipt=row?.receipts?.[0],call=row?.calls?.[0];
                return edit?.rebuild&&edit.selector_think==null&&row?.selector_think==null&&
                    !edit.note_responses&&!edit.prompt&&!edit.note&&!edit.layout&&!edit.learn&&
                    rows?.length===1&&row?.state==="ready"&&row.rebuilt&&!row.note_responses_enabled&&
                    !row.text&&row.finish==="tool_calls"&&!row.phase&&!row.layout&&!row.diagnostic&&
                    row.calls?.length===1&&call?.type==="function"&&call.function?.name==="checklist"&&
                    row.receipts?.length===1&&receipt?.ok&&receipt.name==="checklist"&&receipt.arguments?.action==="open";
            });
            if(!choices.length)throw Error("No paused first native Checklist read in this trace.");
            for(const b of choices)saved.add(new Option(b.name+" · "+b.edit.target_profile));
            status.textContent="Select the matching model profile before restoring.";
        }catch(e){choices=[];status.textContent=e.message;}
        controls(busy);
    };
    restore.onclick=async()=>{
        const choice=choices[saved.selectedIndex],profile=$("compareProfile").value;
        if(!choice||busy||branches.some(b=>b.cursor))return;
        if(choice.edit.target_profile!==profile){status.textContent="Select the saved profile first.";return;}
        controls(true);status.textContent="Verifying saved Checklist read…";
        try{
            const edit={target_profile:profile,rebuild:true};
            if(choice.edit.note_responses===false||choice.rows[0].note_responses_enabled===false)edit.note_responses=false;
            const {cursor,...row}=await api("ticket-fork",{...origin,...edit,restore_open:choice.rows[0]});
            if(!current()){if(cursor)api("ticket-fork",{...origin,cursor,discard:true}).catch(()=>{});return;}
            const branch={name:"Restored "+choice.name,edit,rows:[row],cursor};
            branches=[branch];
            results.classList.remove("paired");
            results.innerHTML="<section><h2></h2>"+forkTrace(row)+"</section>";
            status.textContent="Checklist read verified. Continue to request the next decision.";
        }catch(e){status.textContent="Restore failed. "+e.message;}
        finally{if(current()){controls(false);branches.forEach(paint);}}
    };
    start.onclick=()=>run(true);more.onclick=()=>run(false);
    stop.onclick=()=>{stopping=true;stop.disabled=true;};
    save.onclick=()=>{
        const trace={origin,branches:branches.map(({name,edit,rows,error})=>({name,edit,rows,error}))};
        const a=document.createElement("a");
        a.href=URL.createObjectURL(new Blob([JSON.stringify(trace,null,2)],{type:"application/json"}));
        a.download=origin.id+"-round-"+origin.number+"-fork.json";a.click();
        setTimeout(()=>URL.revokeObjectURL(a.href),hiveSettings.compare_release_ms);
    };
    return discard;
}
