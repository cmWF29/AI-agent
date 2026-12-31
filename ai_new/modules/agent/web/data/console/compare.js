"use strict";

function promptFields(detail,body){
    const fields=[],o=detail.origins||{};
    const add=(title,original,address)=>fields.push({title,original,baseline:original,text:original,address});
    for(const [message,m] of body.messages.entries()){
        if(typeof m.content!=="string" || !["system","user"].includes(m.role))continue;
        if(m.role==="system"){
            const rows=systemSections(detail,m.content,message);
            if(rows.length)rows.forEach(({title,text})=>add(title,text,{message}));
            else add("System prompt",m.content,{message});
            continue;
        }
        const parts=message===(o.system_split?2:1)?o.parts:o.messages?.[message]?.parts;
        const titles={ticket_paths:ticketPathsTitle,checklist_notes:checklistNoteTitle};
        if(parts?.some(p=>titles[p.kind])&&detail.input?.messages?.[message]?.content===m.content){
            const chars=Array.from(m.content);
            if(parts.reduce((n,p)=>n+p.length,0)===chars.length){
                let start=0,end=0;
                for(const part of parts){
                    const title=titles[part.kind];
                    if(title&&part.length){
                        if(start<end)add("Task and receipts",chars.slice(start,end).join(""),{message});
                        start=end+part.length;
                        add(title,chars.slice(end,start).join(""),{message});
                    }
                    end+=part.length;
                }
                if(start<end)add("Task and receipts",chars.slice(start).join(""),{message});
                continue;
            }
        }
        add("Task and receipts",m.content,{message});
    }
    for(const {function:fn} of detail.input?.tools||body.tools||[]){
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
    for(const row of sample.calls){
        const op=row.function||row;
        html+=callPreview(op);
    }
    if(sample.text)html+=piece("Text","",sample.text);
    if(sample.usage)html+=piece("Token usage",sample.target_profile||"",sample.usage,"",false);
    if(sample.repairs?.length)html+=piece("Format repairs","",sample.repairs);
    return html;
}

function comparePrompts(id,detail,exchange,runFork=false){
    const dialog=$("compare"),picker=$("promptField"),edit=$("editedPrompt"),count=$("pairCount"),
        status=$("compareStatus"),results=$("compareResults"),run=$("samplePrompts"),stop=$("stopSamples");
    const number=detail.practice_id,body=json(detail.wire[exchange].request),fields=promptFields(detail,body);
    const saved=detail.messages?.at(-1);
    if(!fields.length)throw Error("No editable text was recorded for this round.");
    const baseline=$("originalPrompt"),session={};dialog.comparison=session;
    const target=$("compareProfile"),notice=$("profileNotice"),once=$("sampleOnce");
    const model=body.model||detail.wire[exchange].model;
    target.replaceChildren(new Option(model?"Recorded PC · "+model:"Recorded PC","pc"));
    for(const option of $("model").options){
        if(option.value&&option.value!=="pc")target.add(new Option(option.textContent,option.value));
    }
    const warning=()=>{
        notice.textContent=target.selectedOptions[0].textContent+" receives the messages, Memory, Skills, tool definitions and receipts. Provider charges may apply for each decision. Continuing a fork keeps its starting profile.";
    };
    target.onchange=warning;
    warning();
    const thinking=typeof body.think==="boolean"?(body.think?"on":"off"):body.think??"default";
    $("compareSource").textContent=(model||"Recorded PC")+" · "+wireChannel(body)+" · "+(body.options.num_ctx??"Default")+" context · Thinking "+thinking;
    $("recordedOutput").innerHTML=saved && detail.wire.length===1?
        fold("Recorded output",detail.operation||detail.status,sampleOutput({
            calls:saved.tool_calls||[],text:saved.content,finish:saved.finish,usage:detail.usage,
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
    const fork=checkpointFork(dialog,session,{id,number,exchange},runFork,requiresRebuild(detail,body));
    dialog.onclose=()=>{stopped=true;dialog.comparison=null;fork.discard();};
    stop.onclick=()=>{stopped=true;stop.disabled=true;status.textContent="Stopping after this sample…";};
    once.onclick=async()=>{
        stopped=false;busy(true);results.replaceChildren();
        status.textContent="Sampling A…";
        try{
            const sample=await api("ticket-compare",{id,number,exchange,target_profile:target.value,edits:promptEdits(fields,"baseline")});
            if(dialog.comparison!==session)return;
            status.textContent=sample.target_profile+" · "+sampleLabel(sample);
            results.innerHTML=sampleOutput(sample)+(sample.request?piece("Submitted request","",publicRequest(sample.request),"",false):"");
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
                        (sample.request?piece("Submitted request",sample.target_profile,publicRequest(sample.request),"",false):"");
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
    if(runFork)fork.start();
}

function publicRequest(request){
    if(!request)return request;
    const publicFields=({reasoning_content,reasoning_details,reasoning_blocks,...fields})=>{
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

function selectorTrace(row){
    const events=Array.isArray(row.recall_events)?row.recall_events:null;
    const details=row.request?[piece("Model input","",publicRequest(row.request),"forkInput",false)]:[];
    function selection(source,label,lookup){
        const trace=lookup?.rerank, batches=trace?.batches||[trace];
        if(trace?.backend==="vector"||trace?.backend==="reranker")
            details.push(fold(label+" ranking",trace.backend,rankEvidence(trace,lookup),"piece"));
        for(const [index,batch] of (trace?.backend==="reranker"||trace?.backend==="vector"?[]:batches).entries()){
            const stage=selectionStage(trace,batch,index);
            const name=label+(stage.label?" · "+stage.label:"");
            if(batch?.reason)details.push(piece(name+" · Reason","",selectionReason(batch),"bad",false));
            if(!batch?.request)continue;
            const status=batch.reused?"Reused":batch.state==="selected"?"":"No validated answer";
            details.push(piece(name+" selector input",status,publicRequest(batch.request),"selectorInput",false));
            if(!stage.preliminary)details.push(citedSources(batch,name+" · ",false));
            if(batch.state==="selected"&&typeof batch.response==="string")
                details.push(piece(name+" public answer",status,batch.response,"selectorAnswer",false));
        }
        const candidates=trace?.shortlisted??lookup?.shortlist?.length??
            trace?.document_count??lookup?.candidates?.filter(c=>Number.isInteger(c.position)).length;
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
            !lookup?"No selection record":lookup.state==="opened"?"Explicit open":lookup.state==="no_history"?"No history":trace?.state==="no_candidates"?"No candidates":
            trace?.reason==="disabled"||lookup.state==="disabled"?"Selection disabled":
            trace?.state==="unavailable"||lookup.state==="failed"?"Selection unavailable":"No selection";
        const activity=[];
        if(trace?.backend)activity.push(trace.backend==="vector"?"Full-query cosine similarity":
            trace.backend==="reranker"?"Dedicated reranker":trace.backend==="chat"?"Chat selector":trace.backend);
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
    const offered=row.tool_sources&&Object.keys(row.tool_sources), memory=row.memory_lookup?.shown??row.retained_memory?.shown;
    const references=Object.keys(row.tool_references||{});
    const notes=row.notes?.filter(n=>n.shown);
    const visible=[offered?plural(offered.length,"tool")+" offered":"Offers not recorded",
        references.length?plural(references.length,"reference"):"",
        notes?plural(notes.length,"Skill")+" shown":"", memory?"Memory shown "+memory.length:"",
        row.retained_memory?.source?"Retained from round "+row.retained_memory.source:""].filter(Boolean);
    const candidate=(lookup,n)=>selectedPosition(lookup,n)?" (candidate "+n+")":"";
    const menu=[offered?.join(", "),references.length?"References · "+references.join(", "):"",
        notes?.map(n=>"Skill "+n.index+
        (n.source==="opened"?" (opened)":candidate(row.note_lookup,n.candidate_number))+" · "+n.overview).join("\n"),
        memory?.map(m=>"Memory "+m.index+candidate(row.memory_lookup,m.position)+" · Round "+m.number).join("\n")].filter(Boolean).join("\n");
    return '<dl class="selectorTrace" aria-label="Local PC selection">'+selection("tools","Tools",row.tool_lookup)+
        selection("notes","Skills",row.note_lookup)+selection("memory","Memory",row.memory_lookup)+
        (row.knowledge_lookup?selection("knowledge","Knowledge",row.knowledge_lookup):"")+
        '</dl>'+fold("Visible input",visible.join(" · "),'<p class="decisionAction">Check receipts for execution.</p>'+
            '<div class="value">'+esc(menu)+'</div>'+selectorActions(row)+details.join(""));
}

function branchFiles(rows){
    return rows.reduce((total,row)=>total+(row.files?.length||0),0);
}
function forkTrace(row,selector=false){
    const names=row.calls.map(c=>(c.function||c).name).join(" → ");
    const status=[row.rebuilt?"Rebuilt input":"",row.layout==="unchanged"?"Original layout":row.layout,row.layout_reason,row.note_omitted?"Skill omitted":"",
        row.returned?"Child returned":"",row.delivered?"Private reply":"",
        row.diagnostic?"Diagnostic":"",row.repairs?.length?"Repaired":""].filter(Boolean);
    for(const r of row.receipts){
        if(r.continued_from)status.push("Continued "+r.continued_from);
        if(r.repeat_of)status.push("Same content as "+r.repeat_of);
        if(r.cursor)status.push("Next "+r.cursor.field+" "+r.cursor.value);
    }
    let html=selector?selectorTrace(row):piece("Model input","",publicRequest(row.request),"",false)+selectorActions(row,true);
    if(!selector){
        for(const [label,lookup] of [["Tools",row.tool_lookup],["Skills",row.note_lookup]]){
            if(lookup?.rerank?.backend==="vector")
                html+=fold(label+" ranking","Cosine",rankEvidence(lookup.rerank,lookup),"piece");
        }
        if(row.memory_lookup)html+=piece("Memory · before this decision",row.memory_lookup.state,row.memory_lookup,"",false);
    }
    if(selector){
        const decision=names||(row.operation==="text"?"Reply":row.operation);
        html+='<p class="decisionAction"><b>Decision</b> '+esc(decision||"No decision recorded")+
            ' · '+esc(row.receipts.length+(row.receipts.length===1?" receipt":" receipts"))+'</p>';
        for(const call of row.calls)html+=callPreview(call.function||call);
        if(row.diagnostic)html+='<p class="sampleError">'+esc(row.diagnostic)+'</p>';
    }else{
        if(row.notes?.length){
            const visibility=row.notes.every(n=>typeof n.shown==="boolean")?
                row.notes.filter(n=>n.shown).length+" of "+row.notes.length+" shown":"Visibility not recorded";
            html+=piece("Skill candidates",visibility,row.notes,"",false);
        }
        html+=sampleOutput(row);
    }
    for(const r of row.receipts){
        const title=[r.invocation,r.name,submittedCall(r)].filter(Boolean).join(" · ");
        html+=fold(title,r.outcome_unknown?"Unconfirmed":r.ok?"OK":"Error",
            piece("Arguments","",r.arguments)+piece("Receipt","",r.header+"\n"+r.text));
    }
    if(row.delivery){
        html+=piece("Private reply","Branch only",row.delivery.content)+
            '<div>'+evidenceSummary(row.delivery)+'</div>'+replyActions(row.delivery,"Includes activity before the checkpoint in this request.",true);
    }else if(row.output!=null)html+=piece("Root output","Private",row.output);
    if(selector){
        html+=fold("Decision details",row.finish||"",sampleOutput({...row,calls:[],diagnostic:null,text:""})+
            (row.text?piece("Original model output","",row.text):""));
    }
    return fold((row.phase?row.phase+" · ":"")+"Round "+row.number+" · "+(names||row.operation||row.finish),
        [row.path?"Todo "+row.path:"Root",...status].join(" · "),html,"",selector||row.state==="returned");
}

function checkpointFork(dialog,session,origin,runFork,rebuildOnly){
    const start=$("forkNew"),stop=$("forkStop"),more=$("forkMore"),save=$("forkExport"),
        count=$("forkCount"),prompt=$("forkPrompt"),note=$("forkNote"),status=$("forkStatus"),
        results=$("forkResults"),single=$("singleMode"),fork=$("forkMode");
    const current=()=>dialog.open&&dialog.comparison===session;
    const automatic=$("forkAuto"),study=$("forkStudy"),edits=$("forkEdits"),profile=$("compareProfile");
    const criterion=$("forkNoteCriterion"),criterionEdit=$("forkCriterionEdit");
    const collection=$("forkCriterionCollection");
    const hasCriterion=b=>b.edit.note_criterion||b.edit.tool_criterion;
    $("forkLifetime").textContent=hiveSettings.idle_minutes;
    automatic.checked=hiveSettings.until_return;
    automatic.onchange=()=>{count.disabled=automatic.checked;};
    let branches=[],stopping=false,busy=false;
    function mode(on){
        $("compareTitle").textContent=(on?"Fork checkpoint":"Compare prompts")+" · Round "+origin.number;
        single.setAttribute("aria-pressed",String(!on));fork.setAttribute("aria-pressed",String(on));
        $("singlePanel").hidden=on;$("forkPanel").hidden=!on;
    }
    single.hidden=rebuildOnly;
    single.onclick=()=>mode(false);fork.onclick=()=>mode(true);mode(runFork||rebuildOnly);
    for(const option of study.options)option.disabled=rebuildOnly?["control","layout"].includes(option.value):
        origin.exchange!==0&&["rebuild","learn","selector"].includes(option.value);
    study.value=rebuildOnly?"rebuild":"control";
    collection.value="notes";
    prompt.value=note.value=criterion.value=status.textContent="";
    function plan(){
        const target=profile.value==="pc"?{}:{target_profile:profile.value};
        const branch=(name,edit)=>({name,edit:{...target,...edit},rows:[]});
        switch(study.value){
            case "selector":return [false,true].map(think=>branch("PC chat selector thinking "+(think?"on":"off"),
                {rebuild:true,selector_think:think}));
            case "learn":return [branch("Private",{rebuild:true,learn:true})];
            case "layout":return [branch("Control",{}),branch("Task first",{layout:"task_first"}),branch("Native",{layout:"native"})];
        }
        const source=study.value==="rebuild"?{rebuild:true}:{};
        const rows=[branch("Control",source)];
        if(edits.open&&prompt.value.trim())rows.push(branch("Prompt",{...source,prompt:prompt.value}));
        if(edits.open&&note.value.trim())rows.push(branch("Reference",{...source,note:note.value}));
        if(edits.open&&source.rebuild&&hiveSettings.selector_backend==="chat"&&criterion.value.trim()){
            const tools=collection.value==="tools";
            rows.push(branch(tools?"Tool selection":"Skill selection",
                {...source,[tools?"tool_criterion":"note_criterion"]:criterion.value}));
        }
        return rows;
    }
    function updateCount(){
        start.textContent=study.value==="learn"?"Run learning experiment":
            ["Run one branch","Run two branches","Run three branches","Run four branches"][plan().length-1];
    }
    function studyOptions(){
        edits.open=false;
        const chat=hiveSettings.selector_backend==="chat";
        criterionEdit.hidden=study.value!=="rebuild"||!chat;
        $("forkVector").hidden=study.value!=="rebuild"||chat;
        $("forkText").hidden=!["control","rebuild"].includes(study.value);
        $("forkSelector").hidden=study.value!=="selector";
        $("forkLearning").hidden=study.value!=="learn";
        $("forkLayout").hidden=study.value!=="layout";
        $("forkSource").textContent=study.value==="rebuild"?
            "Rebuild from the same checkpoint with current prompts, tools and Skills, including the first decision.":
            "Start with the recorded input. Later rounds use current retrieval and tools.";
        updateCount();
    }
    edits.ontoggle=prompt.oninput=note.oninput=criterion.oninput=updateCount;
    study.onchange=studyOptions;
    studyOptions();
    function controls(on){
        busy=on;start.hidden=on;stop.hidden=!on;stop.disabled=false;
        profile.disabled=single.disabled=study.disabled=automatic.disabled=on;
        prompt.disabled=note.disabled=criterion.disabled=collection.disabled=on;
        count.disabled=on||automatic.checked;
        save.hidden=on||!branches.some(b=>b.rows.length);
        more.hidden=on||!branches.some(b=>b.cursor);
    }
    results.replaceChildren();results.classList.remove("paired");count.value=hiveSettings.sample_decisions;controls(false);
    function discard(){
        stopping=true;
        for(const b of branches){
            const cursor=b.cursor||b.cleanup;
            if(cursor)api("ticket-fork",{...origin,cursor,target_profile:b.edit.target_profile,discard:true}).catch(()=>{});
            b.cursor=b.cleanup=null;
        }
    }
    function paint(b){
        const label={ready:busy?"Ready":"Paused",returned:"Root returned",blocked:"Blocked"};
        const last=b.rows.at(-1),header=results.children[branches.indexOf(b)].firstElementChild;
        const published=branchFiles(b.rows);
        header.textContent=b.name+" · "+(last?.target_profile||b.edit.target_profile||"pc")+(last?.phase?" · "+(last.next_phase||last.phase):"")+" · "+(b.error?"Interrupted":label[last?.state]||"Waiting")+
            (last?" · "+plural(b.rows.length,"decision")+" · revision "+last.revision+
                (published||b.edit.selector_think==null?" · "+plural(published,"private download"):""):"");
    }
    async function run(fresh){
        if(busy||(!automatic.checked&&(!count.reportValidity()||!Number.isSafeInteger(count.valueAsNumber))))return;
        if(fresh){
            discard();
            branches=plan();
            const onlyCriterion=branches.some(hasCriterion)&&!branches.some(b=>b.edit.prompt||b.edit.note);
            results.classList.toggle("paired",study.value==="selector"||onlyCriterion);
            results.innerHTML=branches.map(()=>"<section><h2></h2></section>").join("");
            branches.forEach(paint);
        }else{
            for(const b of branches)if(b.cursor)b.error=null;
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
                    try{
                        const {cursor,...row}=await api("ticket-fork",{...origin,...args});
                        b.cursor=cursor;
                        if(!current()){discard();return;}
                        b.rows.push(row);
                        dest.insertAdjacentHTML("beforeend",forkTrace(row,branches.some(branch=>
                            typeof branch.edit.selector_think==="boolean"||hasCriterion(branch))));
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
                        if(b.cursor&&error.code==="invalid_fork"){
                            b.cleanup=b.cursor;
                            b.cursor=null;
                        }
                        dest.insertAdjacentHTML("beforeend",'<p class="sampleError">'+esc(b.error)+'</p>');
                    }
                    paint(b);
                }
                if(!branches.some(b=>b.cursor&&!b.error))break;
            }
        }finally{
            if(current()){
                controls(false);
                branches.forEach(paint);
                status.textContent=branches.some(b=>b.cursor&&b.error)?
                    "Continuation unconfirmed. Continue retries the same single-use cursor. A consumed or expired cursor cannot resume.":
                    branches.some(b=>b.cleanup)?"An interrupted branch cannot resume. Start a new run from the checkpoint or close to discard it.":
                    branches.some(b=>b.cursor)?"Paused between decisions. Continue uses the original edits.":
                    "Branches stopped. A root reply does not verify the deliverables.";
            }
        }
    }
    start.onclick=()=>run(true);more.onclick=()=>run(false);
    stop.onclick=()=>{stopping=true;stop.disabled=true;};
    save.onclick=()=>{
        const trace={origin,branches:branches.map(({name,edit,rows,error})=>({
            name,edit,error,rows:rows.map(row=>({...row,request:publicRequest(row.request)}))
        }))};
        const a=document.createElement("a");
        a.href=URL.createObjectURL(new Blob([JSON.stringify(trace,null,2)],{type:"application/json"}));
        a.download=origin.id+"-round-"+origin.number+"-fork.json";a.click();
        setTimeout(()=>URL.revokeObjectURL(a.href),hiveSettings.compare_release_ms);
    };
    return {discard,start:()=>run(true)};
}
