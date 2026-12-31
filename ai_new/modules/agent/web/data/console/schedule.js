"use strict";

const followUp=(()=>{
    const dialog=$("scheduler"),text=$("scheduleText"),model=$("scheduleModel");
    const after=$("scheduleAfter"),interval=$("scheduleInterval"),mode=$("scheduleMode");
    const localTime=new Intl.DateTimeFormat("en",{dateStyle:"medium",timeStyle:"medium"});
    const zone=localTime.resolvedOptions().timeZone;
    const displayTime=value=>localTime.format(new Date(value))+" · "+zone;
    const seconds=value=>/^\d+$/.test(value)&&Number.isSafeInteger(Number(value))&&Number(value)>0?Number(value):null;
    const savedDrafts=new Map();
    let panel,serial=0;

    function indicator(row){
        const button=$("openSchedule");
        const label=row.error?"Check schedule":row.enabled?"Scheduled":row.last_at?"Sent":"Schedule";
        $("scheduleLabel").textContent=label;
        button.classList.toggle("scheduled",!!row.enabled);
        button.classList.toggle("sent",!!row.last_at&&!row.enabled);
        button.classList.toggle("failed",!!row.error);
        const status=row.error||(row.enabled?"Next due "+displayTime(row.due_at):
            row.last_at?"Last sent "+displayTime(row.last_at):"");
        button.title=status?"Schedule follow-up · "+status:"Schedule follow-up";
        button.setAttribute("aria-label",button.title);
    }
    async function refresh(){
        if(!state.id||!state.timeline||$("openSchedule").hidden||dialog.open)return;
        const key=++serial,id=state.id;
        let row;
        try{row=await api("ticket-schedule",{id,action:"get"});}
        catch(e){row={error:"Could not refresh schedule. "+e.message};}
        if(key===serial&&state.id===id)indicator(row);
    }
    function ticket(tr){
        const show=tr&&tr.status!=="closed";
        $("openSchedule").hidden=!show;
        if(!show){serial++;indicator({});return;}
        if(!state.timeline||state.syncing||state.timeline.messages.length!==tr.messages.length)
            queueMicrotask(refresh);
    }
    async function progress(){
        const session=panel,previous=session.row;
        if(!previous?.enabled||panel.busy||panel.checking||panel.editing||panel.stale)return;
        session.checking=true;
        const stillViewing=()=>session===panel&&dialog.open&&panel.row===previous&&!panel.busy&&!panel.stale&&!panel.editing;
        try{
            const row=await api("ticket-schedule",{id:session.id,action:"get"});
            if(!stillViewing())return;
            // Observe deliveries without silently authorizing edits or cancellation against a replacement.
            if(row.revision!==previous.revision&&(row.enabled||!row.last_at))return;
            if(row.last_at!==previous.last_at||row.error!==previous.error||row.due_at!==previous.due_at){
                panel.row=row;
                current();
                controls();
            }
        }catch(error){
            if(stillViewing()){
                panel.stale=true;
                message("Could not refresh the schedule. "+error.message);
                controls();
            }
        }finally{session.checking=false;}
    }

    function remember(draft){
        const key="hive.schedule."+panel.id;
        if(draft)savedDrafts.set(key,draft);
        else savedDrafts.delete(key);
        try{
            if(draft)sessionStorage.setItem(key,JSON.stringify(draft));
            else sessionStorage.removeItem(key);
        }catch{}
    }
    function draft(){
        const key="hive.schedule."+panel.id;
        if(savedDrafts.has(key))return savedDrafts.get(key);
        try{return JSON.parse(sessionStorage.getItem(key));}catch{return null;}
    }
    function message(value="",field){
        const output=$("scheduleError");
        output.hidden=!value;
        output.textContent=value;
        for(const el of dialog.querySelectorAll("[aria-invalid]")){
            el.removeAttribute("aria-invalid");
            el.removeAttribute("aria-errormessage");
        }
        if(field){
            field.setAttribute("aria-invalid","true");
            field.setAttribute("aria-errormessage",output.id);
            field.focus();
        }else if(value)output.focus();
    }
    function current(){
        const row=panel.row;
        $("scheduleState").textContent=row.enabled?(row.interval_seconds?
            "On · Every "+row.interval_seconds.toLocaleString()+" seconds":"On · Once"):
            row.last_at?"Off · One-time message sent":"Off";
        const timestamp=(label,value)=>value?'<div>'+label+' <time datetime="'+esc(value)+'">'+
            esc(displayTime(value))+'</time></div>':"";
        $("scheduleTimes").innerHTML=timestamp("Next due",row.due_at)+timestamp("Last sent to chat",row.last_at);
        const option=[...model.options].find(o=>o.value===row.llm_profile);
        $("scheduleSaved").innerHTML=row.text?'<div>Profile · '+esc(option?.text||row.llm_profile+" (unavailable)")+
            '</div><div class="scheduledText" dir="auto" tabindex="0">'+esc(row.text)+'</div>':"";
        $("scheduleDeliveryError").hidden=!row.error;
        $("scheduleDeliveryError").textContent=row.error||"";
        if(state.id===row.id)indicator(row);
    }
    function controls(){
        const {busy,row,editing,archived,stale}=panel;
        const conflict=editing&&panel.base!==row?.revision;
        $("scheduleReview").hidden=!stale;
        $("scheduleReview").disabled=busy;
        $("scheduleReload").disabled=busy;
        $("scheduleFields").hidden=$("scheduleSave").hidden=!editing;
        $("scheduleFields").disabled=busy;
        $("scheduleSave").textContent=row?.enabled?"Save changes":"Enable schedule";
        $("scheduleSave").disabled=busy||stale||conflict;
        $("scheduleCancel").hidden=!row?.enabled||editing;
        $("scheduleCancel").disabled=busy||stale;
        $("scheduleEdit").hidden=archived||editing||!row;
        $("scheduleEdit").textContent=row?.enabled?"Edit schedule":"Schedule again";
        $("scheduleEdit").disabled=busy||stale;
        $("scheduleConflict").hidden=!conflict;
        $("scheduleKeep").disabled=busy||stale;
        const dirty=!!draft();
        $("scheduleDiscard").hidden=!editing||(!dirty&&!row?.text);
        $("scheduleDiscard").textContent=dirty?"Discard draft":"Back";
        $("scheduleDiscard").disabled=busy;
        dialog.setAttribute("aria-busy",String(busy));
    }
    function preview(){
        $("scheduleEvery").hidden=mode.value!=="repeat";
        interval.required=!$("scheduleEvery").hidden;
        const delay=seconds(after.value);
        const due=new Date(Date.now()+delay*1000);
        $("schedulePreview").textContent=delay&&Number.isFinite(due.valueOf())?
            "If saved now, first due "+displayTime(due):"The delay starts when you save.";
    }
    function edit(saved){
        const row=panel.row;
        panel.editing=true;
        panel.base=saved?.revision??row.revision;
        text.value=saved?.text??row.text??"";
        after.value=saved?.after??"";
        mode.value=saved?.mode??(row.interval_seconds?"repeat":"once");
        interval.value=saved?.interval??row.interval_seconds??"";
        model.value=saved?.profile||"";
        if(saved?.profile&&model.selectedOptions[0]?.text!==saved.choice){
            model.value="";
            message("The selected profile changed or is unavailable. Choose a model again.",model);
        }
        controls();
        preview();
    }
    function changed(){
        if(!panel.stale)message();
        remember({revision:panel.base,text:text.value,profile:model.value,choice:model.selectedOptions[0]?.text,
            after:after.value,mode:mode.value,interval:interval.value});
        controls();
        preview();
    }
    function options(items){
        const empty=new Option("Choose a model…","");
        empty.disabled=true;
        model.replaceChildren(empty,...items.map(modelOption));
        model.value="";
    }
    async function load(){
        const session=panel;
        panel.busy=true;
        controls();
        message();
        try{
            const [row,profiles]=await Promise.all([api("ticket-schedule",{id:panel.id,action:"get"}),
                api("ticket-models").catch(()=>null)]);
            if(panel!==session||!dialog.open)return;
            options(profiles?.items||[]);
            panel.row=row;
            panel.stale=panel.editing=false;
            current();
            const saved=draft();
            if(!panel.archived&&(saved||!row.text))edit(saved);
            if(!profiles)message("Could not load model profiles. Refresh the schedule to try again.");
        }catch(error){
            if(panel!==session||!dialog.open)return;
            panel.stale=true;
            message("Could not refresh the schedule. "+error.message);
        }finally{
            if(panel===session){panel.busy=false;controls();}
        }
    }
    function open(id){
        serial++;
        panel={id,archived:!!currentProject()?.archived,busy:true};
        $("scheduleTicket").textContent=id;
        $("scheduleState").textContent="Loading schedule…";
        $("scheduleTimes").replaceChildren();
        $("scheduleSaved").replaceChildren();
        $("scheduleDeliveryError").hidden=true;
        $("scheduleRules").textContent=panel.archived?
            "This project is archived. Delivery is suspended. You can still cancel the schedule.":
            "Hive sends the message when the chat is idle. Archiving a chat does not stop scheduled messages. Cancelling leaves messages already sent in place.";
        controls();
        dialog.showModal();
        dialog.scrollTop=0;
        load();
    }
    async function write(action){
        const session=panel,row=panel.row;
        if(panel.busy||panel.stale||panel.editing&&panel.base!==row.revision)return;
        const input={id:panel.id,revision:row.revision,action};
        if(action==="save"){
            if(!text.value.trim())return message("Enter a follow-up message.",text);
            if(!model.value)return message("Choose a model for this follow-up.",model);
            if(!seconds(after.value))return message("Enter a positive whole number of seconds for the first delay.",after);
            if(mode.value==="repeat"){
                if(!seconds(interval.value))return message("Enter a positive whole number of seconds between messages.",interval);
                input.interval_seconds=seconds(interval.value);
            }
            Object.assign(input,{text:text.value,llm_profile:model.value,after_seconds:seconds(after.value)});
        }
        panel.busy=true;
        controls();
        message();
        try{
            if(action==="save"){
                const {items}=await api("ticket-models");
                if(panel!==session||!dialog.open)return;
                if(!items.some(m=>m.profile===input.llm_profile&&modelOption(m).text===model.selectedOptions[0]?.text)){
                    options(items);
                    panel.busy=false;
                    changed();
                    return message("The selected profile changed or is unavailable. Choose a model again.",model);
                }
            }
            const result=await api("ticket-schedule",input);
            if(panel!==session||!dialog.open)return;
            panel.row=result;
            panel.editing=false;
            remember(null);
            current();
            if(!result.enabled)edit();
            dialog.scrollTop=0;
        }catch(error){
            if(panel!==session||!dialog.open)return;
            panel.stale=true;
            message(error.code==="schedule_changed"?
                "The schedule changed. Refresh the schedule to review it before trying again.":
                error.message+" Refresh the schedule before trying again.");
        }finally{
            if(panel===session){panel.busy=false;controls();}
        }
    }
    $("scheduleFields").oninput=changed;
    $("scheduleKeep").onclick=()=>{panel.base=panel.row.revision;changed();};
    $("scheduleDiscard").onclick=()=>{
        remember(null);
        message();
        panel.editing=false;
        if(panel.row.text)controls();else edit();
    };
    $("scheduleEdit").onclick=()=>{edit();text.focus();};
    $("scheduleReload").onclick=$("scheduleReview").onclick=load;
    $("scheduleSave").onclick=()=>write("save");
    $("scheduleCancel").onclick=()=>write("cancel");
    return {open,refresh,ticket,progress};
})();
