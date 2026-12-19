"use strict";
const listViews=new Map();
let projects=[],restoring=false,flashTimer,selectionVersion=0;
const currentProject=()=>projects.find(p=>p.id===project());
const owners=rows=>Object.fromEntries(rows.map(t=>[t.id,t.pm??null]));
const ticketStatus=t=>t.status==="closed"?"Closed":t.frozen?t.pausing?"Pausing…":"Paused":({working:"Working",completed:"Ready",blocked:"Needs attention"}[t.phase]|| (t.status==="queued"?"Queued":"Open"));
const busyTicket=t=>["Working","Pausing…","Queued"].includes(ticketStatus(t));
const plural=(n,noun)=>n+" "+noun+(n===1?"":"s");
const dateLabel=value=>{
    if(!value)return "—";
    const stamp=new Date(typeof value==="number"?value*1000:value);
    return Number.isNaN(stamp.valueOf())?String(value):stamp.toLocaleString("en",{month:"short",day:"numeric",year:"numeric",hour:"2-digit",minute:"2-digit"});
};
const statusTag=text=>'<span class="tag" data-phase="'+esc(text)+'">'+esc(text)+'</span>';
const action=(name,label,svg="",style="")=>'<button type="button" class="'+style+'" data-action="'+name+'">'+(svg?icon(svg):"")+esc(label)+'</button>';
const field=(name,label,value="",length=200,required=false)=>'<label class="field">'+esc(label)+'<input name="'+name+'" value="'+esc(value)+'" maxlength="'+length+'" '+(required?'required':'')+'></label>';
const pairRow=(name,value)=>'<div class="fact"><dt>'+esc(name)+'</dt><dd>'+esc(value||"—")+'</dd></div>';
function flash(message){
    $("flash").textContent=message;$("flash").hidden=false;
    clearTimeout(flashTimer);flashTimer=setTimeout(()=>$("flash").hidden=true,3700);
}
function populateProjects(items,chosen){
    projects=items.sort((a,b)=>Number(!!a.archived)-Number(!!b.archived)||a.name.localeCompare(b.name));
    $("project").innerHTML=projects.map(p=>'<option value="'+esc(p.id)+'">'+esc(p.name+(p.archived?" · Archived":""))+'</option>').join("");
    if(projects.some(p=>p.id===chosen))$("project").value=chosen;
}
function routeURL(){
    const segment=state.page==="projects"?"projects":state.page==="project"?"project/"+encodeURIComponent(project()):
        state.id?encodeURIComponent(state.id)+(state.number?"/"+state.number:""):"new/"+encodeURIComponent(project());
    const next="#"+segment;
    if(restoring||next===location.hash)return;
    const replace=!location.hash||state.number&&history.state?.inspect;
    const data={inspect:!!state.number,parent:replace?history.state?.parent:location.hash};
    history[replace?"replaceState":"pushState"](data,"",location.pathname+next);
}
function backToTicket(){
    if(history.state?.parent==="#"+state.id)history.back();
    else{state.number=0;history.replaceState({},"","#"+state.id);closeDetail();}
}
async function locate(){
    const [section,n]=location.hash.slice(1).split("/").map(decodeURIComponent);
    const page=section==="projects"||section==="project"?section:"";
    const id=page||section==="new"?"":section;
    let chosen=(section==="new"||section==="project")&&n||localStorage.getItem("hive.project");
    restoring=true;
    try{
        if(id){
            const found=await api("ticket-get",{id}).catch(()=>null);
            if(found?.project)chosen=found.project;
        }
        if(projects.some(p=>p.id===chosen))$("project").value=chosen;
        if(!projects.length||page==="projects")return await showPage("projects");
        if(page==="project"||(!id&&currentProject()?.archived))return await showPage("project");
        await tickets();
        if(id&&!state.tickets.some(t=>t.id===id)){
            await showPage("project");
            flash("This ticket is no longer available.");
        }else await openTicket(id,Number(n));
    }finally{
        restoring=false;
        history.replaceState({...history.state,inspect:!!state.number},"",location.pathname+"#"+(state.page==="projects"?"projects":state.page==="project"?"project/"+encodeURIComponent(project()):state.id?state.id+(state.number?"/"+state.number:""):"new/"+encodeURIComponent(project())));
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
    $("overview").disabled=!p;
    $("projects").classList.toggle("on",home);
    $("overview").classList.toggle("on",over);
    $("new").disabled=!p||!!p.archived;
    $("new").title=p?.archived?"Restore this project to start work":"Start a new ticket";
    if(state.page){
        $("title").textContent=home?"Projects":p?.name||"Project";
        document.title=$("title").textContent+" · Hive";
    }
}
async function showPage(page){
    if(mobile.matches)sidebar(false);
    if(!state.page){drafts.set(draftKey(),$("message").value);$("message").value="";}
    const version=++state.version;
    state.id="";state.page=page;state.project=project();
    closeDetail();paint(null);
    $("collection").onscroll=null;
    $("collection").innerHTML='<div class="library">Loading…</div>';
    const [catalog,listed]=await Promise.all([api("projects-list"),api("ticket-list")]);
    if(version!==state.version)return;
    const chosen=project();
    populateProjects(catalog.items,chosen);
    if(!projects.length||!projects.some(p=>p.id===chosen))state.page="projects";
    state.project=project();
    state.all=listed.items;
    state.tickets=listed.items.filter(t=>t.project===project()).sort((a,b)=>b.id.localeCompare(a.id));
    paintTickets();updateShell();routeURL();
    const home=state.page==="projects",p=currentProject();
    const rows=home?projects:state.tickets;
    const total=home?listed.items.length:rows.filter(t=>ticketStatus(t)!=="Closed").length;
    $("collection").innerHTML='<section class="library"><div class="libtop"><div><h2>'+esc(home?"Your projects":p.name)+'</h2><p>'+
        esc(home?plural(projects.length,"project")+" · "+plural(total,"ticket"):p.id+" · "+(p.archived?"Archived":total+" open")+" · "+rows.length+" total")+'</p></div><div class="actions">'+
        (home?action("create","New project","plus","primary"):action("settings","Settings","settings","quiet")+(p.archived?"":action("new","New ticket","new","primary")))+'</div></div>'+
        (home?"":'<div class="root">'+icon("folder")+'<span>'+esc(p.root||"Default Hive workspace")+'</span></div>')+
        '<div class="filters"><label class="lookup">'+icon("search")+'<input type="search" id="lookup" aria-label="Filter list" placeholder="'+
        (home?"Search projects or paths":"Search title, goal, note or ID")+'"></label><select id="scopeFilter" aria-label="Filter status">'+
        (home?["All projects","Active","Archived"]:["All tickets","Working","Ready","Needs attention","Open","Paused","Queued","Closed"]).map(x=>'<option>'+x+'</option>').join("")+'</select></div>'+
        '<div id="results"></div></section>';
    $("collection").scrollTop=0;
    const viewKey=home?"projects":"project/"+project();
    const saved=listViews.get(viewKey)||{};
    $("lookup").value=saved.query||"";
    $("scopeFilter").selectedIndex=saved.index||0;
    const remember=()=>listViews.set(viewKey,{query:$("lookup").value,index:$("scopeFilter").selectedIndex,scroll:$("collection").scrollTop});
    $("lookup").oninput=$("scopeFilter").onchange=()=>{remember();showRows();};
    showRows();
    $("collection").scrollTop=saved.scroll||0;
    $("collection").onscroll=()=>{if($("lookup"))remember();};
}
function showRows(){
    const home=state.page==="projects",key=$("lookup").value.trim().toLowerCase(),filter=$("scopeFilter");
    const data=home?projects:state.tickets;
    const rows=data.flatMap(item=>{
        const tag=home?(item.archived?"Archived":"Active"):ticketStatus(item);
        if(filter.selectedIndex&&filter.value!==tag)return [];
        if(![item.id,item.name,item.title,item.root,item.goal,item.workspace_note].join(" ").toLowerCase().includes(key))return [];
        const group=home?state.all.filter(t=>t.project===item.id):[];
        const active=group.filter(busyTicket).length;
        const meta=home?(item.name===item.id?"":item.id+" · ")+plural(group.length,"ticket")+(active?" · "+active+" running":""):item.id+(item.rounds?" · "+plural(item.rounds,"round"):"");
        return ['<div class="entry"><button data-open="'+esc(item.id)+'">'+icon(home?"folder":"file")+'<span><b>'+esc(home?item.name:item.title)+'</b><small>'+esc(meta)+'</small></span>'+(home?"":'<small class="when">'+esc(dateLabel(item.updated||item.created))+'</small>')+statusTag(tag)+'</button>'+
            '<button class="dots" aria-label="'+(home?"Project settings ":"Ticket details ")+esc(item.id)+'" data-settings="'+esc(item.id)+'">'+icon("more")+'</button></div>'];
    });
    const content=rows.join("")||'<div class="blank">'+icon(home?"folder":"file")+'<h3>'+(data.length?"No matches":home?"Create your first project":"No tickets yet")+'</h3><p>'+
        (data.length?"Try a different search or filter.":home?"Give your work a name and choose where Hive can work.":"Start a ticket to see its conversation and rounds here.")+'</p></div>';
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
    if(description)description.textContent=over?p.id+" · "+(p.archived?"Archived":total+" open")+" · "+state.tickets.length+" total":plural(projects.length,"project")+" · "+plural(state.all.length,"ticket");
    showRows();paintTickets();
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
        try{await fn(values);}catch(err){panelError(err);}finally{button.disabled=false;}
    };
}
function panelError(err){
    if(!$("editor").open)return banner(err.message);
    $("editorError").textContent=err.message;
    $("editorError").hidden=false;
    $("editorError").scrollIntoView({block:"nearest"});
}
function deleteText(id,count,whole){
    const list=plural(count,"ticket");
    return (whole?"Permanently remove project "+id+" and "+list:"Permanently remove "+list+" from "+id)+
        ".\n\nRemoved\nConversations, rounds, ticket memory, notes and Hive-managed ticket files."+
        (whole?" Project records, knowledge, logs and managed artifacts are also removed.":"")+
        "\n\nKept\n"+(whole?"":"The project and other tickets. ")+"Workspace files, including Shell outputs, shared tools and checklists.\n\nPause running tickets first. This cannot be undone.";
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
    selectedProject=p;
    const rows=state.all.filter(t=>t.project===p.id);
    const open=rows.filter(t=>ticketStatus(t)!=="Closed");
    editor("Project settings",'<dl>'+pairRow("Name",p.name)+pairRow("Project ID",p.id)+pairRow("Created",dateLabel(p.created))+pairRow("Workspace",p.root||"Default Hive workspace")+pairRow("Tickets",rows.length+" total · "+open.length+" not closed")+'</dl>'+
        (p.archived?'<p>Archived projects are read-only. Restoring this project does not restart any ticket.</p>'+action("restore","Restore project","refresh","quiet"):
        '<div class="actions">'+action("rename","Rename","new","quiet")+action("folder","Change workspace","folder","quiet")+'</div>')+
        '<section class="risk">'+(p.archived?"":'<h3>Archive project</h3><p>Keep records read-only. Restore at any time.'+(open.length?" Close all tickets first.":"")+'</p><button data-action="archive" class="quiet" '+(open.length?"disabled":"")+'>Archive</button>')+
        '<h3>Delete project</h3><p>Removes the project and its '+plural(rows.length,"ticket")+'. Workspace files stay on disk.</p>'+action("removeProject","Review deletion","","destructive")+'</section>');
}
function projectAction(key){
    const p=selectedProject;
    if(key==="settings")return projectEditor(currentProject());
    if(key==="projectBack")return projectEditor(p);
    if(key==="create")return editForm("New project",form(field("name","Project name","",100,true)+
        '<p>The name sets a permanent project ID. You can change the display name later.</p>'+field("root","Workspace path (optional)","",1024)+
        '<p>Use an absolute folder path or leave blank for the default Hive workspace.</p>',"Create project"),async v=>{
        if(!v.name.trim())throw Error("Enter a project name.");
        const r=await api("projects-create",{name:v.name.trim(),root:v.root.trim()});
        if(!r.id)throw Error("Creation was not confirmed. Refresh the project list.");
        await afterProject(r.id,"Project created");
    });
    const back=["projectBack","Back to settings"];
    if(key==="rename")return editForm("Rename project",form(field("name","Display name",p.name,100,true)+
        '<p>The project ID, ticket links and files stay in place.</p>',"Save name",...back),async v=>{
        if(!v.name.trim())throw Error("Enter a name.");
        await api("projects-rename",{id:p.id,name:v.name.trim()});
        await afterProject(p.id,"Project renamed");
    });
    if(key==="folder")return editForm("Change workspace",form(field("root","Absolute workspace path",p.root,1024)+
        '<p>Future workspace access uses this folder. Existing files are not copied or moved. Leave blank to return to the default folder. Pause running tickets before switching.</p>',"Save workspace",...back),async v=>{
        await api("projects-set-root",{id:p.id,root:v.root.trim()});
        await afterProject(p.id,"Workspace updated");
    });
    if(key==="archive"||key==="restore")return (async()=>{
        await api("projects-"+key,{id:p.id});
        await afterProject(p.id,key==="archive"?"Project archived":"Project restored");
    })();
    if(key==="removeProject"){
        const rows=state.all.filter(t=>t.project===p.id);
        editForm("Delete project?",form('<p>'+esc(deleteText(p.id,rows.length,true))+'</p>'+
            '<dl>'+pairRow("Workspace kept",p.root||"Default Hive workspace")+'</dl>'+
            (rows.length?fold("Affected tickets",String(rows.length),rows.map(t=>'<p>'+esc(t.id+" · "+t.title)+'</p>').join("")):"")+
            field("confirm","Type "+p.id+" to confirm","",180,true),"Delete permanently",...back,true),async v=>{
                if(v.confirm!==p.id)throw Error("The project ID does not match.");
                const result=await api("projects-delete",{id:p.id,purge:true,confirm:v.confirm,owners:owners(rows)});
                if(!result.deleted)throw Error("Deletion was not confirmed. Refresh the list.");
                for(const t of rows)drafts.delete(t.id);
                drafts.delete("new/"+p.id);
                await afterProject("","Project deleted");
            });
        blockBusy(rows);
    }
}
async function ticketEditor(id){
    const key=++selectionVersion;
    const detail=await api("ticket-get",{id});
    const t={...state.tickets.find(row=>row.id===id),...detail};
    if(key!==selectionVersion||t.project!==project())return;
    const tr=state.id===id?state.timeline:null;
    if(tr){t.phase=tr.state;t.pausing=tr.pausing;t.frozen=tr.status==="frozen";}
    selectedTicket=t;
    const editable=t.status!=="closed"&&!currentProject()?.archived;
    const facts='<dl>'+pairRow("Ticket ID",id)+pairRow("Project",currentProject()?.name)+pairRow("Status",tr?phase(tr):ticketStatus(t))+
        pairRow("Created",dateLabel(t.created))+(tr?pairRow("Model",tr.model)+pairRow("Activity",tr.turns.length+" rounds · "+tr.turns.reduce((s,r)=>s+(r.executed?.length||0),0)+" calls"):"")+'</dl>';
    const goal=fold("Original request","",'<div class="prose">'+esc(t.goal)+'</div>',"goal",true);
    const body=facts+goal+field("title","Title",t.title,200,true)+
        '<label class="field">Workspace note<textarea name="note" rows="3" maxlength="4000" placeholder="Add context for your own reference">'+esc(t.workspace_note)+'</textarea></label>'+
        '<p>These edits organize your workspace. To change the task, send a follow-up in the conversation. The original request stays intact.</p>';
    const remove=currentProject()?.archived?"":'<section class="risk">'+action("removeTicket","Delete ticket…","","destructive")+'</section>';
    if(!editable)return editor("Ticket details",facts+goal+(t.verdict?'<dl>'+pairRow("Verdict",t.verdict)+pairRow("Summary",t.summary)+'</dl>':"")+'<p>'+esc(t.workspace_note)+'</p><p>Read only</p>'+remove);
    const canClose=["Ready","Paused"].includes(tr?phase(tr):ticketStatus(t));
    const close=canClose?action("finishTicket","Close ticket…","","quiet"):"<p>Pause active work before closing a ticket.</p>";
    editForm("Ticket details",form(body,"Save changes")+close+remove,async v=>{
        await api("ticket-edit",{id,project:t.project,owner:t.pm,version:t.edit_version||0,title:v.title,note:v.note});
        $("editor").close();
        if(state.page)await showPage(state.page);else{await tickets();await refresh();}
        flash("Changes saved");
    });
}
function finishTicket(){
    const t=selectedTicket;
    editForm("Close ticket?",form('<p>'+esc(t.id)+' · '+esc(t.title)+'</p><p>Closing ends this ticket permanently. Its history and files remain available. You cannot resume it or send more messages.</p><label class="field">Verdict<select name="verdict" required><option value="">Choose a verdict</option><option value="accepted">Accepted</option><option value="rejected">Rejected</option></select></label>'+field("summary","Closing summary","",1000,true),"Close ticket","ticketBack","Back to details"),async v=>{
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
    $("projects").onclick=handle(()=>showPage("projects"));
    $("overview").onclick=handle(()=>showPage("project"));
    $("roundIssues").onclick=()=>activityList(true);
    $("lastRound").onclick=handle(()=>inspect(state.timeline.turns.at(-1).number));
    $("allRounds").onclick=()=>activityList(false);
    $("info").onclick=handle(()=>ticketEditor(state.id));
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
            else if(key==="finishTicket")finishTicket();
            else if(key==="removeTicket")reviewTicket();
            else if(key==="ticketBack")await ticketEditor(selectedTicket.id);
            else await projectAction(key);
        }catch(error){panelError(error);}finally{button.disabled=false;}
    };
    setInterval(()=>{
        if(state.page&&!document.hidden&&!document.querySelector("dialog[open]")&&!refreshing){
            refreshing=true;
            refreshList().catch(e=>banner(e.message)).finally(()=>refreshing=false);
        }
    },5000);
    window.onpopstate=handle(async()=>{
        for(const dialog of document.querySelectorAll("dialog[open]"))dialog.close();
        const [id,n]=location.hash.slice(1).split("/");
        if(state.id&&id===state.id){
            restoring=true;
            try{if(n)await inspect(Number(n));else closeDetail();}finally{restoring=false;}
            return;
        }
        await locate();
    });
}
function roundIssue(t){
    return t.failures?.length||["failed","rejected","interrupted"].includes(t.status);
}
function paintMeter(tr){
    const turns=tr?.turns||[],tail=turns.at(-1);
    $("meter").hidden=!tail;
    if(!tail)return;
    const last=turns.findLast(t=>t.executed?.length);
    const failed=turns.filter(roundIssue);
    const labels={waiting_model:"Waiting for model",waiting_tool:"Running tool",preparing:"Preparing input",slots:"Processing tools",
        children:"Processing Todos",waiting_child:"Waiting for Todo",returning:"Returning output",blocked:"Blocked"};
    const label=phase(tr)==="Working"?(tail.status==="doing"?"Waiting for model":labels[tr.stack.at(-1)?.state]||"Working"):phase(tr);
    $("lastRound").textContent="Round "+tail.number+" · "+label;
    $("lastRound").title=last?"Last tool · "+last.executed.at(-1)+" · Round "+last.number:"View latest model input and output";
    $("roundIssues").textContent=failed.length+" with errors";
    $("roundIssues").hidden=!failed.length;
    $("meter").title=plural(turns.length,"round")+" · "+plural(turns.reduce((n,t)=>n+(t.executed?.length||0),0),"tool call");
}
function activityList(errors){
    const tr=state.timeline;
    const list=errors?tr.turns.filter(roundIssue):tr.turns;
    const count=tr.turns.reduce((n,t)=>n+(t.executed?.length||0),0);
    const last=tr.turns.findLast(t=>t.executed?.length);
    editor(errors?"Rounds with errors":"Ticket activity",
        '<p>'+esc(plural(tr.turns.length,"round")+" · "+plural(count,"tool call")+" · "+tr.turns.filter(roundIssue).length+" rounds with errors")+'</p>'+
        (last?'<p>Last tool · '+esc(last.executed.at(-1))+' · Round '+last.number+'</p>':"")+
        '<div id="activityList">'+list.map(step).join("")+'</div>');
    $("activityList").onclick=handle(e=>{
        const el=e.target.closest("[data-round]");
        if(el){$("editor").close();return inspect(Number(el.dataset.round));}
    });
    $("activityList").scrollTop=$("activityList").scrollHeight;
}