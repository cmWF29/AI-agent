"use strict";
window.openSettings=async function(){
    if($("systemSettings"))return;
    const dialog=document.createElement("dialog");
    dialog.id="systemSettings";
    dialog.setAttribute("aria-labelledby","settingsHeading");
    dialog.innerHTML=`
        <div class="ss-head">
            <h1 id="settingsHeading">System settings</h1>
            <button id="ssRestart" disabled>Restart node</button><button id="ssReload">Reload</button><button aria-label="Close settings" id="ssClose">${icon("close")}</button>
        </div>
        <div class="ss-layout">
            <div class="ss-menu">
                <input type="search" aria-label="Search settings" placeholder="Find a setting" id="ssFind">
                <select id="ssChoose" aria-label="Settings section"></select>
                <div id="ssSections"></div>
            </div>
            <div id="ssBody"></div>
        </div>
        <div class="ss-actions"><span role="status" id="ssStatus">Loading settings…</span>
            <button class="quiet" id="ssUndo" disabled>Discard</button>
            <button class="primary" id="ssSave" disabled>Save changes</button>
        </div>`;
    document.body.append(dialog);
    dialog.onclose=()=>dialog.remove();
    dialog.showModal();
    const body=$("ssBody"),status=$("ssStatus"),search=$("ssFind"),selector=$("ssChoose");
    const changes=new Map(),descriptions={
        "Host and routing":"Managed PC routes use the local listener or the deployed relay. Restart each affected service. Network addresses, authentication and certificates stay with deployment.",
        "Recall and summaries":"New tickets can override the Note response default. Existing tickets keep their choice. Rebuilt forks have a separate option. The PC selector offers Notes without executing a Checklist. Changing embeddings may require new indexes.",
        "Inference":"Model settings apply to new requests after restart. Replay keeps recorded parameters. DeepSeek thinking applies only to its Messages adapter.",
        "Recovery":"Startup recovery checks interrupted tickets. Periodic checks use the reconciliation interval in seconds.",
        "Execution and files":"Output limits affect future receipts and file reads. Changing a limit does not rewrite history.",
        "Display and transfer":"These settings control display length, refresh timing and compression of HTTP responses. Folding a long reply leaves the original content intact.",
        "Deployment":"Path templates, credentials and executable bindings are managed on the host. Counts show configured path templates.",
        "Fork defaults":"These defaults initialize the comparison and checkpoint controls. Existing experiments retain their choices."
    };
    let data,section,busy=false;
    const display=v=>v===true?"On":v===false?"Off":v===""?"Disabled":v??"Unset";
    const profileName=group=>group.startsWith("Profile · ")?group.slice("Profile · ".length):null;
    function update(message,error=false){
        status.textContent=message||(changes.size?plural(changes.size,"unsaved change"):
            data?.pending?"Changes saved. Restart Hive to apply.":"Changes take effect after restarting Hive.");
        status.classList.toggle("bad",error);
        $("ssSave").disabled=$("ssUndo").disabled=busy||!changes.size;
        $("ssReload").disabled=busy;
        $("ssRestart").disabled=busy||!data||!!changes.size;
        $("ssClose").disabled=busy;
        body.inert=busy;
    }
    function dirty(){
        return changes.size&&!window.confirm("Discard the unsaved changes?");
    }
    $("ssClose").onclick=()=>{if(!dirty())dialog.close();};
    dialog.oncancel=e=>{if(busy||dirty())e.preventDefault();};
    function editor(f){
        const patch=changes.get(f.key),value=patch?patch.value:f.next;
        const attr='data-key="'+esc(f.key)+'" aria-label="'+esc(f.label)+'"';
        if(patch?.reset)return '<span>Restore source</span><button data-restore="'+esc(f.key)+'">Undo</button>';
        const reset=f.override?'<button data-reset="'+esc(f.key)+'" title="Remove the saved override">Reset</button>':"";
        if(f.kind==="read")return '<span>'+esc(display(f.next))+' · Read only</span>'+reset;
        if(f.kind==="bool"||f.kind==="choice"){
            const options=f.kind==="bool"?[true,false]:[...f.options];
            if(!options.includes(value))options.unshift(value);
            return '<select '+attr+'>'+options.map(v=>'<option value="'+esc(v)+'" '+(v===value?"selected ":"")+
                (v==null?"disabled":"")+'>'+esc(display(v))+'</option>').join("")+'</select>'+reset;
        }
        const numeric=["int","number"].includes(f.kind);
        return '<input '+attr+' required value="'+esc(value)+'" '+(numeric?
            'type="number" min="'+f.min+'" max="'+f.max+'" step="'+(f.kind==="int"?"1":"any")+'"':"")+'>'+reset;
    }
    const sourceLabel=s=>s?.endsWith(".yaml")?"Deployment default":s;
    function fieldHint(f){
        const key=f.key.split(".").at(-1),scope=f.key.split(".").slice(0,-1).pop();
        const units=key.endsWith("_ms")?"milliseconds":key.endsWith("_chars")?"characters":key.endsWith("_bytes")?"bytes":key.endsWith("_seconds")?"seconds":"";
        const range=f.min!=null?numberLabel(f.min)+"–"+numberLabel(f.max):"";
        return [scope?.replaceAll("_"," "),range,units].filter(Boolean).join(" · ");
    }
    function row(f){
        const changed=f.current!==f.next;
        return '<div class="ss-row'+(changed?' ss-pending':'')+'"><div><strong>'+esc(f.label)+'</strong><small>'+
            esc(fieldHint(f))+'</small></div><div><b>'+esc(display(f.current))+'</b><small title="'+esc(f.key)+'">'+esc(sourceLabel(f.origin))+
            '</small></div><div><div class="ss-control">'+editor(f)+'</div><small>'+esc(sourceLabel(f.source))+'</small></div></div>';
    }
    function render(){
        const query=search.value.trim().toLowerCase();
        const groups=[...new Set(data.fields.map(f=>f.group))];
        if(!groups.includes(section))section=groups.find(g=>profileName(g)==="pc")||groups[0];
        const name=profileName(section);
        const rows=data.fields.filter(f=>query?[f.group,f.label,f.key].join(" ").toLowerCase().includes(query):f.group===section);
        $("ssSections").innerHTML=groups.map(g=>'<button aria-pressed="'+(!query&&g===section)+'" data-section="'+esc(g)+'">'+esc(g)+'</button>').join("");
        selector.innerHTML=groups.map(g=>'<option '+(g===section?"selected":"")+'>'+esc(g)+'</option>').join("");
        const help=descriptions[section]||"Choose New profile to use a different model at an existing service. Save changes and restart this node.";
        const manage=!query&&name?`
            <details class="ss-new"><summary>Connect a company gateway</summary>
            <p>Register a Chat Completions service under llm.profiles in the host’s private config.yaml. Supply the API base URL, model and credentials there. Restart the node, then select the profile when creating a ticket.</p>
            <p>Enable Send JSON Schema only if your gateway accepts Hive’s decision schema. The PC still handles embeddings, Note selection and local summaries. A PC relay copy follows its resident model.</p></details>
            <details class="ss-new"><summary>New profile</summary>
            ${data.sources.length?`<p>Use an existing provider. Credentials stay on the host. Start with a letter and use letters, digits, dashes or underscores.</p>
                <div><input id="ssName" aria-label="Profile name" placeholder="Profile name" required pattern="[A-Za-z][A-Za-z0-9_\\-]*">
                <select id="ssSource" aria-label="Provider profile">${data.sources.map(s=>'<option '+(s===name?'selected':'')+'>'+esc(s)+'</option>').join("")}</select>
                <button class="quiet" id="ssCreate">Save profile</button></div>`:
                "<p>Configure a provider on the host or select a managed PC route first.</p>"}</details>
            ${data.custom.includes(name)?'<button id="ssRemove" class="bad">Remove profile</button>':""}`:"";
        body.innerHTML='<h2>'+esc(query?"Search results":section)+'</h2>'+(query?"":'<p>'+esc(help)+'</p>')+manage+
            (rows.length?'<div class="ss-row ss-headings"><span>Setting</span><span>Running now</span><span>Next startup</span></div>'+rows.map(row).join(""):"<p>No matching settings.</p>");
        if($("ssCreate"))$("ssCreate").onclick=()=>{
            if(changes.size)return update("Save or discard pending edits first.",true);
            if(!$("ssName").reportValidity())return;
            request({create:{name:$("ssName").value,source:$("ssSource").value}});
        };
        if($("ssRemove"))$("ssRemove").onclick=()=>{
            if(changes.size)return update("Save or discard pending edits first.",true);
            if(confirm("Remove "+name+" after restart? Tickets that reference it will need another profile."))request({remove:name});
        };
    }
    function choose(group){
        search.value=""; section=group;
        render();body.scrollTop=0;
    }
    $("ssSections").onclick=e=>{if(e.target.dataset.section)choose(e.target.dataset.section);};
    selector.onchange=()=>choose(selector.value);
    search.oninput=()=>{if(data){render();body.scrollTop=0;}};
    body.oninput=e=>{
        const control=e.target,key=control.dataset.key;
        if(!key)return;
        const f=data.fields.find(v=>v.key===key);
        const value=f.kind==="bool"?control.value==="true":control.type==="number"?control.valueAsNumber:control.value;
        if(value===f.next)changes.delete(key);
        else changes.set(key,{key,value});
        update();
    };
    body.onclick=e=>{
        const {reset,restore}=e.target.dataset;
        if(reset)changes.set(reset,{key:reset,reset:true});
        else if(restore)changes.delete(restore);
        else return;
        render();update();
    };
    async function request(input){
        if(busy)return;
        busy=true;update(input?"Saving…":"Loading settings…");
        try{
            data=await api("settings-control",input?{revision:data.revision,...input}:{});
            changes.clear();
            if(data.restarting){
                update("Restart requested. Reload this page when this node reconnects. Other nodes are unchanged.");
                $("ssClose").disabled=false;
                return;
            }
            if(input?.create)section="Profile · "+input.create.name;
            render();
            busy=false;update();
        }catch(error){
            busy=false;update(error.message,true);
        }
    }
    $("ssRestart").onclick=()=>{
        if(!busy&&!changes.size&&confirm("Restart the node serving this page? You will disconnect briefly. Other nodes will keep their current settings."))request({restart:true});
    };
    $("ssReload").onclick=()=>{if(!dirty())request();};
    $("ssUndo").onclick=()=>{changes.clear();render();update();};
    $("ssSave").onclick=()=>{
        for(const control of body.querySelectorAll("[data-key]")){
            if(changes.has(control.dataset.key)&&!control.reportValidity())return;
        }
        request({changes:[...changes.values()]});
    };
    await request();
};
