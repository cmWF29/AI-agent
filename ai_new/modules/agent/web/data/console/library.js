"use strict";

window.openLibrary=async function(){
    const dialog=document.createElement("dialog"), pid=project()||undefined;
    dialog.id="catalog";
    dialog.setAttribute("aria-labelledby","catalog-title");
    const sections={methods:"Skills & Notes",tools:"Tools",indexes:"Indexes",memory:"Memory",prompts:"Prompts"};
    dialog.innerHTML='<div class="lib-head"><h1 id="catalog-title">Library</h1><small>'+esc(currentProject()?.name||"Shared")+
        '</small><button data-reload>Reload</button><button data-close aria-label="Close library">'+icon("close")+'</button></div>'+
        '<div class="lib-tabs">'+Object.entries(sections).map(([id,label])=>'<button data-tab="'+id+'">'+label+'</button>').join("")+
        '</div><div class="lib-status" role="status"></div><div class="lib-content"></div>';
    document.body.append(dialog);
    const get=selector=>dialog.querySelector(selector), content=get(".lib-content"), status=get(".lib-status");
    const navigation=dialog.querySelectorAll("[data-tab], [data-reload], [data-close]");
    let section="methods", data, latestRead, dirty=false, busy=false, ticket=state.id||undefined;
    const list=s=>s.split("\n").map(v=>v.trim()).filter(Boolean);
    const parts=s=>s.split(" / ").map(v=>v.trim()).filter(Boolean);
    const paths=a=>a.map(path=>path.join(" / ")).join("\n");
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
    }
    async function load(saved=false){
        const request=read();
        latestRead=request;
        const current=()=>dialog.open&&latestRead===request;
        dirty=false;
        message("Working…");
        for(const el of dialog.querySelectorAll("[data-tab]"))el.setAttribute("aria-pressed",String(el.dataset.tab===section));
        content.replaceChildren();
        content.classList.toggle("single",section==="indexes");
        try{
            const result=section==="memory"&&!ticket?{records:[],indexes:[]}:await api("library-control",request);
            if(!current())return;
            data=result;
            message();
            render();
            if(saved)message("Saved. The library now shows the current revision.");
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
            }else return true;
        });
        if(refresh)await load(true);
    }
    function browser(rows,draw,actions="",empty="No items."){
        content.innerHTML='<div class="lib-browse">'+actions+'<input type="search" placeholder="Find in '+esc(sections[section])+
            '" aria-label="Search library"><div class="lib-list"></div></div><div class="lib-editor"></div>';
        const search=get('[type="search"]'), results=get(".lib-list");
        function display(){
            const q=search.value.toLowerCase().trim();
            results.innerHTML=rows.map((row,i)=>[row.title,row.detail,row.haystack].join(" ").toLowerCase().includes(q)?
                '<button data-position="'+i+'"><span>'+esc(row.title)+'</span><small>'+esc(row.detail)+'</small></button>':"").join("")||
                '<p>'+esc(q?"No matches.":empty)+'</p>';
        }
        function show(i){
            dirty=false;
            message();
            for(const el of results.querySelectorAll("button"))el.setAttribute("aria-current",String(+el.dataset.position===i));
            editor().scrollTop=0;
            editor().innerHTML="";
            draw(rows[i],i);
        }
        display();
        search.oninput=display;
        results.onclick=e=>{
            const el=e.target.closest("button");
            if(el&&discard())show(+el.dataset.position);
        };
        if(rows.length)show(0);
        else editor().textContent=empty;
    }
    const bind=(name,fn)=>{get('[data-op="'+name+'"]').onclick=fn;};
    const edit=()=>{dirty=true;};
    const sourceFields={source:"Source",version:"Version",adaptation:"Adaptation",license_url:"License URL",license:"License"};
    const stepFields=["id","step","parent","receive"];
    function step(row){
        return '<fieldset><div class="lib-fields">'+input("id","Step ID",row.id)+input("parent","Parent ID",row.parent)+
            input("receive","Receive IDs",JSON.stringify(row.receive||[]))+'</div>'+input("instruction","Instruction",row.step,true)+
            btn("earlier","Move up")+btn("later","Move down")+btn("drop","Delete step","bad")+'</fieldset>';
    }
    function method(row={},i,preview){
        const existing=i!==undefined, source=row.provenance||{}, links=row.tools||[];
        const eligible=data.tools.map(t=>t.name);
        const names=[...new Set([...links,...eligible])];
        editor().innerHTML='<h3>'+(existing?"Edit Checklist":"Install a Skill")+'</h3>'+
            (preview?'<details open><summary>Prerequisites · unverified</summary><ul>'+
                preview.prerequisites.map(s=>'<li>'+esc(s)+'</li>').join("")+'</ul>'+
                '<p>No commands ran. Check dependencies in a project ticket before relying on this method.</p></details>'+
                '<details><summary>Original SKILL.md</summary><pre>'+esc(preview.markdown)+'</pre></details>'+
                btn("revise","Review source"):"")+
            '<p>The path and situation help Hive recall an optional Note. Running the Checklist is a separate decision.</p>'+
            input("path","Path · separate levels with spaced slashes",(row.path||[]).join(" / "))+
            input("overview","When it applies · one line",row.overview)+input("root","First step",row.step,true)+
            '<div class="lib-links"><b>Linked tools</b>'+names.map(name=>'<label><input type="checkbox" value="'+esc(name)+'" '+
                (links.includes(name)?"checked":"")+'>'+esc(name)+(eligible.includes(name)?"":" (unavailable)")+'</label>').join("")+'</div>'+
            '<h3>Next steps</h3><p>Leave Parent ID blank for a child of the first step. Receive IDs is a JSON list of earlier steps. Use [""] for the first result.</p>'+
            '<div class="lib-steps">'+(row.tree||[]).map(step).join("")+'</div>'+btn("add","Add step")+
            '<details '+(existing&&!source.source?"":"open")+'><summary>Source and license</summary>'+
            Object.entries(sourceFields).map(([key,label])=>input(key,label,source[key],key==="license")).join("")+'</details>'+
            '<div class="lib-actions">'+(existing?btn("remove","Remove","bad")+btn("export","Export JSON"):"")+
            btn("save",existing?"Save Checklist":"Install Checklist","primary")+'</div>';
        editor().oninput=edit;
        if(preview)bind("revise",()=>{if(discard())sourceEditor(preview.markdown,source.source);});
        bind("add",()=>{
            get(".lib-steps").insertAdjacentHTML("beforeend",step({}));
            get("fieldset:last-child input").focus();
            edit();
        });
        get(".lib-steps").onclick=e=>{
            const el=e.target.closest("fieldset");
            if(!el)return;
            switch(e.target.dataset.op){
                case "drop": el.remove();break;
                case "earlier": el.previousElementSibling?.before(el);break;
                case "later": el.nextElementSibling?.after(el);break;
                default:return;
            }
            edit();
        };
        if(existing){
            bind("remove",()=>save({action:"remove",position:i+1},"Remove this shared Checklist from every project? Export it first if you need a copy."));
            bind("export",()=>{
                const link=document.createElement("a");
                link.href=URL.createObjectURL(new Blob([JSON.stringify({row},null,2)],{type:"application/json"}));
                link.download="checklist.json";link.click();URL.revokeObjectURL(link.href);
            });
        }
        bind("save",()=>{
            let tree;
            try{
                tree=Array.from(dialog.querySelectorAll("fieldset"),el=>({id:val("id",el),parent:val("parent",el),
                    step:val("instruction",el),receive:JSON.parse(val("receive",el)||"[]")}));
            }catch{message('Use a JSON list for Receive IDs, such as ["voice"].',true);return;}
            const method={path:parts(val("path")),overview:val("overview"),step:val("root"),tree,
                tools:Array.from(dialog.querySelectorAll(".lib-links :checked"),el=>el.value),
                provenance:Object.fromEntries(Object.keys(sourceFields).map(k=>[k,val(k)]).filter(([,v])=>v))};
            save({action:existing?"edit":"install",position:existing?i+1:undefined,method},
                "Share this method across all projects? Review every instruction and tool link. Remove secrets and private ticket data. No step runs during installation.");
        });
    }
    function sourceEditor(markdown="",origin="SKILL.md"){
        get("[aria-current=true]")?.removeAttribute("aria-current");
        message();
        dirty=!!markdown;
        editor().innerHTML='<h3>Adapt a Skill</h3><p>Review the source before sending it to the local model. Remove private data. Only the proposed method is shared if you install it.</p>'+
            input("origin","Source path or URL",origin)+input("markdown","SKILL.md",markdown,true)+
            btn("adapt","Preview with local model","primary");
        editor().scrollTop=0;
        editor().oninput=edit;
        bind("adapt",()=>run(async()=>{
            const text=val("markdown"), source=val("origin").trim();
            if(!source||!text.trim())throw Error("Provide the source and Markdown.");
            message("Preparing a local draft…");
            const change={action:"adapt",revision:data.revision,confirm:true,text};
            const {result}=await api("library-control",{...read(),change});
            method({...result.proposal,provenance:{source}},undefined,{markdown:text,prerequisites:result.prerequisites});
            editor().scrollTop=0;
            dirty=true;
            message("Draft only. Review the source, prerequisites, steps and links before installing.");
        }));
    }
    function methods(){
        const actions='<div>'+btn("source","Paste SKILL.md")+btn("import","Import file")+btn("create","New Checklist")+
            '<input hidden type="file" accept=".md,text/markdown,.json,application/json"></div>';
        browser(data.methods.map(row=>({row,title:row.path.join(" / "),detail:row.overview,haystack:JSON.stringify(row)})),
            ({row},i)=>method(row,i),actions,"Start a Checklist or import a reviewed method JSON file.");
        const start=row=>{
            get("[aria-current=true]")?.removeAttribute("aria-current");
            method(row);
            editor().scrollTop=0;
            dirty=true;
        };
        bind("create",()=>{if(discard()){message();start({});}});
        bind("source",()=>{if(discard())sourceEditor();});
        const file=get('[type="file"]');
        bind("import",()=>{
            if(!discard())return;
            message("Choose SKILL.md or a reviewed Checklist JSON file.");
            file.value="";
            file.click();
        });
        file.onchange=()=>run(async()=>{
            const chosen=file.files[0], text=await chosen.text();
            if(/\.md$/i.test(chosen.name))return sourceEditor(text,chosen.name);
            const doc=JSON.parse(text), row=doc?.row||doc;
            const keys=["path","step","overview","tree","tools","provenance","ticket"];
            const strings=a=>Array.isArray(a)&&a.every(x=>typeof x==="string");
            if(!row||!strings(row.path)||!strings(row.tools??[])||typeof row.step!=="string"||typeof row.overview!=="string"||
                !Array.isArray(row.tree)||row.ticket!=null||Object.keys(row).some(k=>!keys.includes(k))||
                row.tree.some(node=>!node||Object.keys(node).some(k=>!stepFields.includes(k))||typeof node.id!=="string"||
                    typeof node.step!=="string"||typeof (node.parent??"")!=="string"||!strings(node.receive??[]))||
                Object.entries(row.provenance||{}).some(([k,v])=>!Object.hasOwn(sourceFields,k)||typeof v!=="string"))
                throw Error("Choose a structured Checklist JSON file with steps and no private ticket binding.");
            start(row);
            message("Review the imported steps, linked tools and source before installing.");
        });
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
            '>Returns workspace files</label></div>'+btn("register",existing?"Replace command":"Register command","primary");
        editor().oninput=edit;
        editor().scrollTop=0;
        bind("register",()=>{
            let argv;
            try{argv=JSON.parse(val("argv"));}
            catch{message("Enter a JSON list of strings for the fixed prefix.",true);return;}
            const name=row?.name||val("command"), scope=row?.scope||val("scope");
            const command={scope,argv,description:val("description"),workspace_files:get('[name="files"]').checked};
            save({name,command,action:existing?"replace":"register"},
                "Make "+name+" callable in "+(scope==="shared"?"every project":pid)+"? Review the executable and arguments before granting access.");
        });
    }
    function tools(){
        const rows=data.tools.map(row=>({title:row.name,detail:row.scope+(row.stale?" · stale labels":""),row,
            haystack:row.description+" "+paths(row.paths)}));
        for(const name of data.disabled)rows.push({title:name,detail:"Excluded in project"});
        browser(rows,({title:name,row})=>{
            const enabled=!!row;
            const mayToggle=pid&&row?.scope!=="control";
            editor().innerHTML='<h3>'+esc(name)+'</h3>'+
                (enabled?'<p>'+esc(row.description)+'</p><p>'+esc(row.scope)+(row.read?" · Available in read mode":" · Full tool access")+'</p>'+
                piece("Parameters","",row.params,"",false)+piece("Receipts","",row.returns||{},"",false)+
                (row.stale?'<p class="bad">The contract changed. Check these paths before rebinding them.</p>':"")+
                input("labels","Recall labels · one path per line, levels separated by spaced slashes",paths(row.paths),true)+
                btn("labels","Save labels","primary"):"<p>Excluded from this project.</p>")+
                (mayToggle?btn("toggle",enabled?"Exclude in project":"Enable in project",enabled?"bad":"primary"):"");
            editor().oninput=edit;
            if(enabled)bind("labels",()=>save({action:"labels",name,paths:list(val("labels")).map(parts)},
                "Update "+(row.scope==="project"?"project":"shared")+" recall labels for "+name+"? Blank input removes the labels."));
            if(mayToggle)bind("toggle",()=>save({action:enabled?"disable":"enable",name},
                (enabled?"Exclude ":"Enable ")+name+" in "+pid+"? This changes tool access for this project. Dependent tools may also change."));
            if(row&&data.commands&&["project","shared"].includes(row.scope)){
                editor().insertAdjacentHTML("beforeend",'<div class="lib-actions">'+btn("unregister","Remove command","bad")+
                    btn("replace","Replace command")+'</div>');
                bind("replace",()=>{if(discard()){dirty=false;command(row);}});
                bind("unregister",()=>save({name,action:"unregister",command:{scope:row.scope}},
                    "Remove "+name+" from "+(row.scope==="shared"?"every project":pid)+"? Its labels and activity will be removed too."));
            }
        },data.commands?btn("new-command","Register command"):'<small>Command registration requires sign-in, exec and project_tool.</small>');
        if(data.commands)bind("new-command",()=>{if(discard()){dirty=false;command();}});
    }
    function prompts(){
        const rows=Object.entries(data.prompts).flatMap(([group,items])=>Object.entries(items).map(([name,text])=>
            ({title:group+" / "+name,group,name,text,detail:text})));
        rows.push({title:"Execution contract",detail:"Read only"});
        browser(rows,({title,group,name,text})=>{
            editor().innerHTML='<h3>'+esc(title)+'</h3>'+(group?
                '<p>Keep each $variable and its count. Use two dollar signs for a literal dollar sign.</p>'+
                input("fragment","Active template",text,true)+btn("template","Save template","primary"):
                piece("Execution policy","",data.execution,"",true));
            editor().oninput=edit;
            if(group)bind("template",()=>save({action:"template",name,group,text:val("fragment")},
                "Change shared prompt text for future runs in every project? This may affect decisions, recall or summaries. Copy the original before continuing."));
        });
    }
    function inventory(){
        return '<h3>Stored indexes</h3>'+(data.indexes.length?data.indexes.map(row=>
            '<div class="lib-index"><b>'+esc(row.collection)+'</b> '+esc(row.model)+
            '<br>'+esc(row.dimensions)+' dimensions · '+esc(row.vectors)+' cached vectors'+(row.collection==="memory"?
                ' · '+esc(row.passages)+' passages · cursor '+esc(row.cursor):"")+'</div>').join(""):
            '<p>No matching stored indexes.</p>');
    }
    function indexes(){
        const result=data.result;
        content.innerHTML='<div class="lib-editor">'+inventory()+
            '<h3>Sync and test retrieval</h3><p>Active model · '+esc(data.model||"Unavailable")+
            '. Embed missing documents and rank the current catalog against a query. The cache can contain older vectors. No weights change.</p>'+
            '<label>Collection<select name="collection"><option value="tools">Tools</option><option value="checklists">Checklists</option></select></label>'+
            input("query","Test query")+btn("sync","Sync and search","primary")+
            (result.ranking?'<p>'+result.indexed+' newly indexed · '+result.reused+' reused</p>'+
                result.ranking.map(row=>'<div class="lib-index">'+esc(row.rank)+'. '+esc(row.label)+'<small>Cosine '+esc(row.score)+'</small></div>').join(""):"")+'</div>';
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
        browser(data.records.map(r=>({title:"Practice "+r.number+" · "+r.view,detail:r.text,r})),({title,r})=>{
            editor().innerHTML='<h3>'+esc(title)+'</h3><p>'+esc([r.origin,r.operation,r.status,r.summary_profile,r.summarized_at].filter(Boolean).join(" · "))+'</p>'+
                '<div class="lib-record">'+esc(r.text)+'</div><p>Current digest reconstructed from this ticket’s Archive and matching saved summaries. Check Diagnostics for actual recall in a round.</p>'+
                inventory();
        },selector,ticket?"No completed Memory records.":"Select a ticket in this project to view its Memory.");
        get('[name="bound"]').onchange=()=>{
            ticket=val("bound")||undefined;
            load();
        };
    }
    await load();
};
