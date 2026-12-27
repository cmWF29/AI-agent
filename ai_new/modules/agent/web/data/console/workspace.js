"use strict";
const listViews=new Map();
let projects=[],pendingRoute=null,flashTimer,selectionVersion=0;
const currentProject=()=>projects.find(p=>p.id===project());
const owners=rows=>Object.fromEntries(rows.map(t=>[t.id,t.pm??null]));
const ticketStatus=phase;
const busyTicket=t=>["Starting","Interrupting…","Working","Pausing…","Queued"].includes(ticketStatus(t));
const plural=(n,noun)=>n+" "+noun+(n===1?"":"s");
const dateLabel=value=>{
    if(!value)return "—";
    const stamp=new Date(typeof value==="number"?value*1000:value);
    return Number.isNaN(stamp.valueOf())?String(value):stamp.toLocaleString("en",{month:"short",day:"numeric",year:"numeric",hour:"2-digit",minute:"2-digit"});
};
const statusTag=text=>'<span class="tag" data-phase="'+esc(text)+'">'+esc(text)+'</span>';
const action=(name,label,svg="",style="")=>'<button type="button" class="'+style+'" data-action="'+name+'">'+(svg?icon(svg):"")+esc(label)+'</button>';
const field=(name,label,value="",length=hiveSettings.title_chars,required=false)=>'<label class="field">'+esc(label)+'<input name="'+name+'" value="'+esc(value)+'" '+
    (name==="title"?"":'maxlength="'+length+'" ')+(required?'required':'')+'></label>';
