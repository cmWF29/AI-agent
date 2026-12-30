"use strict";

window.openLibrary=async function(){
    const dialog=document.createElement("dialog"), pid=project()||undefined;
    dialog.id="catalog";
    dialog.setAttribute("aria-labelledby","catalog-title");
    const sections={methods:"Skills & Notes",tools:"Tools",knowledge:"Knowledge",indexes:"Indexes",memory:"Memory",prompts:"Prompts"};
    dialog.innerHTML='<div class="lib-head"><h1 id="catalog-title">Library</h1><small>'+esc(currentProject()?.name||"Shared")+
        '</small><button data-reload>Reload</button><button data-close aria-label="Close library">'+icon("close")+'</button></div>'+
        '<div class="lib-tabs">'+Object.entries(sections).map(([id,label])=>'<button data-tab="'+id+'">'+label+'</button>').join("")+
        '</div><div class="lib-status" role="status"></div><div class="lib-content"></div>';
    document.body.append(dialog);
    const get=selector=>dialog.querySelector(selector), content=get(".lib-content"), status=get(".lib-status");
    const navigation=dialog.querySelectorAll("[data-tab], [data-reload], [data-close]");
    let section="methods", data, latestRead, dirty=false, busy=false, ticket=state.id||undefined;
    const list=s=>s.split("\n").map(v=>v.trim()).filter(Boolean);
    const parts=s=>s.split(" / ").map(v=>v.trim().replace(/\\([\\\/nr])/g,(_,c)=>c==="n"?"\n":c==="r"?"\r":c));
    const pathText=path=>path.map(s=>s.replaceAll("\\","\\\\").replaceAll("/","\\/")
        .replaceAll("\n","\\n").replaceAll("\r","\\r")).join(" / ");
    const paths=a=>a.map(pathText).join("\n");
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
                const count=saved.count===undefined?"":plural(saved.count,"Checklist")+" updated. ";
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
    const sourceFields={source:"Source",version:"Version",adaptation:"Adaptation",license_url:"License URL",license:"License"};
    const stepFields=["id","focus","step","parent","receive"];
    const focusField=row=>input("focus","Question shown and assigned · required",row.focus);
    const stepText=row=>'<strong>'+esc(row.focus||"Missing question · edit before running")+'</strong>'+
        '<br>Optional guidance · '+esc(row.step);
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
        return '<fieldset data-id="'+esc(row.id)+'"><legend>Step '+(i+1+1)+'</legend>'+focusField(row)+
            input("instruction","Guidance for readers · required",row.step,true)+
            '<label>Parent step<select name="parent">'+options+'</select></label><b>Include results from</b><div class="lib-links">'+
            prior.map(id=>'<label><input name="receive" type="checkbox" value="'+esc(id)+'" '+(receive.includes(id)?"checked":"")+
                '>Step '+(previous.findIndex(r=>r.id===id)+1)+'</label>').join("")+'</div>'+
            (siblings[0]===row?"":btn("earlier","Move up"))+(siblings.at(-1)===row?"":btn("later","Move down"))+
            btn("drop","Delete step","bad")+'</fieldset>';
    }
    function readSteps(){
        return Array.from(editor().querySelectorAll("fieldset"),el=>({
            id:el.dataset.id,parent:val("parent",el),focus:val("focus",el),step:val("instruction",el),
            receive:Array.from(el.querySelectorAll('[name="receive"]:checked'),box=>box.value)
        }));
    }
    function matchingTools(path){
        const route=data.routes.find(r=>r.path.length===path.length&&r.path.every((v,i)=>v===path[i]));
        if(!route)return "No tools share this path.";
        return [...route.available.map(name=>'<span>'+esc(name)+'</span>'),
            ...route.unavailable.map(name=>'<span>'+esc(name)+' · unavailable</span>')].join("");
    }
    function download(name,text,type){
        const link=document.createElement("a");
        link.download=name;
        link.href=URL.createObjectURL(new Blob([text],{type}));
        link.click();
        URL.revokeObjectURL(link.href);
    }
    async function readOriginals(i,row,button,sources,show){
        const current=()=>dialog.open&&!busy&&button.isConnected&&data.methods?.[i]===row;
        button.disabled=true;
        message("Loading original Markdown…");
        try{
            const originals=[];
            for(const source of sources){
                const change={action:"source",position:i+1,revision:data.revision,confirm:true,source_sha256:source.source_sha256};
                const {result}=await api("library-control",{...read(),change});
                if(!current())return;
                if(result.sha256!==source.source_sha256||typeof result.markdown!=="string")
                    throw Error("This source changed. Reload the Library and try again.");
                originals.push({provenance:source.provenance,markdown:result.markdown});
            }
            message();
            show(originals);
        }catch(error){
            if(current())message(error.message,true);
        }finally{button.disabled=false;}
    }
    function readMarkdown(file){
        return file.arrayBuffer().then(bytes=>new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes));
    }
    function exportMethod(i,row,button){
        const {source_sha256,additional_sources=[],...method}=row;
        const sources=source_sha256?[row,...additional_sources]:additional_sources;
        readOriginals(i,row,button,sources,originals=>{
            if(source_sha256)method.markdown=originals.shift().markdown;
            if(originals.length)method.additional_sources=originals;
            download("checklist.json",JSON.stringify({row:method},null,2),"application/json");
        });
    }
    function sourceInfo(source){
        const fields=Object.entries(source.provenance||{}).filter(([name,value])=>Object.hasOwn(sourceFields,name)&&value);
        return fields.length?'<details><summary>Source and license</summary>'+fields.map(([name,value])=>
            '<p><b>'+esc(sourceFields[name])+'</b> '+esc(value)+'</p>').join("")+'</details>':"";
    }
    function extraOriginals(row){
        return (row.additional_sources||[]).map(source=>'<details><summary>'+esc(source.provenance.source)+'</summary>'+
            sourceInfo(source)+(source.markdown!==undefined?'<pre>'+esc(source.markdown)+'</pre>':"")+'</details>').join("");
    }
    function shareSource(){
        return '<div class="lib-links"><label><input type="checkbox" name="share-source">'+
            'Create a distinct Checklist even if another Checklist uses this exact original.</label></div>';
    }
    function plan(row){
        const {ordered,positions}=orderedSteps(row.tree||[]);
        return '<ol class="lib-plan"><li>'+stepText(row)+'</li>'+ordered.map(r=>'<li>'+stepText(r)+
            '<small>Parent · Step '+positions.get(r.parent??"")+(r.receive?.length?' · Uses '+r.receive.map(id=>"step "+positions.get(id)).join(", "):"")+
            '</small></li>').join("")+'</ol>';
    }
    function previewMethod({row,title},i){
        const sources=[row,...(row.additional_sources||[])];
        editor().oninput=null;
        editor().innerHTML='<div class="lib-toolbar">'+btn("back","Back to Skills","lib-return")+btn("edit","Edit Checklist","quiet")+'</div>'+
            '<h3>'+esc(title)+'</h3><p class="lib-scope">Shared across projects · '+plural(row.tree.length+1,"step")+'</p>'+
            sources.map((source,index)=>'<div class="lib-source">'+
                (sources.length>1?'<h4>Source '+(index+1)+' · '+esc(source.provenance?.source||"Primary")+'</h4>':"")+
                (source.source_sha256?'<div class="lib-original">'+btn("view-source","View original SKILL.md")+'</div>':
                    '<p class="lib-scope">No original Markdown stored. Attach a source in Edit Checklist.</p>')+
                sourceInfo(source)+'</div>').join("")+
            '<h4>When it applies</h4><div class="lib-record">'+esc(row.overview)+'</div>'+
            '<h4>Tools sharing this label path</h4><div class="lib-tools tool-links">'+matchingTools(row.path)+'</div>'+
            '<h4>Checklist</h4><p>Running this method assigns the questions below in order. Guidance is available on request.</p>'+
            plan(row);
        bind("edit",()=>method(row,i));
        editor().querySelectorAll(".lib-source").forEach((panel,index)=>{
            const box=panel.querySelector(".lib-original");
            if(!box)return;
            const source=sources[index],button=box.querySelector("button");
            button.onclick=()=>readOriginals(i,row,button,[source],([{markdown}])=>{
                box.innerHTML='<details open><summary>Original SKILL.md</summary>'+
                    '<p class="lib-scope">This copy is separate from the executable Checklist below.</p>'+
                    btn("download-source","Download SKILL.md")+(index?"":btn("readapt","Adapt again"))+'<pre></pre></details>';
                box.querySelector("pre").textContent=markdown;
                box.querySelector('[data-op="download-source"]').onclick=()=>download("SKILL.md",markdown,"text/markdown");
                if(!index)bind("readapt",()=>sourceEditor(markdown,source.provenance?.source,i));
            });
        });
    }
    function method(row={},i,preview){
        message();
        const existing=i!==undefined, source=row.provenance||{};
        let active=orderedSteps(row.tree||[]).ordered;
        content.classList.add("editing");
        editor().scrollTop=0;
        editor().innerHTML=btn("back",existing?"Back to Checklist":"Back to Skills")+'<h3>'+(existing?"Edit Checklist":"Install a Skill")+'</h3>'+
            (preview?'<details open><summary>Prerequisites · unverified</summary><ul>'+
                preview.prerequisites.map(s=>'<li>'+esc(s)+'</li>').join("")+'</ul>'+
                '<p>No commands ran. Check dependencies in a project ticket before relying on this method.</p></details>'+
                '<details><summary>Original SKILL.md</summary><pre>'+esc(preview.markdown)+'</pre></details>'+
                btn("revise","Review source"):row.markdown!==undefined?
                '<details><summary>Original SKILL.md</summary><pre>'+esc(row.markdown)+'</pre></details>':"")+
            '<p>The path and situation help Hive recall an optional Note. Running the Checklist is a separate decision.</p>'+
            input("path","Path · separate levels with spaced slashes",pathText(row.path||[]))+
            '<p>Tools sharing this complete path appear with the Note. Add or remove the path in Tools → Manage recall labels. Use \\/ for a literal slash inside a label.</p>'+
            '<div class="lib-tools tool-links" aria-live="polite">'+matchingTools(row.path||[])+'</div>'+
            input("overview","When it applies · one line",row.overview)+
            '<p>Write a short question in plain English for each step. Hive shows it in the Note and assigns it exactly as written. Each question needs guidance to save. Readers can open it for details. Keep all required work in the question.</p>'+
            '<h3>Step 1</h3>'+focusField(row)+input("root","Guidance for readers · required",row.step,true)+
            '<h3>Next steps</h3><p>Each step runs before its children. Choose which earlier results to include.</p>'+
            '<div class="lib-steps">'+active.map(step).join("")+'</div>'+btn("add","Add step")+
            '<details '+(existing&&!source.source?"":"open")+'><summary>Source and license</summary>'+
            (preview?'<p>Saving stores the reviewed Markdown with this Checklist.</p>':
                '<label>'+(row.source_sha256||row.markdown!==undefined?"Replace":"Attach")+' original SKILL.md'+
                '<input name="replacement" type="file" accept=".md,text/markdown"></label>'+
                '<p>Leave blank to keep the current source. Attaching a file does not rewrite the steps. Review the version and license before saving.</p>')+
            Object.entries(sourceFields).map(([key,label])=>input(key,label,source[key],key==="license")).join("")+'</details>'+
            ((existing?data.methods[i]:row).additional_sources?.length?
                '<h4>Additional originals</h4><p>Editing the primary source keeps these originals and their licenses.</p>'+
                extraOriginals(existing?data.methods[i]:row):"")+
            (existing?"":shareSource())+
            '<div class="lib-actions">'+(existing?btn("remove","Remove","bad")+btn("export","Export JSON"):"")+
            btn("save",existing?"Save Checklist":"Install Checklist","primary")+'</div>';
        editor().oninput=edit;
        if(preview)bind("revise",()=>{if(discard())sourceEditor(preview.markdown,source.source,i);});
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
        get('[name="path"]').oninput=e=>{get(".tool-links").innerHTML=matchingTools(parts(e.target.value));};
        if(existing){
            const stored=data.methods[i];
            bind("remove",()=>save({action:"remove",position:i+1},"Remove "+pathText(stored.path)+
                " from all projects? This removes the Checklist and its Note. Originals no other Checklist references will also be deleted. Tools and their labels stay registered. Export first to keep a copy."));
            bind("export",event=>exportMethod(i,stored,event.currentTarget));
        }
        bind("save",async()=>{
            const tree=readSteps();
            const method={path:parts(val("path")),overview:val("overview"),focus:val("focus"),step:val("root"),tree,
                provenance:Object.fromEntries(Object.keys(sourceFields).map(k=>[k,val(k)]).filter(([,v])=>v))};
            if(!existing&&row.additional_sources?.length)method.additional_sources=row.additional_sources;
            if(!existing&&get('[name="share-source"]').checked)method.allow_shared_source=true;
            const file=get('[name="replacement"]')?.files[0];
            if(file){
                const text=await run(()=>readMarkdown(file));
                if(text===undefined)return;
                method.markdown=text;
                message();
            }else if(preview||row.markdown!==undefined)method.markdown=preview?.markdown??row.markdown;
            if(method.markdown!==undefined&&!method.provenance.source?.trim())method.provenance.source=file?.name||"SKILL.md";
            save({action:existing?"edit":"install",position:existing?i+1:undefined,method},
                (existing?"Update":"Share")+" this method across all projects? "+
                (method.markdown!==undefined?"The supplied Markdown will be saved as the original. ":"")+
                "Review its questions, guidance and label path. Remove secrets and private ticket data. No step runs during installation.");
        });
    }
    function sourceEditor(markdown="",origin="SKILL.md",i){
        get("[aria-current=true]")?.removeAttribute("aria-current");
        message();
        dirty=!!markdown;
        content.classList.add("editing");
        editor().innerHTML=btn("back","Back to Skills")+'<h3>Adapt a Skill</h3><p>Review the source before sending it to the local model. Remove private data. Saving shares both the original Markdown and the reviewed Checklist.</p>'+
            input("origin","Source path or URL",origin)+input("markdown","SKILL.md","",true)+
            btn("adapt","Preview with local model","primary");
        const area=get('[name="markdown"]');
        area.value=markdown;
        const initial=area.value;
        editor().scrollTop=0;
        editor().oninput=edit;
        bind("adapt",()=>run(async()=>{
            const text=area.value===initial?markdown:area.value, source=val("origin").trim();
            if(!source||!text.trim())throw Error("Provide the source and Markdown.");
            message("Preparing a local draft…");
            const change={action:"adapt",revision:data.revision,confirm:true,text};
            const {result}=await api("library-control",{...read(),change});
            method({...result.proposal,provenance:{...data.methods[i]?.provenance,source}},i,{markdown:text,prerequisites:result.prerequisites});
            editor().scrollTop=0;
            dirty=true;
            message("Draft only. Review the source, prerequisites, questions, guidance and label path before installing.");
        }));
    }
    function importMethod(row){
        const keys=["path","step","overview","focus","tree","provenance","ticket","markdown","additional_sources"];
        const validSource=source=>!source||(typeof source==="object"&&!Array.isArray(source)&&
            Object.entries(source).every(([k,v])=>Object.hasOwn(sourceFields,k)&&typeof v==="string"));
        const validExtra=source=>source&&typeof source.markdown==="string"&&source.provenance?.source&&
            validSource(source.provenance)&&Object.keys(source).every(k=>["provenance","markdown","source_sha256"].includes(k))&&
            (!Object.hasOwn(source,"source_sha256")||typeof source.source_sha256==="string");
        const validFocus=item=>!Object.hasOwn(item,"focus")||
            (typeof item.focus==="string"&&!/[\r\n]/.test(item.focus));
        const strings=a=>Array.isArray(a)&&a.every(x=>typeof x==="string");
        if(!row||!strings(row.path)||typeof row.step!=="string"||typeof row.overview!=="string"||
            !validFocus(row)||(Object.hasOwn(row,"markdown")&&typeof row.markdown!=="string")||
            !Array.isArray(row.tree)||row.ticket!=null||Object.keys(row).some(k=>!keys.includes(k))||
            row.tree.some(node=>!node||!validFocus(node)||Object.keys(node).some(k=>!stepFields.includes(k))||typeof node.id!=="string"||
                typeof node.step!=="string"||typeof (node.parent??"")!=="string"||!strings(node.receive??[]))||
            !validSource(row.provenance)||(Object.hasOwn(row,"additional_sources")&&
                (!Array.isArray(row.additional_sources)||!row.additional_sources.every(validExtra))))
            throw Error("Choose a structured Checklist JSON file with steps and no private ticket binding.");
        const {ticket,...method}=row;
        return method;
    }
    function reviewBatch(records){
        if(!records.length)throw Error("Choose a nonempty JSON array.");
        const attach=records.every(r=>typeof r?.markdown==="string"&&typeof r.provenance?.source==="string"&&
            Object.keys(r).every(k=>k==="provenance"||k==="markdown")&&
            Object.keys(r.provenance).every(k=>k==="source"||k==="version"));
        const change=attach?{action:"attach_sources",sources:records}:
            {action:"install_batch",methods:records.map(r=>importMethod(r?.row||r))};
        const preview=(change.sources||change.methods).map(row=>{
            const targets=attach?data.methods.filter(m=>!m.source_sha256&&m.provenance?.source===row.provenance.source&&
                (!row.provenance.version||row.provenance.version===m.provenance.version)):[];
            return '<details><summary>'+esc(attach?[row.provenance.source,row.provenance.version].filter(Boolean).join(" · "):pathText(row.path))+'</summary>'+
                (attach?'<p>Matching Checklists without an original</p><ul>'+targets.map(m=>'<li>'+esc(pathText(m.path))+'</li>').join("")+'</ul>':
                    '<p>'+esc(row.overview)+'</p>'+plan(row)+'<div class="lib-tools">'+matchingTools(row.path)+'</div>'+
                    '<pre>'+esc(Object.values(row.provenance||{}).join("\n"))+'</pre>')+
                (row.markdown===undefined?'<p>No original supplied.</p>':'<details><summary>Original Markdown</summary><pre>'+esc(row.markdown)+'</pre></details>')+
                extraOriginals(row)+(attach?"":shareSource())+'</details>';
        }).join("");
        const title=attach?"Attach originals":"Install Checklists";
        content.classList.add("editing");
        editor().oninput=null;
        editor().innerHTML=btn("back","Back to Skills")+'<h3>'+title+'</h3><p>'+
            esc(plural(records.length,attach?"source":"method"))+' · Shared across projects</p><p>'+
            (attach?"Only Checklists with this exact source and no saved original receive the Markdown. Existing steps stay unchanged.":
                "Review each method, its dependencies and its source. This imports Checklists only. No tool is registered and no step runs.")+
            '</p>'+preview+'<div class="lib-actions">'+btn(change.action,title,"primary")+'</div>';
        editor().scrollTop=0;
        dirty=true;
        message("Review all entries before saving. Remove secrets and private ticket data.");
        bind(change.action,()=>{
            const confirmations=editor().querySelectorAll('[name="share-source"]');
            const payload=attach?change:{...change,methods:change.methods.map((method,i)=>
                confirmations[i].checked?{...method,allow_shared_source:true}:method)};
            save(payload,title+" across all projects? "+plural(records.length,attach?"source":"method")+" selected.");
        });
    }
    function methods(){
        const stored=new Set(data.methods.flatMap(row=>[row,...(row.additional_sources||[])]).map(s=>s.source_sha256).filter(Boolean));
        const actions='<div><small>'+plural(data.methods.length,"Checklist")+' · '+plural(stored.size,"original")+'</small>'+
            '<div>'+btn("source","Paste SKILL.md")+btn("import","Import file")+btn("create","New Checklist")+'</div>'+
            '<details><summary>Import multiple Skills</summary><small>Choose Import file and select a JSON array of reviewed Checklists. Each can include the original in markdown. To fill missing originals only, import an array of { "provenance": { "source": "…" }, "markdown": "…" }.</small></details>'+
            '<input hidden type="file" accept=".md,text/markdown,.json,application/json"></div>';
        browser(data.methods.map(row=>({row,title:pathText(row.path),detail:row.overview,haystack:JSON.stringify(row)})),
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
            message("Choose SKILL.md, a reviewed Checklist or a JSON batch.");
            file.value="";
            file.click();
        });
        file.onchange=()=>run(async()=>{
            const chosen=file.files[0];
            if(/\.md$/i.test(chosen.name))return sourceEditor(await readMarkdown(chosen),chosen.name);
            const doc=JSON.parse((await readMarkdown(chosen)).replace(/^\uFEFF/,""));
            if(Array.isArray(doc))return reviewBatch(doc);
            start(importMethod(doc?.row||doc));
            message("Check that each imported question covers the work to assign. Review the guidance, label path and source before installing.");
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
            haystack:row.scope+" "+paths(row.paths)}));
        for(const name of data.disabled)rows.push({title:name,detail:"Excluded in project"});
        browser(rows,({title:name,row})=>{
            const enabled=!!row;
            const mayToggle=pid&&row?.scope!=="control";
            editor().innerHTML='<h3>'+esc(name)+'</h3>'+
                (enabled?'<p>'+esc(row.description)+'</p><p>'+esc([row.scope,...row.available_in].join(" · "))+'</p>'+
                (["project","shared"].includes(row.scope)?'<p>'+(row.requires_args?
                    "Additional arguments (argv) are required.":"Calls may omit argv.")+'</p>':"")+
                piece("Parameters","",row.params,"",false)+piece("Receipts","",row.returns||{},"",false)+
                (row.stale?'<p class="bad">The contract changed. Check these paths before rebinding them.</p>':"")+
                '<details><summary>Manage recall labels</summary>'+
                '<p>Match a Checklist’s complete label path to associate this tool with its optional Note. Remove that path to end the association. Use \\/ for a literal slash inside a label.</p>'+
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
                "Change shared prompt text for future runs in every project? This may affect decisions or recall. Copy the original before continuing."));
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
                (result.clause_error?'<p>Showing full-query matches only. Additional matching failed. '+esc(result.clause_error)+'</p>':'')+
                result.ranking.map(row=>'<div class="lib-index">'+esc(row.rank)+'. '+esc(row.label)+'<small>'+
                    (row.clause?'Clause “'+esc(row.clause)+'” · rank '+esc(row.clause_rank)+' · full query rank '+esc(row.full_rank)+' · ':'')+
                    (row.matched_view==='cue_focus'?'Path, situation and check points · ':row.matched_view==='cue'?'Path and situation · ':'')+
                    'Cosine '+esc(row.score)+'</small></div>').join(""):"")+'</div>';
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
