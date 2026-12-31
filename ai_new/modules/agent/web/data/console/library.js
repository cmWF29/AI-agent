"use strict";

window.openLibrary=async function(){
    const dialog=document.createElement("dialog"), pid=project()||undefined;
    dialog.id="catalog";
    dialog.setAttribute("aria-labelledby","catalog-title");
    const sections={methods:"Skills",tools:"Tools",knowledge:"Knowledge",indexes:"Indexes",memory:"Memory",prompts:"Prompts"};
    dialog.innerHTML='<div class="lib-head"><h1 id="catalog-title">Library</h1><small>'+esc(currentProject()?.name||"Shared")+
        '</small><button data-reload>Reload</button><button data-close aria-label="Close library">'+icon("close")+'</button></div>'+
        '<div class="lib-tabs">'+Object.entries(sections).map(([id,label])=>'<button data-tab="'+id+'">'+label+'</button>').join("")+
        '</div><div class="lib-status" role="status"></div><div class="lib-content"></div>';
    document.body.append(dialog);
    const get=selector=>dialog.querySelector(selector), content=get(".lib-content"), status=get(".lib-status");
    const navigation=dialog.querySelectorAll("[data-tab], [data-reload], [data-close]");
    let section="methods", data, latestRead, dirty=false, busy=false, ticket=state.id||undefined;
    const parts=s=>s.split(" / ").map(v=>v.trim().replace(/\\([\\\/nr])/g,(_,c)=>c==="n"?"\n":c==="r"?"\r":c));
    const pathText=path=>path.map(s=>s.replaceAll("\\","\\\\").replaceAll("/","\\/")
        .replaceAll("\n","\\n").replaceAll("\r","\\r")).join(" / ");
    const btn=(name,text,cls="")=>'<button type="button" data-op="'+name+'" class="'+cls+'">'+esc(text)+'</button>';
    const input=(name,label,value="",multi=false)=>'<label>'+esc(label)+(multi?
        '<textarea name="'+name+'">'+esc(value)+'</textarea>':'<input name="'+name+'" value="'+esc(value)+'">')+'</label>';
    const val=(name,root=dialog)=>root.querySelector('[name="'+name+'"]').value;
    const editor=()=>get(".lib-editor");
    const read=()=>({section,project:pid,ticket:section==="memory"?ticket:undefined});
    function message(text="",error=false){
        status.textContent=text;
        status.classList.toggle("bad",error);
    }
    function discard(){
        return !busy&&(!dirty||confirm("Discard unsaved library changes?"));
    }
    function lock(value){
        busy=content.inert=value;
        for(const el of navigation)el.disabled=value;
    }
    async function run(fn){
        if(busy)return;
        lock(true);
        message("Working…");
        try{return await fn();}
        catch(error){message(error.message,true);}
        finally{lock(false);}
    }
    get("[data-close]").onclick=()=>{if(discard())dialog.close();};
    dialog.oncancel=e=>{if(!discard())e.preventDefault();};
    const origin=history.state, address=location.href;
    dialog.allowHistory=()=>{
        // popstate arrives after traversal. Undo a declined move without replacing its destination.
        if(location.href===address&&history.state?.position===origin?.position)return false;
        if(discard())return true;
        const delta=origin?.position-history.state?.position;
        if(delta)history.go(delta);
        else history.pushState(origin,"",address);
        return false;
    };
    function beforeUnload(event){
        if(!dialog.open||(!dirty&&!busy))return;
        event.preventDefault();
        event.returnValue=true;
    }
    window.addEventListener("beforeunload",beforeUnload);
    dialog.onclose=()=>{
        window.removeEventListener("beforeunload",beforeUnload);
        dialog.remove();
    };
    dialog.showModal();
    get("[data-reload]").onclick=()=>{if(discard())load();};
    for(const el of dialog.querySelectorAll("[data-tab]"))el.onclick=()=>{
        if(!discard())return;
        section=el.dataset.tab;
        load();
    };
    function render(){
        if(section==="methods")methods();
        if(section==="tools")tools();
        if(section==="prompts")prompts();
        if(section==="indexes")indexes();
        if(section==="memory")memory();
        if(section==="knowledge")knowledge();
    }
    async function load(saved){
        const request=read();
        latestRead=request;
        const current=()=>dialog.open&&latestRead===request;
        dirty=false;
        message("Loading "+sections[section]+"…");
        content.classList.remove("editing","selected");
        content.dataset.section=section;
        for(const el of dialog.querySelectorAll("[data-tab]"))el.setAttribute("aria-pressed",String(el.dataset.tab===section));
        content.replaceChildren();
        content.classList.toggle("single",section==="indexes"||section==="knowledge");
        try{
            const result=section==="memory"&&!ticket?{records:[],indexes:[]}:await api("library-control",request);
            if(!current())return;
            data=result;
            message();
            render();
            if(saved){
                const count=saved.count===undefined?"":plural(saved.count,"Skill")+" updated. ";
                const feedback={
                    ready:"Index ready. "+saved.indexed+" texts embedded, "+saved.reused+" reused.",
                    unavailable:"Index refresh failed. Retry in Indexes → Sync and search or on the next recall.",
                    superseded:"A later change superseded this index. Check the current revision in Indexes.",
                    private:"The index is private to this branch."
                };
                message("Saved. "+count+(feedback[saved.index_status]||"The library now shows the current revision."),
                    saved.index_status==="unavailable");
            }
        }catch(error){
            if(!current())return;
            if(section==="memory"&&ticket){
                ticket=undefined;
                data={records:[],indexes:[]};
                memory();
            }
            message((saved?"Saved. Reload failed. ":"")+error.message,true);
        }
    }
    async function save(change,risk){
        if(!confirm(risk))return;
        const refresh=await run(async()=>{
            const result=await api("library-control",{...read(),change:{...change,confirm:true,revision:data.revision}});
            if(change.action==="sync"){
                data=result;
                indexes();
                message("Index sync complete.");
            }else return result.result||{};
        });
        if(refresh)await load(refresh);
    }
    function knowledge(){
        const rows=data.result.sources, archived=data.result.archived;
        content.innerHTML='<div class="lib-editor"><h2>Project documents</h2>'+
            '<p>Tickets in this project can retrieve original excerpts. Replacing or removing a document changes current references. Existing ticket records keep past excerpts.</p>'+
            (archived?'<p>Archived project · read only</p>':
                '<label>Import UTF-8 text or Markdown<input type="file" accept=".txt,.md"></label>'+btn("upload","Import and index"))+
            (rows.length?rows.map((row,i)=>'<p><strong>'+esc(row.name)+'</strong> · '+row.chars.toLocaleString()+' characters '+
                btn("open-"+i,row.ref)+(archived?"":btn("remove-"+i,"Remove"))+'</p>').join("")+
            input("query","Search the documents or read a reference")+btn("search","Look up")+
            '<pre class="lib-result" aria-live="polite"></pre>':'<p>No documents in this project yet.</p>')+'</div>';
        if(!archived)bind("upload",async()=>{
            const file=get('input[type="file"]').files[0];
            if(!file)return message("Choose a file to import.",true);
            const revision=data.revision;
            const text=await run(async()=>new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()));
            if(text===undefined||revision!==data.revision)return;
            const action=rows.some(row=>row.name===file.name)?"Replace":"Import";
            await save({action:"save",name:file.name,text},action+" "+file.name+" for this project?");
        });
        const search=query=>run(async()=>{
            const {result}=await api("library-control",{...read(),change:{action:"search",query,revision:data.revision,confirm:true}});
            get(".lib-result").textContent=result.content;
            message();
        });
        if(rows.length)bind("search",()=>search(val("query")));
        rows.forEach((row,i)=>{
            bind("open-"+i,()=>search(row.ref));
            if(!archived)bind("remove-"+i,()=>save({action:"remove",name:row.name},"Remove "+row.name+" and its current index from this project?"));
        });
    }
    function browser(rows,draw,actions="",empty="No items."){
        content.innerHTML='<div class="lib-browse">'+actions+'<input type="search" placeholder="Find in '+esc(sections[section])+
            '" aria-label="Search library"><div class="lib-list"></div></div><div class="lib-editor"></div>';
        const search=get('[type="search"]'), results=get(".lib-list");
        let current;
        function display(){
            const q=search.value.toLowerCase().trim();
            results.innerHTML=rows.map((row,i)=>[row.title,row.detail,row.haystack].join(" ").toLowerCase().includes(q)?
                '<button data-position="'+i+'" aria-current="'+(i===current)+'"><span>'+esc(row.title)+'</span><small>'+esc(row.detail)+'</small></button>':"").join("")||
                '<p>'+esc(q?"No matches.":empty)+'</p>';
        }
        function show(i){
            current=i;
            content.classList.remove("editing");
            dirty=false;
            message();
            for(const el of results.querySelectorAll("button"))el.setAttribute("aria-current",String(+el.dataset.position===i));
            editor().scrollTop=0;
            editor().innerHTML="";
            if(rows[i])draw(rows[i],i);
            else editor().textContent=empty;
        }
        content.onclick=e=>{
            if(!e.target.closest('[data-op="back"]')||!discard())return;
            const editing=content.classList.contains("editing");
            if(!editing)content.classList.remove("selected");
            show(current);
            if(editing&&content.classList.contains("selected"))get('[data-op="edit"]')?.focus();
            else (get('[aria-current=true]')||search).focus();
        };
        display();
        search.oninput=display;
        results.onclick=e=>{
            const el=e.target.closest("button");
            if(el&&discard()){
                content.classList.add("selected");
                show(+el.dataset.position);
                if(!results.clientHeight)get('[data-op="back"]')?.focus();
            }
        };
        if(rows.length)show(0);
        else editor().textContent=empty;
    }
    const bind=(name,fn)=>{get('[data-op="'+name+'"]').onclick=fn;};
    const edit=()=>{dirty=true;};
    function download(name,text,type){
        const link=document.createElement("a");
        link.download=name;
        link.href=URL.createObjectURL(new Blob([text],{type}));
        link.click();
        URL.revokeObjectURL(link.href);
    }
    function readMarkdown(file){
        return file.arrayBuffer().then(bytes=>new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes));
    }
    function skillEditor(markdown,i,resources){
        const existing=i!==undefined;
        content.classList.add("selected","editing");
        const row=data.methods[i];
        editor().innerHTML=btn("back","Back to Skills")+'<h3>'+(existing?"Edit Skill":"Install Skill")+'</h3>'+
            '<p>SKILL.md starts with YAML front matter containing name and description. Only these appear in discovery. Reading does not run scripts or install dependencies.</p>'+
            input("markdown","SKILL.md","",true)+
            '<small>'+esc(resources?plural(resources.length,"resource")+" in this folder":
                existing?"Attached resources will stay in place.":"No attached resources.")+'</small>'+
            '<div class="lib-actions">'+(existing?btn("replacePackage","Replace from folder"):"")+
            btn("save",existing?"Update Skill":"Install Skill","primary")+'</div>';
        const field=get('[name="markdown"]');
        field.value=markdown;
        field.rows=16;
        editor().oninput=edit;
        dirty=!existing||resources!==undefined;
        if(existing)bind("replacePackage",()=>{if(discard())selectFiles(true,i);});
        bind("save",()=>{
            const text=field.value===markdown.replace(/\r\n?/g,"\n")?markdown:field.value;
            const method={markdown:text,resources};
            save({action:existing?"edit":"install",position:existing?i+1:undefined,method},
                (existing?"Update "+row.path.join(" / "):"Install this Skill")+" across all projects? "+
                (existing&&resources?"This replaces the entire attached resource set. ":"")+"Review the source before sharing.");
        });
    }
    function selectFiles(folder,i){
        const picker=document.createElement("input");
        picker.type="file";
        if(folder)picker.webkitdirectory=true;
        else picker.accept=".md";
        picker.onchange=async()=>{
            if(!picker.files.length||!dialog.open||section!=="methods")return;
            const result=await run(async()=>{
                const files=Array.from(picker.files);
                const path=f=>f.webkitRelativePath.split("/").slice(1).join("/");
                const file=folder?files.find(f=>path(f)==="SKILL.md"):files[0];
                if(!file)throw Error("Choose a folder containing SKILL.md at its root.");
                const markdown=await readMarkdown(file),resources=[];
                if(folder)for(const f of files){
                    if(f===file)continue;
                    const name=path(f);
                    if(!/^(references|scripts|assets)\//.test(name))throw Error("Unsupported Skill path: "+name);
                    resources.push({path:name,text:await readMarkdown(f)});
                }
                return {markdown,resources};
            });
            if(result){message();skillEditor(result.markdown,i,result.resources);}
        };
        picker.click();
    }
    function showSkill({row,title},i){
        const files=["SKILL.md",...row.resources];
        editor().innerHTML=btn("back","Back to Skills")+'<h3>'+esc(title)+'</h3><p>'+esc(row.overview)+'</p>'+
            '<small>Skill ID · '+esc(row.id)+'</small><div class="lib-actions">'+btn("edit","Edit Skill")+
            btn("remove","Remove","bad")+'</div><h4>Files</h4>'+
            files.map((path,index)=>btn("resource"+index,path)).join("")+
            '<pre data-source></pre><div class="lib-actions">'+btn("download","Download SKILL.md")+'</div>'+
            (row.source_sha256?'<details><summary>Original sources</summary>'+
                [row,...(row.additional_sources||[])].map((source,n)=>btn("source"+n,source.provenance?.source||"Original SKILL.md")).join("")+'</details>':"");
        editor().oninput=null;
        const loadFile=async(path="SKILL.md",digest)=>{
            const result=await run(async()=>{
                const change={revision:data.revision,confirm:true,position:i+1,...(digest?
                    {action:"source",source_sha256:digest}:{action:"document",resource:path})};
                return (await api("library-control",{...read(),change})).result;
            });
            if(result){message();return result.markdown;}
        };
        files.forEach((path,n)=>bind("resource"+n,async()=>{
            const text=await loadFile(path);
            if(text===undefined)return;
            get("[data-source]").textContent=text;
            get('[data-op="download"]').textContent="Download "+path;
            bind("download",()=>download(path.split("/").at(-1),text,"text/plain;charset=utf-8"));
        }));
        bind("download",async()=>{
            const text=await loadFile();
            if(text!==undefined)download("SKILL.md",text,"text/markdown;charset=utf-8");
        });
        if(row.source_sha256)[row,...(row.additional_sources||[])].forEach((source,n)=>bind("source"+n,async()=>{
            const text=await loadFile("",source.source_sha256);
            if(text!==undefined)download("SKILL.md",text,"text/markdown;charset=utf-8");
        }));
        bind("edit",async()=>{
            const text=await loadFile();
            if(text!==undefined)skillEditor(text,i);
        });
        bind("remove",()=>save({action:"remove",position:i+1},
            "Remove "+title+" from all projects? Unreferenced sources and resources will be deleted. Separately registered tools remain available."));
    }
    function methods(){
        const actions='<div><small>'+plural(data.methods.length,"Skill")+' · Across projects</small>'+
            '<div>'+btn("create","New Skill")+btn("import","Import SKILL.md")+btn("folder","Import folder")+'</div>'+
            '<small>Folders support UTF-8 text in references/, scripts/ and assets/. Nothing runs during import.</small></div>';
        browser(data.methods.map(row=>({row,title:row.path.join(" / "),detail:row.overview,haystack:row.id})),
            showSkill,actions,"Install a Skill or import SKILL.md.");
        bind("create",()=>{if(discard())skillEditor("---\nname: \ndescription: \n---\n\n");});
        bind("import",()=>{if(discard())selectFiles(false);});
        bind("folder",()=>{if(discard())selectFiles(true);});
    }
    function command(row){
        const existing=!!row;
        editor().innerHTML='<h3>'+(existing?"Replace command":"Register command")+'</h3>'+
            '<p>Registration lets Hive call a program already installed on the server. Never include credentials. Existing arguments are private. Replacing a command requires a complete new prefix.</p>'+
            (existing?'<p>'+esc(row.scope+" / "+row.name)+'</p>':input("command","Tool name")+
                '<label>Scope<select name="scope"><option value="project">This project</option><option value="shared">All projects</option></select></label>')+
            input("description","Tool description",row?.description,true)+
            input("argv","Fixed arguments · JSON list starting with the executable","",true)+
            '<div class="lib-links"><label><input type="checkbox" name="files" '+(row?.workspace_files?"checked":"")+
            '>Returns workspace files</label><label><input type="checkbox" name="requires_args" '+
            (row?.requires_args?"checked":"")+'>Require additional arguments on every call</label></div>'+
            '<p>When checked, each call must supply additional arguments in argv after the fixed prefix. Otherwise the caller may omit argv.</p>'+
            btn("register",existing?"Replace command":"Register command","primary");
        editor().oninput=edit;
        editor().scrollTop=0;
        bind("register",()=>{
            let argv;
            try{argv=JSON.parse(val("argv"));}
            catch{message("Enter a JSON list of strings for the fixed prefix.",true);return;}
            const name=row?.name||val("command"), scope=row?.scope||val("scope");
            const command={scope,argv,description:val("description"),workspace_files:get('[name="files"]').checked,
                requires_args:get('[name="requires_args"]').checked};
            save({name,command,action:existing?"replace":"register"},
                "Make "+name+" callable in "+(scope==="shared"?"every project":pid)+"? Review the executable and arguments before granting access.");
        });
    }
    function tools(){
        const rows=data.tools.map(row=>({title:row.name,detail:row.description||row.scope,row,
            haystack:row.scope}));
        for(const name of data.disabled)rows.push({title:name,detail:"Excluded in project"});
        browser(rows,({title:name,row})=>{
            const enabled=!!row;
            const mayToggle=pid&&row?.scope!=="control";
            editor().innerHTML='<h3>'+esc(name)+'</h3>'+
                (enabled?'<p>'+esc(row.description)+'</p><p>'+esc([row.scope,...row.available_in].join(" · "))+'</p>'+
                (["project","shared"].includes(row.scope)?'<p>'+(row.requires_args?
                    "Additional arguments (argv) are required.":"Calls may omit argv.")+'</p>':"")+
                piece("Parameters","",row.params,"",false)+piece("Receipts","",row.returns||{},"",false):"<p>Excluded from this project.</p>")+
                (mayToggle?btn("toggle",enabled?"Exclude in project":"Enable in project",enabled?"bad":"primary"):"");
            if(mayToggle)bind("toggle",()=>save({action:enabled?"disable":"enable",name},
                (enabled?"Exclude ":"Enable ")+name+" in "+pid+"? This changes tool access for this project. Dependent tools may also change."));
            if(row&&data.commands&&["project","shared"].includes(row.scope)){
                editor().insertAdjacentHTML("beforeend",'<div class="lib-actions">'+btn("unregister","Remove command","bad")+
                    btn("replace","Replace command")+'</div>');
                bind("replace",()=>{if(discard()){dirty=false;command(row);}});
                bind("unregister",()=>save({name,action:"unregister",command:{scope:row.scope}},
                    "Remove "+name+" from "+(row.scope==="shared"?"every project":pid)+"? Its usage counters will be removed too."));
            }
        },data.commands?btn("new-command","Register command"):'<small>Command registration requires sign-in, exec and project_tool.</small>');
        if(data.commands)bind("new-command",()=>{if(discard()){dirty=false;command();}});
    }
    function prompts(){
        const readable=value=>value.replaceAll("_"," ").replaceAll("-"," ").replace(/^./,c=>c.toUpperCase());
        const rows=Object.entries(data.prompts).flatMap(([group,items])=>Object.entries(items).map(([name,text])=>
            ({title:readable(group)+" / "+readable(name),group,name,text,detail:text,haystack:group+" "+name})));
        rows.push({title:"Execution contract",detail:"Read only"});
        browser(rows,({title,group,name,text})=>{
            editor().innerHTML='<h3>'+esc(title)+'</h3>'+(group?
                '<p>Shared across all projects. Keep each $variable and its count. Use two dollar signs for a literal dollar sign.</p>'+
                '<details><summary>Template key</summary><code>'+esc(group+" / "+name)+'</code></details>'+
                input("fragment","Active template",text,true)+btn("template","Save template","primary"):
                piece("Execution policy","",data.execution,"",true));
            editor().oninput=edit;
            if(group)bind("template",()=>save({action:"template",name,group,text:val("fragment")},
                "Change shared prompt text for future runs in every project? This may affect decisions or recall. Copy the original before continuing."));
        });
    }
    function inventory(){
        return '<h3>Stored indexes</h3>'+(data.indexes.length?data.indexes.map(row=>
            '<div class="lib-index"><b>'+esc(row.collection==="checklists"?"Skills":row.collection)+'</b> '+esc(row.model)+
            '<br>'+esc(row.dimensions)+' dimensions · '+esc(row.vectors)+' cached vectors'+(row.collection==="memory"?
                ' · '+esc(row.passages)+' passages · cursor '+esc(row.cursor):"")+'</div>').join(""):
            '<p>No matching stored indexes.</p>');
    }
    function indexes(){
        const result=data.result;
        content.innerHTML='<div class="lib-editor">'+inventory()+
            '<h3>Sync and test retrieval</h3><p>Active model · '+esc(data.model||"Unavailable")+
            '. Embed missing documents and rank the current catalog against a query. The cache can contain older vectors. No weights change.</p>'+
            '<label>Collection<select name="collection"><option value="tools">Tools</option><option value="checklists">Skills</option></select></label>'+
            input("query","Test query")+btn("sync","Sync and search","primary")+
            (result.ranking?'<p>'+result.indexed+' newly indexed · '+result.reused+' reused</p>'+
                result.ranking.map(row=>'<div class="lib-index">'+esc(row.rank)+'. '+esc(row.label)+'<small>Cosine '+
                    esc(row.score)+'</small></div>').join(""):"")+'</div>';
        bind("sync",async()=>{
            const query=val("query"), name=val("collection");
            if(!query.trim()){message("Enter a test query.",true);return;}
            await save({action:"sync",name,query},"Send the query and missing "+name+" documents to the configured embedding service and update the cache?");
            if(get('[name="query"]')){
                get('[name="query"]').value=query;
                get('[name="collection"]').value=name;
            }
        });
    }
    function memory(){
        const options=state.tickets.filter(t=>t.project===pid).map(t=>
            '<option value="'+esc(t.id)+'" '+(t.id===ticket?"selected":"")+'>'+esc(t.id+" · "+t.title)+'</option>').join("");
        const selector='<label>Ticket<select name="bound"><option value="">Select a ticket</option>'+options+'</select></label>';
        browser(data.records.map(r=>({title:"Practice "+r.number+" · "+r.view+(r.part?" · "+r.part:"")+
            (r.offset!=null&&r.chars>r.limit?" · offset "+r.offset:""),detail:r.text,r})),({title,r})=>{
            const link=n=>'<button type="button" data-practice="'+n+'">Round '+n+'</button>';
            editor().innerHTML='<h3>'+esc(title)+'</h3>'+
                '<h4>Current memory</h4><div class="lib-record">'+esc(r.text)+'</div>'+
                '<h4>Source</h4>'+link(r.number)+
                '<h4>Shown to the model</h4><div class="lib-appearances">'+(r.shown_in?.length?r.shown_in.map(link).join(" "):"No confirmed appearances.")+'</div>'+
                '<p>These requests included this record and received a response. Open a round to see the exact wording used at the time.</p>'+
                '<details><summary>Source and storage details</summary><p>'+esc([r.origin,r.operation,r.status,r.part,
                    r.offset!=null&&r.chars!=null?"offset "+r.offset+" of "+r.chars+" characters":""].filter(Boolean).join(" · "))+
                '</p>'+inventory()+'</details>';
            for(const button of editor().querySelectorAll("[data-practice]"))button.onclick=handle(async()=>{
                const number=Number(button.dataset.practice);
                dialog.close();
                closeMobileDrawer();
                if(state.id!==ticket||state.page)await openTicket(ticket);
                if(state.id===ticket)await inspect(number);
            });
        },selector,ticket?"No completed Memory records.":"Select a ticket in this project to view its Memory.");
        get('[name="bound"]').onchange=()=>{
            ticket=val("bound")||undefined;
            load();
        };
    }
    await load();
};