const pairRow=(name,value)=>'<div class="fact"><dt>'+esc(name)+'</dt><dd>'+esc(value||"—")+'</dd></div>';
function flash(message){
    $("flash").textContent=message;$("flash").hidden=false;
    clearTimeout(flashTimer);flashTimer=setTimeout(()=>$("flash").hidden=true,hiveSettings.flash_ms);
}
function populateProjects(items,chosen){
    projects=items.sort((a,b)=>Number(!!a.archived)-Number(!!b.archived)||a.name.localeCompare(b.name));
    $("project").innerHTML=projects.map(p=>'<option value="'+esc(p.id)+'">'+esc(p.name+(p.archived?" · Archived":""))+'</option>').join("");
    if(projects.some(p=>p.id===chosen))$("project").value=chosen;
}
function routeHash(){
    const segment=state.page==="projects"?"projects":state.page==="project"?"project/"+encodeURIComponent(project()):
        state.id?encodeURIComponent(state.id)+(state.number?"/"+state.number:""):"new/"+encodeURIComponent(project());
    if(!state.id)return "#"+segment;
    const p=new URLSearchParams();
    if(state.view!=="chat")p.set("view",state.view);
    if(state.view==="activity"){
        if(state.activity!=="tree")p.set("mode",state.activity);
        if($("kind").value!=="all")p.set("kind",$("kind").value);
        if($("findRound").value)p.set("q",$("findRound").value);
    }
    if(state.view==="files"){
        const {pattern,offset,limit}=state.fileQuery;
        if(pattern)p.set("pattern",pattern);
        if(offset)p.set("offset",offset);
        if(limit!==hiveSettings.file_page_items)p.set("limit",limit);
    }
    if(state.preview){
        p.set("file",state.preview.path);
        if(state.preview.reply!=null)p.set("reply",state.preview.reply);
    }
    return "#"+segment+(p.size?"?"+p:"");
}
function routeURL(replaceEntry=false){
    // A local selection supersedes any in-flight history restoration, even at the same URL.
    pendingRoute=null;
    const next=routeHash();
    if(next===location.hash)return;
    const replace=replaceEntry||!location.hash||state.number&&history.state?.inspect;
    const position=history.state?.position??0;
    const data={inspect:!!state.number,parent:replace?history.state?.parent:location.hash,
        position:replace?position:position+1};
    history[replace?"replaceState":"pushState"](data,"",location.pathname+next);
}
function backToTicket(){
    if(history.state?.inspect&&history.state.parent)history.back();
    else{closeDetail();routeURL(true);}
}
function readRoute(){
    const [path,params]=location.hash.slice(1).split("?");
    const [section,n]=path.split("/").map(decodeURIComponent);
    return {section,n,p:new URLSearchParams(params)};
}
async function restoreTicket(route){
    if(route!==pendingRoute||!state.timeline)return;
    const {n,p}=route;
    const view=["activity","files"].includes(p.get("view"))?p.get("view"):"chat";
    if(state.number&&!n)closeDetail();
    if(view==="activity"){
        state.activity=["graph","time"].includes(p.get("mode"))?p.get("mode"):"tree";
        $("kind").value=Object.hasOwn(roundFilters,p.get("kind"))?p.get("kind"):"all";
        $("findRound").value=p.get("q")||"";
        state.pageStart=state.pageEnd=null;
    }
    if(view==="files"){
        const offset=Number(p.get("offset")),limit=Number(p.get("limit"));
        const query={pattern:p.get("pattern")||"",offset:Number.isSafeInteger(offset)&&offset>=0?offset:0,
            limit:Number.isSafeInteger(limit)&&limit>0?limit:hiveSettings.file_page_items};
        if(!state.files||JSON.stringify(query)!==JSON.stringify(state.fileQuery)){
            resetFileList(query);
            await loadFiles();
            if(route!==pendingRoute)return;
        }
    }
    if(state.view!==view)showView(view,undefined,route);
    else monitor(state.timeline);
    if(n)await inspect(Number(n),false,route);
    else if(p.get("file")){
        const path=p.get("file"),reply=p.get("reply");
        const row=reply===null?state.files?.items.find(item=>item.path===path):
            replyAttachments(state.timeline.messages.filter(m=>m.kind==="delivery")[Number(reply)]).find(f=>f.path===path);
        if(row)await previewFile(path,row.revision,reply,route);
        else banner("This file is no longer listed. Open Files to see current downloads.");
    }
}
async function locate(initialCatalog){
    const route=readRoute(),{section,n}=route;
    const page=section==="projects"||section==="project"?section:"";
    const id=page||section==="new"?"":section;
    let chosen=(section==="new"||section==="project")&&n||localStorage.getItem("hive.project");
    pendingRoute=route;
    state.version++;
    try{
        if(id&&id===state.id&&state.timeline)return await restoreTicket(route);
        if(id){
            const found=await api("ticket-get",{id}).catch(()=>null);
            if(route!==pendingRoute)return;
            if(found?.project)chosen=found.project;
        }
        if(projects.some(p=>p.id===chosen))$("project").value=chosen;
        if(!projects.length||page==="projects")return await showPage("projects",initialCatalog,route);
        if(page==="project"||(!id&&currentProject()?.archived))return await showPage("project",initialCatalog,route);
        await tickets();
        if(route!==pendingRoute)return;
        if(id&&!state.tickets.some(t=>t.id===id)){
            await showPage("project",undefined,route);
            if(route===pendingRoute)flash("This ticket is no longer available.");
        }else{
            await openTicket(id,route);
            if(id)await restoreTicket(route);
        }
    }finally{
        if(route===pendingRoute){
            pendingRoute=null;
            history.replaceState({position:0,...history.state,inspect:!!state.number},"",location.pathname+routeHash());
        }
    }
}
function updateShell(){
    const p=currentProject(),home=state.page==="projects",over=state.page==="project";
    $("collection").hidden=!state.page;
    $("scroll").hidden=$("bottom").hidden=!!state.page;
    $("up").hidden=home;
    $("up").setAttribute("aria-label",over?"Back to projects":"Back to project");
    $("crumb").hidden=home;
    $("crumb").textContent=over?"Projects":p?.name||"Projects";
    $("ticketNo").textContent=state.id?"#"+state.id.replace(/^T-/,""):"";
    $("ticketNo").hidden=!state.id;
    $("ticketNo").title="Copy ticket ID";
    $("ticketNo").setAttribute("aria-label","Copy ticket ID "+state.id);
    $("overview").disabled=!p;
    $("project").title=p?.name||"Select a project";
    $("projects").classList.toggle("on",home);
    $("overview").classList.toggle("on",over);
    $("new").disabled=!p||!!p.archived;
    $("new").title=p?.archived?"Archived projects are read-only":"Start a new ticket";
    if(state.page){
        $("title").textContent=home?"Projects":p?.name||"Project";
        document.title=$("title").textContent+" · Hive";
    }
}
async function showPage(page,initialCatalog,route){
    if(!route)pendingRoute=null;
    if(mobile.matches)sidebar(false);
    rememberDraft();
    $("message").value="";
    const version=++state.version;
    state.id="";state.page=page;state.project=project();
    resetMonitor();closeDetail();paint(null);
    $("collection").onscroll=null;
    $("collection").innerHTML='<div class="library">Loading…</div>';
    const [catalog,listed]=await Promise.all([initialCatalog||api("projects-list"),api("ticket-list")]);
    if(version!==state.version)return;
    const chosen=project();
    populateProjects(catalog.items,chosen);
    if(!projects.length||!projects.some(p=>p.id===chosen))state.page="projects";
    state.project=project();
    state.all=listed.items;
    state.tickets=listed.items.filter(t=>t.project===project()).sort((a,b)=>b.id.localeCompare(a.id));
    paintTickets();updateShell();
    if(!route)routeURL();
    const home=state.page==="projects",p=currentProject();
    const rows=home?projects:state.tickets;
    const total=home?listed.items.length:rows.filter(t=>ticketStatus(t)!=="Closed").length;
    $("collection").innerHTML='<section class="library"><div class="libtop"><div><h2>'+esc(home?"Your projects":p.name)+'</h2><p>'+
        esc(home?plural(projects.length,"project")+" · "+plural(total,"ticket"):(p.archived?"Archived":total+" open")+" · "+rows.length+" total")+'</p></div><div class="actions">'+
        (home?action("create","New project","plus","primary"):action("settings","Settings","settings","quiet")+(p.archived?"":action("new","New ticket","new","primary")))+'</div></div>'+
        (home?"":'<div class="root">'+icon("folder")+'<span>'+esc(p.root||"Default Hive workspace")+'</span></div>')+
        '<div class="filters"><label class="lookup">'+icon("search")+'<input type="search" id="lookup" aria-label="Filter list" placeholder="'+
        (home?"Search projects or paths":"Search tickets in this project")+'"></label><select id="scopeFilter" aria-label="Filter status">'+
        (home?["All projects","Active","Archived"]:["All activity","Working","Ready","Needs attention","Open","Paused","Queued","Starting","Interrupting…","Pausing…","Closed"]).map(x=>'<option>'+x+'</option>').join("")+'</select>'+
        '</div>'+
        '<div id="results"></div>'+(home?'<details id="storage"><summary>Model activity &amp; history</summary><div id="counts"></div></details>':'')+'</section>';
    if(home){
        $("storage").onclick=e=>e.stopPropagation();
        $("storage").ontoggle=handle(loadHistory);
    }
    async function loadHistory(){
        const element=$("counts");
        if(!element||!$("storage").open)return;
        element.textContent="Checking ownership…";
        const {counts,review}=await api("ticket-storage");
        const labels={inference:"Live model calls",embeddings:"Live embeddings",unbound_calls:"Calls without a ticket owner",queued_runs:"Queued sessions",
            active_sessions:"Active ticket sessions",tickets:"Tickets",sessions:"Ticket sessions",unfinished_requests:"Saved in-flight requests",
            detached_sessions:"Detached ticket sessions",memory_indexes:"Ticket Memory indexes",memory_passages:"Indexed passages",
            orphan_memory:"Unowned Memory indexes",unreadable_indexes:"Unreadable indexes",orphan_journals:"Unowned journals",
            summaries:"Summary caches",orphan_summaries:"Unowned summary caches",
            orphan_archives:"Unowned archive directories",orphan_wire:"Unowned raw exchanges",detached_archives:"Unowned session archives",unbound:"Unbound unnamed sessions",record_notes:"Ownership notes"};
        element.innerHTML='<dl>'+Object.entries(labels).map(([key,title])=>pairRow(title,String(counts[key]))).join("")+
            '</dl><p>Snapshot of this server. Saved requests can be paused. Shared tools and checklists are separate. Reopen to refresh.</p>';
        if(!review)return;
        const button=document.createElement("button");
        button.className="danger";
        button.textContent="Review history cleanup";
        button.onclick=handle(()=>{
            const affected={unbound:"Unbound unnamed sessions",detached_sessions:"Detached sessions",orphan_wire:"Unowned raw exchange directories",
                detached_archives:"Unowned session archives",orphan_summaries:"Unowned summary caches"};
            const rows=Object.entries(affected).filter(([key])=>counts[key]).map(([key,title])=>pairRow(title,String(counts[key]))).join("");
            editForm("Permanently remove unowned history?",form('<dl>'+rows+'</dl><p>Removes only this reviewed batch on this server, including private history of detached sessions. Current tickets, project files and referenced archives stay intact. This cannot be undone.</p>',"Delete permanently","cancel","Cancel",true),async()=>{
                await api("ticket-history-cleanup",{review});
                $("editor").close();
                await loadHistory();
            });
        });
        element.append(button);
    }
    $("collection").scrollTop=0;
    const viewKey=home?"projects":"project/"+project();
    const saved=listViews.get(viewKey)||{};
    $("lookup").value=saved.query||"";
    $("scopeFilter").selectedIndex=saved.index||0;
    const remember=()=>listViews.set(viewKey,{query:$("lookup").value,index:$("scopeFilter").selectedIndex,scroll:$("collection").scrollTop});
    $("lookup").oninput=$("scopeFilter").onchange=()=>{remember();showRows();};
    showRows();
    if(version!==state.version)return;
    $("collection").scrollTop=saved.scroll||0;
    $("collection").onscroll=()=>{if($("lookup"))remember();};
}
function showRows(){
    const home=state.page==="projects",key=$("lookup").value.trim().toLowerCase(),filter=$("scopeFilter");
    const data=home?projects:state.tickets;
    const status=item=>home?(item.archived?"Archived":"Active"):ticketStatus(item);
    const visible=data.filter(item=>(!filter.selectedIndex||filter.value===status(item))&&(!key||matchingField(item,key)));
    const rows=visible.map((item,index)=>{
        const tag=status(item);
        const group=home?state.all.filter(t=>t.project===item.id):[];
        const active=group.filter(busyTicket).length;
        const meta=home?plural(group.length,"ticket")+(active?" · "+active+" running":""):item.id+(item.rounds?" · "+plural(item.rounds,"round"):"");
        return '<div class="entry"><button data-open="'+esc(item.id)+'" title="'+esc(home?item.name:item.title)+'">'+icon(home?"folder":"file")+'<span><b>'+ticketLabel(item,key,visible,index)+'</b><small>'+esc(meta)+'</small></span>'+(home?"":'<small class="when">'+esc(dateLabel(item.updated||item.created))+'</small>')+statusTag(tag)+'</button>'+
            '<button class="dots" aria-label="'+(home?"Project settings ":"Ticket details ")+esc(item.id)+'" data-settings="'+esc(item.id)+'">'+icon("more")+'</button></div>';
    });
    const filtered=data.length;
    const content=rows.join("")||'<div class="blank">'+icon(home?"folder":"file")+'<h3>'+(filtered?"No matches":home?"Create your first project":"No tickets yet")+'</h3><p>'+
        (filtered?"Try a different search or filter.":home?"Give your work a name and choose where Hive can work.":"Start a ticket to see its conversation and rounds here.")+'</p></div>';
    if($("results").innerHTML!==content)$("results").innerHTML=content;
}
async function refreshList(){
    const version=state.version;
    if(!$("results")||!state.page)return;
    const r=await api("ticket-list");
    if(version!==state.version||!state.page||!$("results"))return;
    state.all=r.items;
    state.tickets=r.items.filter(t=>t.project===project()).sort((a,b)=>b.id.localeCompare(a.id));
    const over=state.page==="project";
    const p=currentProject();
    const total=state.tickets.filter(t=>ticketStatus(t)!=="Closed").length;
    const description=document.querySelector(".libtop p");
    if(description)description.textContent=over?(p.archived?"Archived":total+" open")+" · "+state.tickets.length+" total":plural(projects.length,"project")+" · "+plural(state.all.length,"ticket");
    paintTickets();
    showRows();
}
function editor(title,body){
    $("editorTitle").textContent=title;
    $("panel").innerHTML=body;
    $("editorError").hidden=true;
    if(!$("editor").open)$("editor").showModal();
    $("editor").scrollTop=0;
}
function form(content,submit,back="cancel",label="Cancel",danger=false){
    return '<form id="change">'+content+'<footer>'+action(back,label)+'<button class="'+(danger?"danger":"primary")+'" type="submit">'+esc(submit)+'</button></footer></form>';
}
function editForm(title,html,fn){
    editor(title,html);
    const confirm=$("change").elements.namedItem("confirm");
    const submit=$("change").querySelector('[type="submit"]');
    if(confirm){
        confirm.oninput=()=>submit.disabled=confirm.value!==selectedProject.id;
        confirm.oninput();
    }
    $("change").onsubmit=async e=>{
        e.preventDefault();
        const f=e.target,button=f.querySelector('[type="submit"]');
        if(button.disabled)return;
        const values=Object.fromEntries(new FormData(f));
        button.disabled=true;
        $("editorError").hidden=true;
        try{
            if(values.title&&Array.from(values.title.trim()).length>hiveSettings.title_chars)
                throw Error("The title can contain up to "+hiveSettings.title_chars+" characters.");
            await fn(values);
        }catch(err){panelError(err);}finally{button.disabled=false;}
    };
}
function panelError(err){
    if(!$("editor").open)return banner(err.message);
    $("editorError").textContent=err.message;
    $("editorError").hidden=false;
    $("editorError").scrollIntoView({block:"nearest"});
}
const limitLabels={rounds:"Model rounds",tools:"Tool operations",tokens:"Input + output tokens",seconds:"Active seconds",cny:"Estimated DeepSeek cost (CNY)"};
let toolAccessModes=[];
function accessMode(value){
    return toolAccessModes.find(mode=>(mode.value??"")===(value??""));
}
function accessLabel(value){
    return accessMode(value)?.label||value||"Unavailable";
}
function renderAccess(select,value){
    select.replaceChildren(...toolAccessModes.map(mode=>new Option(mode.label,mode.value??"")));
    if(!accessMode(value))select.add(new Option(accessLabel(value),value??""));
    select.value=value??"";
}
async function ticketOptions(){
    const key=project(),old=draftOptions.get(key)||{};
    const body='<p>Describe what you need in the message box. These settings are optional.</p>'+
        field("title","Title",old.title||"")+
        '<details'+(old.limits?' open':'')+'><summary>Resource limits</summary><p>Blank means unlimited. Hive pauses between operations. A request can exceed a limit. Tokens and estimated cost cover main model requests only, excluding recall and external tools. Resume after a limit grants the same allowance again.</p>'+
        Object.entries(limitLabels).map(([k,label])=>'<label class="field">'+label+'<input type="number" min="0" step="'+(["seconds","cny"].includes(k)?"any":"1")+'" name="'+k+'" value="'+esc(old.limits?.[k]??"")+'" placeholder="Unlimited"></label>').join("")+'</details>'+
        '<details id="advancedTicket"'+(old.task||old.tool_access||old.before_done?.length||old.note_responses!==undefined?' open':'')+'><summary>Advanced execution settings</summary>'+
        '<label class="field">Separate task<textarea name="task" rows="'+hiveSettings.note_rows+'">'+esc(old.task)+'</textarea></label>'+
        '<label><input type="checkbox" name="note_responses" id="noteResponses">Require a response to each visible Note</label>'+
        '<p>Hive checks each response locally. The model can decline or remain undecided. Running a Checklist stays optional.</p>'+
        '<label class="field">Tool catalog<select name="tool_access"></select></label>'+
        '<p>Todo controls remain available. This filter provides no filesystem isolation.</p>'+
        '<label class="field">Required before completion<textarea name="before_done" rows="'+hiveSettings.note_rows+'" placeholder="Operation names, one per line">'+esc(old.before_done?.join("\n"))+'</textarea></label>'+
        '<p>The final reply waits for evidence of each selected operation. These checks cover execution only.</p>'+
        '<label class="field">Add operation<select id="requiredTool"><option value="">Loading suggestions…</option></select></label>'+
        '</details><button type="button" id="resetOptions">Clear options</button>';
    editForm("New ticket options",form(body,"Apply options"),async values=>{
        const required=[...new Set(values.before_done.split(/[,\n]/).map(v=>v.trim()).filter(Boolean))];
        const caps=Object.fromEntries(Object.keys(limitLabels).filter(k=>values[k]).map(k=>[k,Number(values[k])]));
        if(Object.values(caps).some(v=>!Number.isFinite(v)||v<=0))throw Error("Use positive limits or leave blank.");
        const note=!!values.note_responses;
        const options={limits:Object.keys(caps).length?caps:undefined,title:values.title.trim()||undefined,task:values.task.trim()?values.task:undefined,
            tool_access:values.tool_access||undefined,before_done:required.length?required:undefined,
            note_responses:note===hiveSettings.note_responses?undefined:note};
        if(hasTicketOptions(options))draftOptions.set(key,options);
        else draftOptions.delete(key);
        $("editor").close();
        composer();
        rememberDraft();
    });
    const fields=$("change").elements,select=$("requiredTool");
    const access=fields.namedItem("tool_access"),required=fields.namedItem("before_done");
    renderAccess(access,old.tool_access);
    $("noteResponses").checked=old.note_responses??hiveSettings.note_responses;
    $("resetOptions").onclick=()=>{
        for(const k of Object.keys(limitLabels))fields.namedItem(k).value="";
        fields.namedItem("title").value=fields.namedItem("task").value=required.value=access.value="";
        $("noteResponses").checked=hiveSettings.note_responses;
        access.onchange?.();
    };
    select.onchange=()=>{
        if(!select.value)return;
        required.value=[...new Set([...required.value.split(/[,\n]/).map(v=>v.trim()).filter(Boolean),select.value])].join("\n");
        select.value="";
    };
    try{
        const {requirements,access_modes}=await api("library-control",{section:"tools",project:key});
        if(project()!==key||!select.isConnected)return;
        toolAccessModes=access_modes;
        renderAccess(access,access.value);
        access.onchange=()=>{
            const names=requirements?.[accessMode(access.value)?.catalog];
            select.disabled=!Array.isArray(names);
            select.replaceChildren(new Option(select.disabled?"Unavailable · enter names above":"Choose an operation…",""),
                ...(select.disabled?[]:names.map(name=>new Option(name,name))));
        };
        access.onchange();
    }catch{
        select.replaceChildren(new Option("Unavailable · enter names above",""));
        select.disabled=true;
    }
}
function deleteText(id,count,whole){
    const list=plural(count,"ticket");
    return (whole?"Permanently remove project "+id+" and "+list:"Permanently remove "+list+" from "+id)+
        ".\n\nRemoved\nConversations, rounds, ticket memory, notes and Hive-managed ticket files."+
        (whole?" Project records, project commands, knowledge, logs and managed artifacts are also removed.":"")+
        "\n\nKept\n"+(whole?"":"The project and other tickets. ")+"Workspace files, including program outputs, shared tools and checklists.\n\nPause running tickets first. This cannot be undone.";
}
async function goProject(id){
    $("project").value=id;localStorage.setItem("hive.project",id);
    $("filter").value="";
    await showPage("project");
}
async function catalogue(id){
    const r=await api("projects-list");
    populateProjects(r.items,id);
}
async function afterProject(id,msg){
    $("editor").close();
    await catalogue(id);
    if(id)await goProject(id);else await showPage("projects");
    flash(msg);
}
let selectedProject,selectedTicket;
function blockBusy(rows){
    const active=rows.filter(busyTicket);
    if(!active.length)return;
    const change=$("change"),button=change.querySelector('[type="submit"]');
    const input=change.elements.namedItem("confirm");
    if(input)input.disabled=true;
    button.disabled=true;
    button.insertAdjacentHTML("beforebegin",'<small class="busy">Pause first · '+active.map(t=>esc(t.id)).join(", ")+'</small>');
}
function projectEditor(p){
    selectionVersion++;
    selectedProject=p;
    const rows=state.all.filter(t=>t.project===p.id);
    const open=rows.filter(t=>ticketStatus(t)!=="Closed");
    editor("Project settings",'<dl>'+pairRow("Name",p.name)+pairRow("Project ID",p.id)+pairRow("Created",dateLabel(p.created))+pairRow("Workspace",p.root||"Default Hive workspace")+pairRow("Tickets",rows.length+" total · "+open.length+" not closed")+'</dl>'+
        (p.archived?'<p>Archived projects are read-only.</p>':
        '<div class="actions">'+action("rename","Rename","new","quiet")+action("folder","Change workspace","folder","quiet")+'</div>')+
        '<section><p>Archiving keeps files and tickets. Restore to use this project again.</p>'+action("archive",p.archived?"Restore project":"Archive project","folder","quiet")+'</section>'+
        '<section class="risk">'+
        '<h3>Delete project</h3><p>Removes the project and its '+plural(rows.length,"ticket")+'. Workspace files stay on disk.</p>'+action("removeProject","Review deletion","","destructive")+'</section>');
}
function projectAction(key){
    const p=selectedProject;
    if(key==="settings")return projectEditor(currentProject());
    if(key==="projectBack")return projectEditor(p);
    if(key==="create")return editForm("New project",form(field("name","Project name","",hiveSettings.project_name_chars,true)+
        '<p>Hive assigns a permanent ID. Non-ASCII names use an automatic ID. You can change the display name later.</p>'+field("root","Workspace path (optional)","",hiveSettings.workspace_chars)+
        '<p>Use an absolute folder path or leave blank for the default Hive workspace.</p>',"Create project"),async v=>{
        if(!v.name.trim())throw Error("Enter a project name.");
        const r=await api("projects-create",{name:v.name.trim(),root:v.root.trim()});
        if(!r.id)throw Error("Creation was not confirmed. Refresh the project list.");
        await afterProject(r.id,"Project created");
    });
    const back=["projectBack","Back to settings"];
    if(key==="archive")return editForm(p.archived?"Restore project?":"Archive project?",form("<p>"+esc(p.name)+" · Tickets and files stay in place. Paused tickets stay paused.</p>",p.archived?"Restore":"Archive",...back),async()=>{
        await api("projects-archive",{id:p.id,archived:!p.archived});
        await afterProject(p.id,p.archived?"Project restored":"Project archived");
    });
    if(key==="rename")return editForm("Rename project",form(field("name","Display name",p.name,hiveSettings.project_name_chars,true)+
        '<p>The project ID, ticket links and files stay in place.</p>',"Save name",...back),async v=>{
        if(!v.name.trim())throw Error("Enter a name.");
        await api("projects-rename",{id:p.id,name:v.name.trim()});
        await afterProject(p.id,"Project renamed");
    });
    if(key==="folder")return editForm("Change workspace",form(field("root","Absolute workspace path",p.root,hiveSettings.workspace_chars)+
        '<p>Future workspace access uses this folder. Existing files are not copied or moved. Leave blank to return to the default folder. Pause running tickets before switching.</p>',"Save workspace",...back),async v=>{
        await api("projects-set-root",{id:p.id,root:v.root.trim()});
        await afterProject(p.id,"Workspace updated");
    });
    if(key==="removeProject"){
        const rows=state.all.filter(t=>t.project===p.id);
        editForm("Delete project?",form('<p>'+esc(deleteText(p.id,rows.length,true))+'</p>'+
            '<dl>'+pairRow("Workspace kept",p.root||"Default Hive workspace")+'</dl>'+
            (rows.length?fold("Affected tickets",String(rows.length),rows.map(t=>'<p>'+esc(t.id+" · "+t.title)+'</p>').join("")):"")+
            field("confirm","Type "+p.id+" to confirm","",hiveSettings.confirmation_chars,true),"Delete permanently",...back,true),async v=>{
                if(v.confirm!==p.id)throw Error("The project ID does not match.");
                const result=await api("projects-delete",{id:p.id,purge:true,confirm:v.confirm,owners:owners(rows)});
                if(!result.deleted)throw Error("Deletion was not confirmed. Refresh the list.");
                for(const t of rows)drafts.delete(t.id);
                drafts.delete("new/"+p.id);
                draftOptions.delete(p.id);persistDrafts();
                await afterProject("","Project deleted");
            });
        blockBusy(rows);
    }
}
async function ticketEditor(id){
    const key=++selectionVersion;
    editor("Ticket details",'<p class="reading" role="status">Loading ticket details…</p>');
    let detail;
    try{detail=await api("ticket-get",{id});}
    catch(error){if(key===selectionVersion)$("editor").close();throw error;}
    if(key!==selectionVersion||!$("editor").open)return;
    const t={...state.tickets.find(row=>row.id===id),...detail};
    if(t.project!==project()){$("editor").close();return;}
    const tr=state.id===id?state.timeline:null;
    if(tr){t.phase=tr.state;t.pausing=tr.pausing;t.frozen=tr.status==="frozen";}
    selectedTicket=t;
    const editable=t.status!=="closed"&&!currentProject()?.archived;
    const pausedNow=!!detail.frozen&&(tr?tr.status==="frozen":t.status!=="closed");
    const facts='<dl>'+pairRow("Ticket ID",id)+pairRow("Project",currentProject()?.name)+pairRow("Status",tr?phase(tr):ticketStatus(t))+
        pairRow("Tool catalog",accessLabel(detail.options?.tool_access))+
        pairRow("Required operations",detail.options?.before_done?.join(", ")||"None")+
        pairRow("Note responses",detail.options?.note_responses?"Required for visible Notes":"Optional Notes")+
        (tr?.limits?pairRow("Resource use",resourceSummary(tr)):"")+(pausedNow?pairRow("Paused",dateLabel(detail.frozen.at))+pairRow("Pause reason",pauseReason(detail.frozen.reason)||"Manual pause"):"")+
        pairRow("Created",dateLabel(t.created))+(tr?pairRow("Model",tr.model)+pairRow("Activity",tr.turns.length+" rounds · "+tr.turns.reduce((s,r)=>s+(operationsOf(r).length||0),0)+" calls"):"")+'</dl>';
    const goal=fold(tr?"Original request":"Original goal","",'<div class="prose">'+esc(tr?.input||t.goal||t.title)+'</div>',"goal",true);
    const body=facts+goal+field("title","Title",t.title,hiveSettings.title_chars,true)+
        '<label class="field">Workspace note<textarea name="note" rows="'+hiveSettings.note_rows+'" maxlength="'+hiveSettings.note_chars+'" placeholder="Add context for your own reference">'+esc(t.workspace_note)+'</textarea></label>'+
        '<p>These edits organize your workspace. To change the task, send a follow-up in the conversation. The original request stays intact.</p>';
    const remove=currentProject()?.archived?"":'<section class="risk">'+action("removeTicket","Delete ticket…","","destructive")+'</section>';
    const schedule=t.status==="closed"?"":action("schedule","Schedule follow-up","clock","quiet");
    if(!editable)return editor("Ticket details",facts+goal+(t.verdict?'<dl>'+pairRow("Verdict",t.verdict)+pairRow("Summary",t.summary)+'</dl>':"")+'<p>'+esc(t.workspace_note)+'</p><p>Read only</p>'+schedule+remove);
    const canClose=["Ready","Paused"].includes(tr?phase(tr):ticketStatus(t));
    const activeWork=tr&&["running","open"].includes(tr.status)&&!currentProject()?.archived;
    const pause=activeWork?action("pauseTicket","Pause ticket","","quiet"):"";
    const close=canClose?action("finishTicket","Close ticket…","","quiet"):"";
    const controls='<div class="actions">'+schedule+pause+close+'</div>';
    const closeHint=canClose?"":'<p>Pause active work before closing a ticket.</p>';
    editForm("Ticket details",form(body,"Save changes")+controls+closeHint+remove,async v=>{
        await api("ticket-edit",{id,project:t.project,owner:t.pm,version:t.edit_version||0,title:v.title,note:v.note});
        $("editor").close();
        if(state.page)await showPage(state.page);else{await tickets();await refresh();}
        flash("Changes saved");
    });
}
function bulkAction(close){
    const ids=checked(),pid=project(),verb=close?"Close":"Pause";
    $("manager").close();
    const detail=close?'Closing is permanent. These tickets cannot resume or receive messages. Scheduled follow-ups stop.':'You can resume each paused ticket separately.';
    const fields=close?'<label class="field">Verdict<select name="verdict" required><option value="">Choose a verdict</option><option value="accepted">Accepted</option><option value="rejected">Rejected</option></select></label>'+field("summary","Closing summary","",hiveSettings.summary_chars,true):field("reason","Pause reason (optional)","");
    editForm(verb+" selected tickets",form("<p>"+detail+"</p><p>"+esc(ids.join(", "))+"</p>"+fields,verb+" selected"),async values=>{
        const failed=[];
        for(const id of ids){
            try{await api(close?"ticket-close":"ticket-freeze",{id,...values});}
            catch(error){failed.push(id+" · "+error.message);}
        }
        $("editor").close();
        if(pid===project()){await tickets();if(state.page)await showPage(state.page);else if(state.id)await refresh();}
        if(failed.length)editor("Some tickets did not change","<p>"+failed.map(esc).join("<br>")+"</p>");
        else flash((close?"Closed ":"Paused ")+plural(ids.length,"ticket"));
    });
}
function finishTicket(){
    const t=selectedTicket;
    editForm("Close ticket?",form('<p>'+esc(t.id)+' · '+esc(t.title)+'</p><p>Closing ends this ticket permanently. Its history and files remain available. Scheduled follow-ups stop. You cannot resume it or send more messages.</p><label class="field">Verdict<select name="verdict" required><option value="">Choose a verdict</option><option value="accepted">Accepted</option><option value="rejected">Rejected</option></select></label>'+field("summary","Closing summary","",hiveSettings.summary_chars,true),"Close ticket","ticketBack","Back to details"),async v=>{
        await api("ticket-close",{id:t.id,...v});
        $("editor").close();
        if(state.page)await showPage(state.page);else{await tickets();await refresh();}
        flash("Ticket closed");
    });
}
function reviewTicket(){
    const t=selectedTicket;
    editForm("Delete ticket?",form('<dl>'+pairRow("Ticket",t.id)+pairRow("Title",t.title)+'</dl><p>'+esc(deleteText(t.project,1,false))+'</p>',
        "Delete permanently","ticketBack","Back to details",true),async()=>{
        const r=await api("ticket-delete",{project:t.project,ids:[t.id],permanent:true,owners:owners([t])});
        if(r.deleted?.[0]!==t.id)throw Error("Deletion was not confirmed. Refresh the list.");
        $("editor").close();
        await goProject(t.project);drafts.delete(t.id);
        flash("Ticket deleted");
    });
    blockBusy([t]);
}
function setupWorkspace(){
    $("openSchedule").onclick=()=>followUp.open(state.id);
    $("projects").onclick=handle(()=>showPage("projects"));
    $("overview").onclick=handle(()=>showPage("project"));
    setupMonitor();
    setupFileList();
    $("info").onclick=handle(()=>ticketEditor(state.id));
    $("ticketNo").onclick=handle(async()=>{
        try{
            await navigator.clipboard.writeText(state.id);
            flash("Ticket ID copied");
        }catch{
            window.getSelection().selectAllChildren($("ticketNo"));
            flash("Clipboard access unavailable. Copy the selected number.");
        }
    });
    $("crumb").onclick=$("up").onclick=handle(()=>{
        const dest=state.page==="project"?"projects":"project";
        const target=dest==="projects"?"#projects":"#project/"+encodeURIComponent(project());
        if(history.state?.parent===target)history.back();else return showPage(dest);
    });
    $("collection").onclick=handle(async e=>{
        const button=e.target.closest("button");
        if(!button)return;
        const {action,open,settings}=button.dataset;
        if(action==="new")return openTicket();
        if(action)return projectAction(action);
        if(settings)return state.page==="projects"?projectEditor(projects.find(p=>p.id===settings)):ticketEditor(settings);
        if(open)return state.page==="projects"?goProject(open):openTicket(open);
    });
    $("panel").onclick=async e=>{
        const button=e.target.closest("[data-action]");
        if(!button)return;
        const key=button.dataset.action;
        button.disabled=true;
        try{
            if(key==="cancel")$("editor").close();
            else if(key==="schedule")followUp.open(selectedTicket.id);
            else if(key==="pauseTicket"&&selectedTicket.id===state.id&&state.timeline&&["running","open"].includes(state.timeline.status)&&!currentProject()?.archived){
                $("editor").close();
                $("pause").click();
            }
            else if(key==="finishTicket")finishTicket();
            else if(key==="removeTicket")reviewTicket();
            else if(key==="ticketBack")await ticketEditor(selectedTicket.id);
            else await projectAction(key);
        }catch(error){panelError(error);}finally{button.disabled=false;}
    };
    setInterval(()=>{
        if(!state.initialized||document.hidden||sending)return;
        if($("scheduler").open)return followUp.progress();
        if(document.querySelector("dialog[open]"))return;
        refreshModels().catch(e=>banner("Could not refresh models. "+e.message));
        followUp.refresh();
        if(state.page&&!refreshing){
            refreshing=true;
            refreshList().catch(e=>banner(e.message)).finally(()=>refreshing=false);
        }
    },hiveSettings.model_refresh_ms);
    window.onpopstate=handle(async()=>{
        const catalog=$("catalog");
        if(catalog?.open&&!catalog.allowHistory())return;
        state.preview=null;
        for(const dialog of document.querySelectorAll("dialog[open]"))dialog.close();
        await locate();
    });
}
function roundIssue(t){
    return t.failures?.length||["failed","rejected"].includes(t.status);
}
function runningTool(tr){
    const frame=tr?.stack?.at(-1);
    if(frame?.state!=="waiting_tool"||phase(tr)!=="Working")return "";
    const event=frame.events?.findLast(e=>e.invocation===frame.waiting&&e.target==="waiting_tool");
    return event?.operation||"tool";
}
function paintMeter(tr){
    const turns=tr?.turns||[],tail=turns.at(-1);
    $("meter").hidden=!tail||!["Working","Starting","Queued","Needs attention"].includes(phase(tr));
    if(!tail)return;
    const failed=turns.filter(roundIssue);
    const labels={waiting_model:"Waiting for model",waiting_tool:"Running tool",preparing:"Preparing input",slots:"Processing tools",
        children:"Working on subtasks",waiting_child:"Waiting for a subtask",returning:"Returning output",blocked:"Blocked"};
    const running=runningTool(tr);
    const label=running?"Running "+running:phase(tr)==="Working"?(tail.status==="doing"?"Waiting for model":labels[tr.stack.at(-1)?.state]||"Working"):phase(tr);
    $("lastRound").textContent="Round "+tail.number+" · "+label;
    const tool=turns.findLast(t=>operationsOf(t).length);
    $("lastRound").title="Inspect the latest round";
    $("allRounds").innerHTML=icon("list")+esc(tool?operationsOf(tool).at(-1)+" · #"+tool.number:"Activity");
    $("allRounds").title=tool?"Last recorded tool. Open activity.":"Open activity";
    $("roundIssues").textContent=failed.length+" with errors";
    $("roundIssues").hidden=!failed.length;
    $("roundIssues").title="Show historical rounds with errors";
}

