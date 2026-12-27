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
                <input type="search" aria-label="Search settings" placeholder="Find a setting…" id="ssFind" autocomplete="off">
                <select id="ssChoose" aria-label="Settings section"></select>
                <div id="ssSections"></div>
            </div>
            <section id="ssBody" aria-label="Settings for this process" tabindex="0"></section>
        </div>
        <div class="ss-actions"><span role="status" id="ssStatus">Loading settings…</span>
            <button id="ssLocate" hidden>Find error</button>
            <button class="quiet" id="ssUndo" disabled>Discard</button>
            <button class="primary" id="ssSave" disabled>Save changes</button>
        </div>`;
    document.body.append(dialog);
    dialog.onclose=()=>dialog.remove();
    dialog.showModal();
    const body=$("ssBody"),status=$("ssStatus"),search=$("ssFind"),selector=$("ssChoose");
    const changes=new Map(),errors=new Map(),descriptions={
        "Host and routing":"Managed PC routes use the local listener or the deployed relay. Restart each affected service. Network addresses, authentication and certificates stay with deployment.",
        "Recall and summaries":"New tickets can override the Note response default. Existing tickets keep their choice. Rebuilt forks have a separate option. The PC model selects Tools, Notes and Memory independently. A selection executes no action. Changing embeddings may require new indexes.",
        "Inference":"Model settings apply to new requests after restart. Replay keeps recorded parameters. DeepSeek thinking applies only to its Messages adapter.",
        "Recovery":"Automatic recovery checks eligible tickets at startup. Periodic checks also require automatic recovery to be on.",
        "Execution and files":"Output limits affect future receipts and file reads. Changing a limit does not rewrite history.",
        "Display and transfer":"These settings control display length, refresh timing and compression of HTTP responses. Folding a long reply leaves the original content intact.",
        "Deployment":"Path templates, credentials and executable bindings are managed on the host. Counts show configured path templates.",
        "Fork defaults":"These defaults initialize the comparison and checkpoint controls. Existing experiments retain their choices."
    };
    let data,section,busy=false;
    const display=(v,f)=>v===true?"On":v===false?"Off":v===""&&f?.options?.includes("")?"Disabled":v===""?"Unset":v??"Unset";
    const profileName=group=>group.startsWith("Profile · ")?group.slice("Profile · ".length):null;
    function update(message,error=false){
        $("ssLocate").hidden=busy||!errors.size;
        if(!message&&errors.size){
            const {field,reason}=errors.values().next().value;
            message=field.group+" · "+field.label+". "+reason;
            error=true;
        }
        status.textContent=message||(changes.size?plural(changes.size,"unsaved change")+" · Saved settings apply to nodes sharing this data root on restart.":
            data?.pending?"Changes saved. Restart Hive on each affected node.":"Shared settings apply on restart. Restart node affects only this process.");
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
        const patch=changes.get(f.key),value=patch?patch.raw??patch.value:f.next;
        const attr='data-key="'+esc(f.key)+'" aria-label="'+esc(f.label+' · '+f.group)+'" aria-describedby="ss-help-'+esc(f.key)+' ss-error-'+esc(f.key)+'"'+
            (errors.has(f.key)?' aria-invalid="true"':'');
        if(patch?.reset)return '<span>Restore source</span><button data-restore="'+esc(f.key)+'">Undo</button>';
        const reset=f.override?'<button data-reset="'+esc(f.key)+'" title="Remove the saved override">Reset</button>':"";
        if(f.kind==="read")return '<span>'+esc(display(f.next))+' · Read only</span>'+reset;
        if(f.kind==="bool"||f.kind==="choice"){
            const options=f.kind==="bool"?[true,false]:[...f.options];
            if(!options.includes(value))options.unshift(value);
            return '<select '+attr+'>'+options.map(v=>'<option value="'+esc(v)+'" '+(v===value?"selected ":"")+
                (v==null?"disabled":"")+'>'+esc(display(v,f))+'</option>').join("")+'</select>'+reset;
        }
        const numeric=["int","number"].includes(f.kind);
        return '<input '+attr+' required value="'+esc(value)+'" autocomplete="off" spellcheck="false" '+(numeric?
            'inputmode="'+(f.kind==="int"?"numeric":"decimal")+'"':"")+'>'+reset;
    }
    function upperLimit(field,other){
        const rule=field.upper_bound,edit=changes.get(other.key);
        if(edit?.reset)return null;
        const value=edit?.value??other.next;
        if(!Number.isFinite(value))return null;
        return rule.factor==null?value:Math.max(rule.floor,value*rule.factor);
    }
    function fieldHint(f){
        let range="";
        if(f.kind==="int"||f.kind==="number"){
            const rule=f.upper_bound;
            const max=rule?upperLimit(f,data.fields.find(other=>other.key===rule.against)):null;
            const high=max==null?f.max:Math.min(f.max,max-Number(rule.strict));
            range=(f.kind==="int"?"Whole numbers ":"")+numberLabel(f.min)+"–"+numberLabel(high);
        }
        return [range,f.unit].filter(Boolean).join(" ");
    }
    function row(f){
        const changed=f.current!==f.next||f.origin!==f.source;
        const patch=changes.get(f.key);
        const context=search.value.trim()?'<small class="ss-context">'+esc(f.group+' / '+f.section)+'</small>':"";
        return '<div class="ss-row'+(changed?' ss-pending':'')+(patch?' ss-edited':'')+'"><div>'+context+
            '<strong>'+esc(f.label)+'</strong><div id="ss-help-'+esc(f.key)+'"><small>'+esc(f.description)+'</small><small class="ss-range">'+
            esc(fieldHint(f))+'</small></div><details class="ss-source"><summary>Configuration source</summary><small>'+esc(f.key)+
            '</small><small>Running now · '+esc(f.origin)+'</small><small>Next startup · '+esc(f.source)+'</small></details></div>'+
            '<div><b>'+esc(display(f.current,f))+'</b></div><div><div class="ss-control">'+editor(f)+'</div>'+
            '<small class="ss-state">'+(patch?.reset?'Reset on save':patch?'Edited':changed?'Pending restart':'')+'</small>'+
            '<small class="ss-error" id="ss-error-'+esc(f.key)+'">'+esc(errors.get(f.key)?.reason)+'</small></div></div>';
    }
    const expanded=new Set();
    function displayFields(rows,query){
        if(!rows.length)return "<p>No matching settings.</p>";
        const headings='<div class="ss-row ss-headings"><span>Setting</span><span>Running now</span><span>Next startup</span></div>';
        if(query)return headings+rows.map(row).join("");
        const bySection=new Map();
        for(const f of rows){
            if(!bySection.has(f.section))bySection.set(f.section,[]);
            bySection.get(f.section).push(f);
        }
        const sections=[...bySection.entries()].sort((a,b)=>Number(a[1][0].advanced)-Number(b[1][0].advanced));
        return headings+sections.map(([name,fields])=>{
            const content=fields.map(row).join("");
            if(!fields[0].advanced)return '<h3>'+esc(name)+'</h3>'+content;
            const key=section+"/"+name;
            return '<details class="ss-advanced" data-topic="'+esc(key)+'"'+(expanded.has(key)?' open':'')+'><summary>'+
                esc(name)+'<small>Advanced · '+fields.length+'</small></summary>'+content+'</details>';
        }).join("");
    }
    function render(){
        const query=search.value.trim().toLowerCase();
        const groups=[...new Set(data.fields.map(f=>f.group))];
        if(!groups.includes(section))section=groups.find(g=>profileName(g)==="pc")||groups[0];
        const name=profileName(section);
        const rows=data.fields.filter(f=>query?[f.group,f.section,f.label,f.key,f.description,f.unit].join(" ").toLowerCase().includes(query):f.group===section);
        $("ssSections").innerHTML=groups.map(g=>'<button aria-pressed="'+(!query&&g===section)+'" data-section="'+esc(g)+'">'+esc(g)+'</button>').join("");
        selector.innerHTML=(query?'<option disabled selected>Search results</option>':"")+
            groups.map(g=>'<option '+(!query&&g===section?"selected":"")+'>'+esc(g)+'</option>').join("");
        const profileValue=key=>rows.find(f=>f.key==="profile."+name+"."+key)?.current;
        const route=[profileValue("model"),profileValue("provider")].filter(Boolean).join(" · ");
        const help=descriptions[section]||(route?"Current service · "+route+". ":"")+
            "Choose a profile when sending a message. Saved profile settings apply after restart.";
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
        body.innerHTML='<h2 tabindex="-1">'+esc(query?"Search results ("+rows.length+")":section)+'</h2>'+(query?"":'<p>'+esc(help)+'</p>')+manage+
            displayFields(rows,query);
        for(const d of body.querySelectorAll(".ss-advanced"))d.ontoggle=()=>{
            if(d.isConnected)expanded[d.open?"add":"delete"](d.dataset.topic);
        };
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
        body.querySelector("h2").focus({preventScroll:true});
    }
    $("ssSections").onclick=e=>{if(e.target.dataset.section)choose(e.target.dataset.section);};
    selector.onchange=()=>choose(selector.value);
    search.oninput=()=>{if(data){render();body.scrollTop=0;}};
    const decimal=/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i;
    body.oninput=e=>{
        const control=e.target,key=control.dataset.key;
        if(!key)return;
        const f=data.fields.find(v=>v.key===key);
        const numeric=f.kind==="int"||f.kind==="number",raw=control.value;
        const value=f.kind==="bool"?raw==="true":numeric?(decimal.test(raw)?Number(raw):NaN):raw;
        if(value===f.next)changes.delete(key);
        else changes.set(key,numeric?{key,value,raw}:{key,value});
        for(const field of data.fields){
            if(field.upper_bound?.against===key){
                const hint=$("ss-help-"+field.key)?.querySelector(".ss-range");
                if(hint)hint.textContent=fieldHint(field);
            }
        }
        validate();
        const line=control.closest(".ss-row");
        line.classList.toggle("ss-edited",changes.has(key));
        line.querySelector(".ss-state").textContent=changes.has(key)?"Edited":line.classList.contains("ss-pending")?"Pending restart":"";
        update();
    };
    body.onclick=e=>{
        const {reset,restore}=e.target.dataset;
        if(reset)changes.set(reset,{key:reset,reset:true});
        else if(restore)changes.delete(restore);
        else return;
        validate();render();update();
    };
    async function request(input){
        if(busy)return;
        busy=true;update(input?"Saving…":"Loading settings…");
        try{
            data=await api("settings-control",input?{revision:data.revision,...input}:{});
            changes.clear();errors.clear();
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
    $("ssUndo").onclick=()=>{changes.clear();errors.clear();render();update();};
    $("ssLocate").onclick=()=>{
        const {field:f}=errors.values().next().value;
        expanded.add(f.group+"/"+f.section);
        choose(f.group);
        const el=body.querySelector('[data-key="'+CSS.escape(f.key)+'"]');
        if(el){
            el.focus({preventScroll:true});
            el.scrollIntoView({block:"center"});
        }
        update();
    };
    function validate(){
        const affected=new Set(errors.keys());
        errors.clear();
        function report(field,reason){
            affected.add(field.key);
            if(!errors.has(field.key))errors.set(field.key,{field,reason});
        }
        const fields=new Map(data.fields.map(f=>[f.key,f]));
        for(const [key,edit] of changes){
            if(edit.reset)continue;
            const f=fields.get(key),value=edit.value;
            if(edit.raw!==undefined&&(!Number.isFinite(value)||
                    f.kind==="int"&&!Number.isSafeInteger(value)||value<f.min||value>f.max))
                report(f,"Enter a value in this range. "+fieldHint(f)+".");
            if(f.kind==="name"&&(!value.trim()||value!==value.trim()))
                report(f,"Enter a name without leading or trailing spaces.");
            if(f.kind==="model"&&(!/^[A-Za-z0-9_][-A-Za-z0-9_./:]*$/.test(value)||value.includes("..")||/[:-]cloud$/i.test(value)))
                report(f,"Enter a model identifier available from this service.");
        }
        for(const field of fields.values()){
            const rule=field.upper_bound;
            if(!rule)continue;
            const other=fields.get(rule.against),a=changes.get(field.key),b=changes.get(other.key);
            if(!a&&!b||a?.reset||b?.reset)continue;
            const left=a?.value??field.next,max=upperLimit(field,other);
            if(max!=null&&(rule.strict?left>=max:left>max))
                report(a?field:other,field.label+" must be "+(rule.strict?"below ":"at most ")+max+" "+field.unit+".");
        }
        for(const key of affected){
            const note=$("ss-error-"+key);
            if(!note)continue;
            note.textContent=errors.get(key)?.reason||"";
            const control=note.parentElement.querySelector("[data-key]");
            if(errors.has(key))control?.setAttribute("aria-invalid","true");
            else control?.removeAttribute("aria-invalid");
        }
    }
    $("ssSave").onclick=()=>{
        validate();
        if(errors.size)return $("ssLocate").onclick();
        request({changes:[...changes.values()].map(({raw,...patch})=>patch)});
    };
    await request();
};
