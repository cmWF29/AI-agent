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
        message("Loading "+sections[section]+"…");
        content.classList.remove("editing","selected");
        content.dataset.section=section;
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
    const sourceFields={source:"Source",version:"Version",adaptation:"Adaptation",license_url:"License URL",license:"License"};
    const stepFields=["id","step","parent","receive"];
    function orderedSteps(tree){
        const children=new Map(),seen=new Set([""]),ordered=[];
        for(const row of tree){
            if(!row.id||seen.has(row.id))throw Error("Check the imported step identifiers. Each must be unique.");
            seen.add(row.id);
            const key=row.parent??"";
            if(!children.has(key))children.set(key,[]);
            children.get(key).push(row);
        }
        const stack=[...(children.get("")||[])].reverse();
        const positions=new Map([["",1]]);
        while(stack.length){
            const row=stack.pop();
            const missing=(row.receive||[]).find(ref=>!positions.has(ref));
            if(missing!==undefined)throw Error("An input requires an earlier result. Change the input selection first.");
            positions.set(row.id,positions.size+1);
            ordered.push(row);
            stack.push(...(children.get(row.id)||[]).slice().reverse());
        }
        if(ordered.length!==tree.length)throw Error("Each step needs a reachable parent. Move its children first.");
        return {ordered,positions};
    }
    function step(row,i,tree){
        const parent=row.parent??"",previous=[{id:""},...tree.slice(0,i)];
        const options=previous.map(({id},at)=>'<option value="'+esc(id)+'" '+(parent===id?'selected':'')+'>Step '+(at+1)+'</option>').join("");
        const receive=row.receive||[];
        const prior=[...receive,...previous.map(r=>r.id).filter(id=>!receive.includes(id))];
        const siblings=tree.filter(r=>(r.parent??"")===parent);
        return '<fieldset data-id="'+esc(row.id)+'"><legend>Step '+(i+1+1)+'</legend>'+input("instruction","Instruction",row.step,true)+
            '<label>Parent step<select name="parent">'+options+'</select></label><b>Include results from</b><div class="lib-links">'+
            prior.map(id=>'<label><input name="receive" type="checkbox" value="'+esc(id)+'" '+(receive.includes(id)?"checked":"")+
                '>Step '+(previous.findIndex(r=>r.id===id)+1)+'</label>').join("")+'</div>'+
            (siblings[0]===row?"":btn("earlier","Move up"))+(siblings.at(-1)===row?"":btn("later","Move down"))+
            btn("drop","Delete step","bad")+'</fieldset>';
    }
    function readSteps(){
        return Array.from(editor().querySelectorAll("fieldset"),el=>({
            id:el.dataset.id,parent:val("parent",el),step:val("instruction",el),
            receive:Array.from(el.querySelectorAll('[name="receive"]:checked'),box=>box.value)
        }));
    }
    function previewMethod({row,title},i){
        const {ordered,positions}=orderedSteps(row.tree||[]);
        const provenance=Object.entries(row.provenance||{}).filter(([,value])=>value);
        const links=row.tools||[];
        editor().oninput=null;
        editor().innerHTML='<div class="lib-toolbar">'+btn("back","Back to Skills","lib-return")+btn("edit","Edit Checklist","quiet")+'</div>'+
            '<h3>'+esc(title)+'</h3><p class="lib-scope">Shared across projects · '+plural(ordered.length+1,"step")+'</p>'+
            '<h4>When it applies</h4><div class="lib-record">'+esc(row.overview)+'</div>'+
            '<h4>Linked tools in this project</h4><div class="lib-tools">'+(links.map(name=>'<span>'+esc(name)+
                (data.tools.some(t=>t.name===name)?"":" · unavailable")+'</span>').join("")||"None linked")+'</div>'+
            '<h4>Checklist</h4><ol class="lib-plan"><li>'+esc(row.step)+'</li>'+ordered.map(r=>'<li>'+esc(r.step)+
                '<small>Parent · Step '+positions.get(r.parent??"")+(r.receive?.length?' · Uses '+r.receive.map(id=>"step "+positions.get(id)).join(", "):"")+
                '</small></li>').join("")+'</ol>'+
            (provenance.length?'<details><summary>Source and license</summary>'+provenance.map(([field,value])=>
                '<p><b>'+esc(sourceFields[field]||field)+'</b> '+esc(value)+'</p>').join("")+'</details>':"");
        bind("edit",()=>method(row,i));
    }
    function method(row={},i,preview){
        const existing=i!==undefined, source=row.provenance||{}, links=row.tools||[];
        const eligible=data.tools.map(t=>t.name);
        const names=[...new Set([...links,...eligible])];
        let active=orderedSteps(row.tree||[]).ordered;
        content.classList.add("editing");
        editor().scrollTop=0;
        editor().innerHTML=btn("back",existing?"Back to Checklist":"Back to Skills")+'<h3>'+(existing?"Edit Checklist":"Install a Skill")+'</h3>'+
            (preview?'<details open><summary>Prerequisites · unverified</summary><ul>'+
                preview.prerequisites.map(s=>'<li>'+esc(s)+'</li>').join("")+'</ul>'+
                '<p>No commands ran. Check dependencies in a project ticket before relying on this method.</p></details>'+
                '<details><summary>Original SKILL.md</summary><pre>'+esc(preview.markdown)+'</pre></details>'+
                btn("revise","Review source"):"")+
            '<p>The path and situation help Hive recall an optional Note. Running the Checklist is a separate decision.</p>'+
            input("path","Path · separate levels with spaced slashes",(row.path||[]).join(" / "))+
            input("overview","When it applies · one line",row.overview)+input("root","Step 1",row.step,true)+
            '<details><summary>Linked tools · '+links.length+'</summary><div class="lib-links tool-links">'+names.map(name=>'<label><input type="checkbox" value="'+esc(name)+'" '+
                (links.includes(name)?"checked":"")+'>'+esc(name)+(eligible.includes(name)?"":" (unavailable)")+'</label>').join("")+'</div></details>'+
            '<h3>Next steps</h3><p>Each step runs before its children. Choose which earlier results to include.</p>'+
            '<div class="lib-steps">'+active.map(step).join("")+'</div>'+btn("add","Add step")+
            '<details '+(existing&&!source.source?"":"open")+'><summary>Source and license</summary>'+
            Object.entries(sourceFields).map(([key,label])=>input(key,label,source[key],key==="license")).join("")+'</details>'+
            '<div class="lib-actions">'+(existing?btn("remove","Remove","bad")+btn("export","Export JSON"):"")+
            btn("save",existing?"Save Checklist":"Install Checklist","primary")+'</div>';
        editor().oninput=edit;
        if(preview)bind("revise",()=>{if(discard())sourceEditor(preview.markdown,source.source);});
        const steps=get(".lib-steps");
        function update(tree,id){
            try{
                active=orderedSteps(tree).ordered;
                message();
                edit();
            }catch(error){
                message(error.message,true);
                return false;
            }
            steps.innerHTML=active.map(step).join("");
            const row=[...steps.children].find(el=>el.dataset.id===id);
            (row?.querySelector("textarea")||get('[data-op="add"]')).focus({preventScroll:true});
            (row||get('[data-op="add"]')).scrollIntoView({block:"nearest"});
            return true;
        }
        bind("add",()=>{
            const tree=readSteps();
            let next=tree.length+1;
            while(tree.some(item=>item.id==="step-"+next))next++;
            const id="step-"+next;
            update([...tree,{id,step:"",parent:""}],id);
        });
        steps.onchange=e=>{
            if(e.target.name!=="parent")return;
            const id=e.target.closest("fieldset").dataset.id;
            if(!update(readSteps(),id))e.target.value=active.find(item=>item.id===id).parent||"";
        };
        steps.onclick=e=>{
            const op=e.target.dataset.op;
            if(!op)return;
            const id=e.target.closest("fieldset").dataset.id;
            const tree=readSteps(),current=tree.find(item=>item.id===id);
            if(op==="drop")return update(tree.filter(item=>item!==current),id);
            const siblings=tree.filter(item=>item.parent===current.parent);
            const other=siblings[siblings.indexOf(current)+(op==="earlier"?-1:1)];
            if(!other)return;
            const a=tree.indexOf(current),b=tree.indexOf(other);
            [tree[a],tree[b]]=[tree[b],tree[a]];
            update(tree,id);
        };
        get(".tool-links").onchange=e=>{
            e.currentTarget.previousElementSibling.textContent="Linked tools · "+e.currentTarget.querySelectorAll(":checked").length;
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
            const tree=readSteps();
            const method={path:parts(val("path")),overview:val("overview"),step:val("root"),tree,
                tools:Array.from(dialog.querySelectorAll(".tool-links :checked"),el=>el.value),
                provenance:Object.fromEntries(Object.keys(sourceFields).map(k=>[k,val(k)]).filter(([,v])=>v))};
            save({action:existing?"edit":"install",position:existing?i+1:undefined,method},
                "Share this method across all projects? Review every instruction and tool link. Remove secrets and private ticket data. No step runs during installation.");
        });
    }
    function sourceEditor(markdown="",origin="SKILL.md"){
        get("[aria-current=true]")?.removeAttribute("aria-current");
        message();
        dirty=!!markdown;
        content.classList.add("editing");
        editor().innerHTML=btn("back","Back to Skills")+'<h3>Adapt a Skill</h3><p>Review the source before sending it to the local model. Remove private data. Only the proposed method is shared if you install it.</p>'+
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
            previewMethod,actions,"Start a Checklist or import a reviewed method JSON file.");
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
        const rows=data.tools.map(row=>({title:row.name,detail:row.description||row.scope,row,
            haystack:row.scope+" "+paths(row.paths)}));
        for(const name of data.disabled)rows.push({title:name,detail:"Excluded in project"});
        browser(rows,({title:name,row})=>{
            const enabled=!!row;
            const mayToggle=pid&&row?.scope!=="control";
            editor().innerHTML='<h3>'+esc(name)+'</h3>'+
                (enabled?'<p>'+esc(row.description)+'</p><p>'+esc(row.scope)+(row.read?" · Available in read mode":" · Full tool access")+'</p>'+
                piece("Parameters","",row.params,"",false)+piece("Receipts","",row.returns||{},"",false)+
                (row.stale?'<p class="bad">The contract changed. Check these paths before rebinding them.</p>':"")+
                '<details><summary>Manage recall labels</summary>'+
                input("labels","One path per line, levels separated by spaced slashes",paths(row.paths),true)+
                btn("labels","Save labels","primary")+'</details>':"<p>Excluded from this project.</p>")+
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
            const link=n=>'<button type="button" data-practice="'+n+'">Round '+n+'</button>';
            editor().innerHTML='<h3>'+esc(title)+'</h3>'+
                '<h4>Current memory</h4><div class="lib-record">'+esc(r.text)+'</div>'+
                '<h4>Source</h4>'+link(r.number)+
                '<h4>Shown to the model</h4><div class="lib-appearances">'+(r.shown_in?.length?r.shown_in.map(link).join(" "):"No confirmed appearances.")+'</div>'+
                '<p>These requests included this record and received a response. Open a round to see the exact wording used at the time.</p>'+
                '<details><summary>Storage and summary details</summary><p>'+esc([r.origin,r.operation,r.status,r.summary_profile,r.summarized_at].filter(Boolean).join(" · "))+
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