const numberLabel=n=>Number.isFinite(n)?n.toLocaleString("en-US"):"—";
const roundFilters={
    all:()=>true,errors:roundIssue,calls:t=>operationsOf(t).length,plans:t=>t.slots,
    returns:t=>t.collected||t.returned,deliveries:t=>t.delivered
};
function usageStats(rows){
    let input=0,output=0,inputs=0,outputs=0,hit=0,measured=0,covered=0;
    const valid=n=>Number.isSafeInteger(n)&&n>=0;
    for(const {usage:u} of rows){
        if(!u)continue;
        if(valid(u.prompt_tokens)){input+=u.prompt_tokens;inputs++}
        if(valid(u.completion_tokens)){output+=u.completion_tokens;outputs++}
        if(valid(u.prompt_tokens)&&valid(u.cache_hit_tokens)&&u.cache_hit_tokens<=u.prompt_tokens&&
                (u.cache_miss_tokens==null||u.cache_miss_tokens===u.prompt_tokens-u.cache_hit_tokens)){
            hit+=u.cache_hit_tokens;
            covered+=u.prompt_tokens;
            measured++;
        }
    }
    const pct=covered?(hit/covered*100).toFixed(1)+"%":"—";
    return {input:inputs?input:null,output:outputs?output:null,inputs,outputs,hit,count:rows.length,pct,covered,measured};
}
function usageBreakdown(turns){
    const sources={main:"Main model",tools:"Tools selector",notes:"Notes selector",
        memory:"Memory selector",summary:"Memory summary"};
    const groups=Object.fromEntries(Object.keys(sources).map(k=>[k,{calls:[],reused:0}]));
    let missing=0,unresolved=0;
    for(const t of turns){
        if(t.main_status==="answered"||t.main_status==="failed"||t.usage)
            groups.main.calls.push({state:t.main_status,usage:t.usage});
        if(!t.main_status||t.main_status==="pending")unresolved++;
        if(!Array.isArray(t.recall_events)){missing++;continue}
        for(const event of t.recall_events){
            if(!Object.hasOwn(groups,event?.source)||event.source==="main")continue;
            const group=groups[event.source];
            if(event.state==="reused")group.reused++;
            else if(event.state==="failed"||event.state==="answered")group.calls.push(event);
        }
    }
    const rows=Object.entries(sources).map(([key,label])=>{
        const {calls,reused}=groups[key],failed=calls.filter(c=>c.state==="failed").length;
        const stats=usageStats(calls),n=stats.count;
        const metric=(value,reports)=>numberLabel(value)+(reports&&reports<n?'<small>'+reports+'/'+n+'</small>':'');
        const unavailable=!n&&(key==="main"?unresolved:missing);
        const cache=stats.measured?stats.pct+'<small>'+numberLabel(stats.hit)+' / '+numberLabel(stats.covered)+
            ' · '+stats.measured+'/'+n+' calls</small>':'—';
        return '<tr data-source="'+key+'"><th scope="row">'+label+'</th><td>'+(unavailable?'—':numberLabel(n))+
            (failed?'<small>'+failed+' failed</small>':'')+(reused?'<small>'+reused+' reused</small>':'')+
            '</td><td>'+metric(stats.input,stats.inputs)+'</td><td>'+metric(stats.output,stats.outputs)+'</td><td>'+cache+'</td></tr>';
    });
    return '<table aria-label="Recorded token usage"><thead><tr><th>Source</th><th>Calls</th><th>Input</th><th>Output</th>'+
        '<th>Input cached</th></tr></thead><tbody>'+rows.join("")+'</tbody></table>'+
        '<small>Reported tokens only. A dash means unavailable. Partial counts show reporting calls / recorded calls. '+
        'Cache rates use measured input only. Reuse adds no calls.</small>'+
        (missing?'<small>Selector and summary records missing in '+plural(missing,"round")+'.</small>':'')+
        (unresolved?'<small>Main request status unconfirmed in '+plural(unresolved,"round")+'.</small>':'');
}
function metrics(tr){
    const turns=tr.turns;
    const calls=turns.reduce((a,t)=>a+(operationsOf(t).length||0),0);
    const failures=turns.filter(roundIssue).length;
    const unknown=turns.filter(t=>t.unconfirmed?.length).length;
    const line='<span>'+numberLabel(calls)+(calls===1?" tool call":" tool calls")+'</span><span>'+failures+(failures===1?' round with errors':' rounds with errors')+'</span>'+
        (unknown?'<span>'+plural(unknown,"round")+' with unconfirmed results</span>':"");
    const hint='<span class="usageLabel">Token usage</span>';
    const disclosure=turns.length?'<details><summary>'+hint+line+'</summary>'+usageBreakdown(turns)+'</details>':'<div>'+line+'</div>';
    if($("summary").dataset.summary===disclosure)return;
    const open=$("summary").querySelector("details")?.open;
    $("summary").dataset.summary=disclosure;
    $("summary").innerHTML=disclosure;
    if(open&&$("summary").querySelector("details"))$("summary").querySelector("details").open=true;
}
function issueReason(tr){
    if(tr.status==="frozen")return pausedText(tr);
    const issue=tr.issue;
    if(!issue)return tr.state==="blocked"?"Inspect the last recorded round for details.":"";
    return typeof issue==="string"?issue:issue.missing?.join?.(" ")||issue.reason||issue.message||JSON.stringify(issue);
}
function setTracking(on){
    state.follow=on;
    $("follow").setAttribute("aria-pressed",String(on));
    $("follow").textContent=on?"Following":"Follow";
    $("follow").title=on?"Stop following new rounds":"Track the newest recorded round";
}
function resetMonitor(){
    state.view="chat";
    state.pageStart=state.pageEnd=null;
    state.activity="tree";
    resetFileList();
    state.stale=false;
    state.synced=null;
    state.chatTop=null;
    state.chatEnd=true;
    $("findRound").value="";
    $("kind").value="all";
    $("activityList").textContent="";
    $("summary").textContent="";
    delete $("summary").dataset.summary;
    $("recent").hidden=true;
    $("fileRows").textContent="";
    $("files").scrollTop=0;
    setTracking(false);
}
function recentTicket(){
    const btn=$("recent");
    const last=state.tickets[0];
    btn.hidden=!!state.id||!!state.page||!last;
    if(btn.hidden)return;
    btn.innerHTML='<button data-id="'+esc(last.id)+'">'+icon("file")+'<span><small>Recent ticket · '+esc(ticketStatus(last))+
        '</small><b>'+esc(last.title||last.id)+'</b></span>'+icon("forward")+'</button>';
}
function monitor(tr){
    pausePanel(tr);
    const show=!!tr&&!state.page;
    const view=state.view||"chat";
    $("views").hidden=!show;
    $("history").hidden=!show||view!=="activity";
    $("files").hidden=!show||view!=="files";
    $("scroll").hidden=$("bottom").hidden=!!state.page||view!=="chat";
    $("attention").hidden=!show||tr.status==="frozen"||!issueReason(tr)||view==="files";
    if(!show){recentTicket();return;}
    for(const button of $("views").querySelectorAll("[data-view]"))
        button.setAttribute("aria-pressed",String(button.dataset.view===view));
    $("roundCount").textContent=numberLabel(tr.turns.length);
    $("fileCount").textContent=state.files?(state.fileQuery.pattern?"Matched ":"")+numberLabel(state.files.total):"";
    $("issueText").textContent=issueReason(tr);
    const label=state.stale?"Retry":state.synced?state.synced.toLocaleTimeString("en-GB"):"Syncing…";
    $("syncLabel").textContent=state.stale?label:"";
    $("sync").classList.toggle("stale",!!state.stale);
    $("sync").classList.toggle("loading",!state.stale&&(!state.synced||!!state.syncing));
    $("sync").title=state.stale?"Refresh failed. Try again.":"Last successful refresh. Click to refresh now.";
    $("sync").setAttribute("aria-label","Refresh ticket · "+label);
    if(view==="activity")drawHistory();
    if(view==="files")drawFiles();
}
function showView(view,filter,route){
    if(!state.timeline)return;
    if(state.view==="chat"&&view!=="chat"){
        state.chatTop=$("scroll").scrollTop;
        state.chatEnd=$("latest").hidden;
    }
    if(state.number)closeDetail();
    state.view=view;
    if(filter){
        $("kind").value=filter;
        $("findRound").value="";
        state.pageStart=state.pageEnd=null;
    }
    monitor(state.timeline);
    if(!route)routeURL();
    if(view==="chat"){
        $("scroll").scrollTop=state.chatEnd?$("scroll").scrollHeight:state.chatTop||0;
        position();
    }
}
let fileListVersion=0;
function resetFileList(query={pattern:"",offset:0,limit:hiveSettings.file_page_items}){
    fileListVersion++;
    state.files=null;
    state.fileHTML=state.fileError=lastFiles="";
    state.fileQuery=query;
    $("fileFilters").open=!!query.pattern||!!query.offset||query.limit!==hiveSettings.file_page_items;
    const fields=$("fileListFilter").elements;
    for(const [key,value] of Object.entries(state.fileQuery))fields.namedItem(key).value=String(value);
}
function setupFileList(){
    const form=$("fileListFilter"),fields=form.elements;
    const load=query=>{
        state.fileQuery=query;
        routeURL(true);
        state.files=null;
        state.fileError=lastFiles="";
        fields.namedItem("offset").value=String(query.offset);
        drawFiles();
        return loadFiles();
    };
    form.onsubmit=handle(()=>{
        const {pattern,offset,limit}=Object.fromEntries(new FormData(form));
        if(![offset,limit].every(v=>Number.isSafeInteger(Number(v))))throw Error("Choose whole numbers within the browser’s safe integer range.");
        return load({pattern,offset:Number(offset),limit:Number(limit)});
    });
    fields.namedItem("pattern").oninput=fields.namedItem("limit").oninput=()=>fields.namedItem("offset").value=String(0);
    $("clearFileList").onclick=handle(()=>{resetFileList();return load(state.fileQuery);});
    $("fileListPrev").onclick=handle(()=>load({...state.fileQuery,offset:Math.max(0,state.files.offset-state.fileQuery.limit)}));
    $("fileListNext").onclick=handle(()=>load({...state.fileQuery,offset:state.files.next_offset}));
}
async function loadFiles(){
    const request=++fileListVersion,id=state.id,tr=state.timeline;
    if(!tr||tr.id!==id)return;
    const query=state.fileQuery;
    const stamp=JSON.stringify([id,tr.checkpoint?.revision??tr.turns.length,phase(tr),query]);
    if(lastFiles===stamp&&!(state.view==="files"&&phase(tr)==="Working"))return;
    try{
        const page=await api("ticket-files",{id,...query});
        if(request!==fileListVersion)return;
        state.files=page;
        lastFiles=stamp;
        state.fileError="";
    }catch(e){
        if(request!==fileListVersion)return;
        state.files=null;
        state.fileError="Could not refresh files. "+e.message;
    }
    monitor(state.timeline);
}
function drawFiles(){
    const page=state.files;
    const message=state.fileError||(!page?"Loading files…":page.items.length?"":page.total?"Offset exceeds the available files.":state.fileQuery.pattern?"No matching files.":"Files saved to this ticket will appear here.");
    const paging=!!(page?.offset||page?.has_more);
    $("fileRange").textContent=!page?message:(paging&&page.items.length?(page.offset+1)+"–"+(page.offset+page.items.length)+" of ":"")+plural(page.total,"file");
    $("fileListPages").hidden=!paging;
    $("fileListPrev").disabled=!page?.offset;
    $("fileListNext").disabled=!page?.has_more;
    const html=!page?"":message?'<p>'+esc(message)+'</p>':page.items.map(f=>fileActions(f)).join("");
    if(html!==state.fileHTML){$("fileRows").innerHTML=html;state.fileHTML=html;}
}
const pageSize=hiveSettings.timeline_page;
function graphRow(t){
    const labels={delegate:"Assigned by",receive:"Sibling reply",return:"Returned from",continue:"Continues",retry:"Retries"};
    const sources=t.dependencies?.map(edge=>'<button class="edge" data-round="'+edge.source+'">'+
        esc(labels[edge.kind]||edge.kind)+' <b>#'+edge.source+'</b></button>').join("");
    const note=sources||(t.dependencies==null?"No recorded links":"User input");
    return '<div class="vertex" data-node="'+t.number+'">'+step(t)+'<div class="edges">'+note+'</div></div>';
}
function drawEdges(){
    const list=$("activityList");
    if(state.activity!=="graph"||!list.clientWidth)return;
    list.querySelector(".connectors")?.remove();
    const rows=Array.from(list.querySelectorAll(".vertex"));
    const y=new Map(rows.map(row=>[row.dataset.node,row.offsetTop+row.firstElementChild.offsetHeight/2]));
    const spans=[];
    let paths="";
    for(const row of rows){
        const end=y.get(row.dataset.node);
        for(const source of row.querySelectorAll(".edge")){
            const start=y.get(source.dataset.round);
            if(start==null||start>=end)continue;
            let lane=spans.findIndex(last=>last<=start);
            if(lane<0)lane=spans.length;
            spans[lane]=end;
            const x=36-6*(lane%6);
            paths+='<path d="M44 '+start+' H'+(x+3)+' q-3 0 -3 3 V'+(end-3)+' q0 3 3 3 H44 m-4 -3 4 3 -4 3"/>';
        }
    }
    if(rows.length)rows[0].insertAdjacentHTML("afterbegin",'<svg class="connectors" aria-hidden="true" viewBox="0 0 46 '+list.scrollHeight+'">'+paths+'</svg>');
}
function runDetails(){
    const tr=state.timeline,c=tr.checkpoint||{};
    const info=[["Worker",c.runner],["Checkpoint",c.revision==null?"None yet":"Revision "+c.revision],
        ["Stack depth",c.depth],["Phase",c.phase?.replaceAll("_"," ")||phase(tr)],["Recoveries",c.resumed],
        ["In flight",c.in_flight?"Round "+c.in_flight:"None"],["Invocation",c.waiting||"None"],
        ["Queued",tr.queued],["Model",tr.model],["Window",capacity(tr.capacity)]];
    const durations={};
    for(const t of tr.turns)for(const [part,ms] of Object.entries(t.timings_ms||{}))durations[part]=(durations[part]||0)+ms;
    const retrieval={};
    for(const t of tr.turns)for(const [source,parts] of Object.entries(t.retrieval_ms||{})){
        for(const [key,ms] of Object.entries(parts))if(Number.isFinite(ms)){
            const label=({tools_selector:"Tools selection",notes_selector:"Notes selection",memory_selector:"Memory selection",summaries:"Memory summaries",tools:"Tools",checklists:"Checklists",memory:"Memory"})[source]||source;
            const name=label+({query_ms:" · query",index_ms:" · index",inventory_ms:" · model lookup",embedding_ms:" · embedding"}[key]||"");
            retrieval[name]=(retrieval[name]||0)+ms;
        }
    }
    const breakdown=Object.entries(retrieval).map(([name,ms])=>pairRow(name,(ms/1000).toFixed(2)+" s")).join("");
    const seconds=Object.entries(durations).map(([key,ms])=>pairRow(key,(ms/1000).toFixed(2)+" s")).join("");
    editor("Run details",'<dl class="runFacts">'+info.map(([key,value])=>pairRow(key,String(value??"—"))).join("")+'</dl>'+
        (seconds?'<h3>Recorded time</h3><dl class="runFacts">'+seconds+'</dl>':"")+
        (breakdown?'<h3>Inside recall</h3><p>Query time includes model lookup and embedding. Memory can also wait for summaries. Shared requests run concurrently, so these times overlap.</p><dl class="runFacts">'+breakdown+'</dl>':"")+
        '<button type="button" id="probeModel" class="primary">Check local model services</button><div role="status" id="nodeReport"></div>');
    const btn=$("probeModel"),report=$("nodeReport");
    btn.onclick=async()=>{
        btn.disabled=true;
        report.textContent="Checking the configured services…";
        try{
            const result=await api("ticket-models",{probe:state.modelItems?.some(m=>m.profile==="pc")?"pc":tr.profile});
            const row=result.items.find(item=>item.generation);
            const text=service=>service?[service.model,service.state.replaceAll("_"," "),
                service.elapsed_ms!=null?service.elapsed_ms+" ms":""].filter(Boolean).join(" · "):"Unavailable";
            report.innerHTML='<dl>'+pairRow("Local chat",text(row?.generation))+pairRow("Embeddings",text(row?.embedding))+
                '</dl><p>Checks local Ollama model lists only. External chat providers are excluded. No prompt was sent.</p>';
        }catch(error){report.textContent=error.message;}
        finally{
            try{await refreshModels();}catch(error){report.append(" Could not refresh models. "+error.message);}
            btn.disabled=false;
        }
    };
}
function todoTree(turns,matches){
    const nodes=new Map();
    for(const t of turns){
        const meta=t.todo;
        const id=meta.id;
        if(!nodes.has(id))nodes.set(id,{id,role:"root",parent:null,goal:"",rounds:[],children:[],first:t.number});
        const node=nodes.get(id);
        if(!matches||matches.has(t))node.rounds.push(t);
        node.first=Math.min(node.first,t.number);
        if(meta.role&&meta.role!=="run")node.role=meta.role;
        if(meta.role==="root")node.role="root";
        if(meta.goal)node.goal=meta.goal;
        if(meta.parent!==undefined)node.parent=meta.parent;
    }
    const roots=[];
    let count=0;
    function visible(node){
        node.children=node.children.filter(visible).sort((a,b)=>a.first-b.first);
        if(node.rounds.length)count++;
        return node.rounds.length||node.children.length;
    }
    for(const node of nodes.values()){
        const parent=node.parent&&nodes.get(node.parent);
        if(parent&&parent!==node)parent.children.push(node);else roots.push(node);
    }
    return {roots:roots.filter(visible).sort((a,b)=>a.first-b.first),count};
}
function todoNode(node,tr,depth){
    const rounds=node.rounds,last=rounds.at(-1)||{};
    const role=node.role==="root"?"Root Todo":node.role==="step"?"Checklist step":node.role==="child"?"Child Todo":node.role==="run"?"Checklist run":"Todo";
    // A root Todo is the user message that opened it; never borrow another root's or the ticket's goal.
    const bound=node.role==="root"?((tr.messages||[]).find(m=>m.kind==="human"&&m.root_round===node.first)?.content||(node.first<=1?tr.input:"")):"";
    const goal=node.goal||bound||"";
    const label=node.role==="root"?"Request":node.role==="child"?"Goal":"Label";
    const title=goal.trim(),preview=automaticTitle(title);
    const input=goal?'<details class="todoGoal"><summary>'+label+'<span dir="auto">'+
        esc(preview)+(preview.length<title.length?"…":"")+'</span></summary>'+
        '<div class="prose" tabindex="0" dir="auto">'+esc(goal).replaceAll("\r","&#13;")+'</div></details>':"";
    const chips=rounds.map(t=>{
        const label=roundActionLabel(t);
        return '<button type="button" class="todoRound '+(roundIssue(t)?"bad ":"")+(state.number===t.number?"selected":"")+'" data-round="'+t.number+'" title="Round #'+t.number+' · '+esc(label)+'">#'+t.number+'<span>'+esc(label)+'</span></button>';
    }).join("");
    const children=node.children.map(child=>todoNode(child,tr,depth+1)).join("");
    const summary=rounds.length?plural(rounds.length,"round")+(last.status?" · "+last.status:""):"";
    return '<article class="todoNode '+(rounds.some(roundIssue)?"bad ":"")+'" data-todo="'+esc(node.id)+'" style="--todo-depth:'+depth+'">'+
        '<header class="todoHead"><span class="todoRole" data-role="'+esc(node.role||"root")+'">'+esc(chips?role:"Context")+'</span>'+
        '<div class="todoRounds">'+chips+'</div><small>'+esc(summary)+'</small></header>'+input+
        (children?'<div class="todoChildren">'+children+'</div>':'')+'</article>';
}
function drawHistory(move=false){
    const tr=state.timeline;
    const mode=state.activity||"tree";
    metrics(tr);
    $("checkpoint").textContent=tr.queued?"Queued "+tr.queued+" · Details":"Run details";
    $("treeMode").setAttribute("aria-pressed",String(mode==="tree"));
    $("timeMode").setAttribute("aria-pressed",String(mode==="time"));
    $("graphMode").setAttribute("aria-pressed",String(mode==="graph"));
    const list=$("activityList");
    list.classList.toggle("graph",mode==="graph");
    list.classList.toggle("tree",mode==="tree");
    const query=$("findRound").value.toLowerCase().trim().replace(/^#/,"");
    const numeric=/^\d+$/.test(query);
    const filter=roundFilters[$("kind").value];
    const matches=tr.turns.filter(t=>filter(t)&&(!query||(numeric?t.number===Number(query):
        [t.operation,t.kind,t.status,...operationsOf(t)].join(" ").toLowerCase().includes(query))));
    const total=matches.length;
    if(mode==="tree"){
        const tree=todoTree(tr.turns,new Set(matches));
        $("range").textContent=total?plural(tree.count,"Todo")+" · "+plural(total,"round"):"0 matches";
        $("older").hidden=$("newer").hidden=true;
        state.prevPage=state.nextPage=null;
        const html=tree.roots.map(node=>todoNode(node,tr,0)).join("")||
            (tr.turns.length?'<p>No rounds match this filter.</p>':'<p>No Todos recorded yet.</p>');
        if(state.activityHTML!==html||!list.firstChild){
            const top=list.scrollTop;
            const open=new Map([...list.querySelectorAll(".todoGoal[open]")].map(el=>
                [el.closest(".todoNode").dataset.todo,el.querySelector(".prose").scrollTop]));
            list.innerHTML=state.activityHTML=html;
            if(open.size)for(const el of list.querySelectorAll(".todoGoal")){
                const offset=open.get(el.closest(".todoNode").dataset.todo);
                if(offset===undefined)continue;
                el.open=true;
                el.querySelector(".prose").scrollTop=offset;
            }
            list.scrollTop=move?0:top;
        }
        return;
    }
    $("older").hidden=$("newer").hidden=false;
    const last=Math.max(0,total-pageSize);
    const start=Math.min(state.pageStart??last,last);
    const end=Math.min(total,state.pageEnd??start+pageSize);
    state.prevPage={start:Math.max(0,start-pageSize),end:start};
    state.nextPage=end+pageSize>=total?null:{start:end,end:end+pageSize};
    const rows=matches.slice(start,end);
    $("older").disabled=!start;
    $("newer").disabled=end>=total;
    $("range").textContent=total?(start+1)+"–"+end+" of "+numberLabel(total):"0 matches";
    const html=rows.map(mode==="graph"?graphRow:step).join("")||'<p>No rounds match this filter.</p>';
    const atEnd=list.scrollHeight-list.scrollTop-list.clientHeight<hiveSettings.timeline_tail_px;
    if(state.activityHTML!==html||!list.firstChild){
        const top=list.scrollTop;
        list.innerHTML=state.activityHTML=html;
        drawEdges();
        list.scrollTop=(state.pageStart==null&&atEnd&&!query)?list.scrollHeight:top;
    }
    if(move)list.scrollTop=state.pageStart==null&&!query?list.scrollHeight:0;
}

function setupMonitor(){
    resetMonitor();
    for(const [button,mode] of [["treeMode","tree"],["graphMode","graph"],["timeMode","time"]])
        $(button).onclick=()=>{state.activity=mode;state.pageStart=state.pageEnd=null;drawHistory(true);routeURL(true);};
    $("checkpoint").onclick=runDetails;
    new ResizeObserver(drawEdges).observe($("activityList"));
    $("views").onclick=handle(e=>{
        const b=e.target.closest("[data-view]");
        if(b&&b.dataset.view!==state.view)showView(b.dataset.view);
    });
    $("recent").onclick=handle(e=>{
        const id=e.target.closest("[data-id]")?.dataset.id;
        if(id)return openTicket(id);
    });
    $("sync").onclick=handle(async()=>{
        const button=$("sync");
        if(button.disabled)return;
        button.disabled=true;state.syncing=true;button.classList.add("loading");button.setAttribute("aria-busy","true");
        try{lastFiles="";await refresh();}
        finally{state.syncing=false;button.disabled=false;button.classList.remove("loading");button.removeAttribute("aria-busy");}
    });
    $("issueDetail").onclick=()=>{
        const tr=state.timeline;
        const last=tr.turns.at(-1);
        editor("Current issue",'<div class="prose">'+esc(issueReason(tr))+'</div>'+
            (last?'<footer><button id="openLast" class="primary">Inspect round '+last.number+'</button></footer>':""));
        if(last)$("openLast").onclick=handle(()=>{$("editor").close();return inspect(last.number);});
    };
    $("roundIssues").onclick=()=>showView("activity","errors");
    $("lastRound").onclick=handle(()=>inspect(state.timeline.turns.at(-1).number));
    $("allRounds").onclick=()=>showView("activity","all");
    $("findRound").oninput=$("kind").onchange=()=>{
        state.pageStart=state.pageEnd=null;drawHistory(true);routeURL(true);
    };
    $("findRound").onkeydown=e=>{
        const hits=$("activityList").querySelectorAll(".step,.todoRound");
        if(e.key==="Enter"&&!e.isComposing&&hits.length===1){
            e.preventDefault();
            hits[0].click();
        }
    };
    const move=page=>{
        state.pageStart=page?.start??null;
        state.pageEnd=page?.end??null;
        drawHistory(true);
    };
    $("older").onclick=()=>move(state.prevPage);
    $("newer").onclick=()=>move(state.nextPage);
    $("activityList").onscroll=()=>{
        const list=$("activityList");
        if(!state.prevPage||!list.clientHeight||$("findRound").value||state.pageStart!=null)return;
        if(list.scrollTop+list.clientHeight<list.scrollHeight-hiveSettings.timeline_margin_px){
            state.pageStart=state.prevPage.end;
            state.pageEnd=state.pageStart+list.childElementCount;
        }
    };
    $("activityList").onclick=e=>{
        const el=e.target.closest("[data-round]");
        if(el)return handle(()=>inspect(Number(el.dataset.round)))(e);
    };
    $("follow").onclick=handle(async()=>{
        setTracking(!state.follow);
        if(state.follow)await inspect(state.timeline.turns.at(-1).number,true);
    });
    $("round").onfocus=()=>{setTracking(false);$("round").select();};
    $("round").oninput=()=>{
        $("goRound").hidden=false;$("round").setCustomValidity("");
    };
    $("round").onkeydown=e=>{
        if(e.key==="Escape"){
            e.stopPropagation();$("round").value=state.number;
            $("round").setCustomValidity("");$("goRound").hidden=true;$("round").blur();
        }
    };
    $("jumpForm").onsubmit=handle(()=>{
        const n=Number($("round").value);
        if(!state.timeline.turns.some(t=>t.number===n)){
            $("round").setCustomValidity("Round not found in this ticket.");
            $("round").reportValidity();return;
        }
        $("round").blur();$("goRound").hidden=true;
        return inspect(n);
    });
    $("roundBar").onclick=e=>{
        const target=e.target.closest("[data-section]")?.dataset.section;
        if(target)showRoundSection(target);
    };
    $("roundMode").onclick=()=>{
        const developer=$("roundMode").getAttribute("aria-pressed")!=="true";
        $("roundMode").setAttribute("aria-pressed",String(developer));
        for(const el of $("trace").querySelectorAll("details"))el.open=developer&&!el.closest(".inspectorStats");
        $("expandRound").textContent="Expand all";
    };
    $("expandRound").onclick=()=>{
        const open=$("expandRound").textContent==="Expand all";
        for(const d of $("trace").querySelectorAll("details"))d.open=open;
        $("expandRound").textContent=open?"Collapse all":"Expand all";
    };
    document.addEventListener("visibilitychange",()=>{
        if(!document.hidden&&state.id&&!refreshing)handle(refresh)();
    });
}
