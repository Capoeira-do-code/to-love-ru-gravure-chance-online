// Embedded only by the offline Club and the dedicated offline manager. No network or browser storage.
window.ClubActivities = function(ui) {
  "use strict";
  const {api,D,E,B,h,hint,art,row,tag,pick,field,watch,go,show,toast,money,icon,dirty,confirm,
         dialog,modal,albumRows,label,itemBadge,iconButton,viewCard}=ui;
  const call=(action,args={})=>api("offlineActivities",{action,...args});
  const names={draws:"Gacha",events:"Events",contests:"Contests",stock:"Coin Shop",offers:"Shop offers",
    welcome:"Welcome",news:"Notices",gifts:"Gifts",calendar:"Daily rewards",shop:"Shop",inbox:"Inbox"};
  const sections=["draws","events","contests","stock","offers","welcome","news","gifts","calendar"];
  const glyph={draws:"gacha",events:"calendar",contests:"ranking",stock:"coins",offers:"shop",welcome:"chat",news:"note",
    gifts:"gift",calendar:"calendar",shop:"shop",inbox:"gift"};
  const subtitle={
    draws:"Choose a banner and check the odds before you draw.",
    events:"Complete milestones with your offline save and collect rewards.",
    contests:"Curate a private ranking from your own photo cards.",
    shop:"Exchange currencies for supplies, outfits and gem packs.",
    inbox:"Welcome messages, active notices and your last 24 rewards."};
  const singular={draws:"draw",events:"event",contests:"contest",offers:"offer",news:"notice",gifts:"gift"};
  const currency={points:"FP",coins:"coins",gems:"gems"};
  const now=()=>Math.floor(Date.now()/1000);
  const caption=(name,input)=>E("label","local-field",name,input);
  const fmt=t=>new Date(t*1000).toLocaleDateString("en-GB",{month:"short",day:"numeric",year:"numeric"});
  function bind(row,key,captionText,type="text",max=50,min=1,change=()=>{}) {
    const input=field(captionText,type,max);
    if(type==="number") {
      input.min=min; input.max=max; input.step=1;
    }
    if(type==="datetime-local") {
      const d=new Date(row[key]*1000);
      input.value=Number.isFinite(d.getTime())?new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,16):"";
    } else input.value=row[key];
    input.oninput=()=>{
      row[key]=type==="number" ? input.valueAsNumber :
        type==="datetime-local" ? new Date(input.value).getTime()/1000 : input.value;
      change();
    };
    return caption(captionText,input);
  }
  function select(row,key,title,options,change=()=>{}) {
    const input=pick(title,options,row[key]);
    input.onchange=()=>{
      row[key]=typeof row[key]==="number" ? Number(input.value) : input.value;
      change();
    };
    return caption(title,input);
  }
  const outfits=p=>(p.equipment||[]).filter(a=>a.kind===1);
  function catalog(state,p) {
    const base=state.items.map(i=>({...i,kind:0}));
    for(const [id,name] of [[1,"Coins"],[2,"FP"],[5,"Gems"]]) if(!base.some(i=>i.id===id)) base.push({id,name,kind:0});
    return [...base,...outfits(p)];
  }
  function reward(items,prize) {
    const item=items.find(a=>a.kind===prize.kind && a.id===prize.id);
    return D("rule-reward",art(prize.kind,prize.id,"sm"),
      E("b","grow",(item?label(item):"#"+prize.id)+" × "+money(prize.amount)),itemBadge(item?.rarity));
  }
  function calendarProgress(calendar, progress) {
    const claimed=progress?.claimed || 0, bar=E("progress");
    bar.max=10;bar.value=claimed;bar.setAttribute("aria-label","Daily rewards received");
    const next=claimed<10?claimed+1:calendar.repeat?1:null;
    const caption=!calendar.enabled?"Paused":!next?"Complete":
      "Day "+next+(progress?.ready===false?" after midnight UTC":" on next entry");
    return D("activity-card session-progress",D("row apart",E("b","","Daily rewards"),tag(caption,calendar.enabled?"ok":"")),
      bar,hint(claimed+" / 10 received"+(calendar.repeat?" · Repeats after day 10":"")));
  }
  function noticeText(entry) {
    const node=D("wrap",entry.description),f=entry.format;
    if(f) {
      node.style.fontWeight=f.bold?"700":"400";
      node.style.fontStyle=f.italic?"italic":"normal";
      node.style.fontSize=({small:"13px",large:"19px"})[f.size] || "15px";
      node.style.fontFamily=({serif:"Georgia, serif",mono:"Consolas, monospace"})[f.font] || "inherit";
      node.style.textDecoration=({underline:"underline","line-through":"line-through"})[f.line] || "none";
      node.style.color=({accent:"var(--accent)",success:"var(--good)",warning:"var(--danger)"})[f.tone] || "var(--ink)";
    }
    return node;
  }
  function welcome(data) {
    if(data.error) return toast(data.error);
    const notes=(data.news||[]).map(n=>D("rule-note",h(n.title,3),noticeText(n)));
    const gifts=(data.gifts||[]).map(g=>D("rule-note",row(art(g.kind,g.id,"sm"),E("b","",g.title),tag("× "+money(g.amount)))));
    if(!data.message && !notes.length && !gifts.length) return;
    show("Welcome back",data.message && D("wrap",data.message),...notes,
      gifts.length?h("Added to your inventory",3):null,...gifts,
      D("row apart",B("Inbox",()=>go("localGifts"),"btn","gift"),B("Continue",()=>dialog.close(),"btn primary angle","check")));
  }

  async function editor(section) {
    const p=await api("profile");
    let state=await call("list"), config=state.config;
    const all=catalog(state,p), stock=state.items, prizes=[...all.filter(i=>i.id>5),...all.filter(i=>i.id<=5)];
    const body=D("rule-body"), nav=D("manager-nav"), status=hint("Saved on this PC"), heading=h("",1);
    const root=D("manager");
    const blankPrize=()=>({kind:0,id:prizes[0].id,amount:1,weight:1});
    let key=sections[section-1] || "draws", active={}, saving=false;
    const stamp=()=>Math.floor(now()/60)*60;
    const make=key=>{
      let id=config[key].length+1, title;
      do { title="New "+singular[key]+" "+id++; }
      while (config[key].some(entry=>entry.title===title));
      const prize={title,kind:0,id:prizes[0].id,amount:1};
      if(key==="draws") return {title,currency:"points",cost:0,prizes:[blankPrize()]};
      if(key==="gifts") return {...prize,repeat:"manual"};
      if(key==="offers") return {...prize,currency:"coins",cost:100,cooldown:0};
      return {title,description:"",start:stamp(),days:7,...(key==="events" ?
        {goal:"cleared",target:1,item:prizes[0].id,amount:1} : key==="contests"?{character:0,limit:5}:{})};
    };
    const reset=B("Discard",()=>confirm("Discard changes?","Reload all sections from your last save.","Discard",()=>{
      dirty(false);dialog.close();return go("advanced");
    }),"btn","undo");
    const save=B("Save changes",async()=>{
      if(saving) return;
      saving=true;root.inert=true;status.textContent="Saving…";
      try {
        const response=await call("save",{revision:state.revision,config});
        Object.assign(state,response);
        config=state.config;
        changed(false); paint(); toast("Offline settings saved.");
      } catch(e) {changed();throw e;}
      finally {saving=false;root.inert=false;}
    },"btn primary angle","check");
    function changed(value=true) {
      dirty(value);
      save.disabled=reset.disabled=!value;
      status.textContent=value?"Unsaved changes":"Saved on this PC";
      status.classList.toggle("changed",value);
      body.querySelectorAll(".send-gift").forEach(b=>b.disabled=value);
    }
    changed(false);
    body.addEventListener("input",event=>{if(event.target.type!=="search")changed();});
    body.addEventListener("change",event=>{if(event.target.type!=="search")changed();});
    function note(text) {return D("rule-info",icon("info"),hint(text));}
    function removeEntry(index) {
      const current=config[key][index];
      confirm("Delete "+singular[key]+"?",current.title+" will be removed when you save changes. Existing rewards stay in your inventory.","Delete",()=>{
        config[key].splice(index,1);active[key]=Math.max(0,index-1);
        dialog.close();changed();paint();
      },"danger");
    }
    function shop() {
      const selected=new Set(config.stock || stock.map(i=>i.id));
      const search=field("Find an item or ID","search",80);
      const list=D("rule-stock"), count=E("b");
      function update() {
        config.stock=selected.size===stock.length?null:[...selected];
        count.textContent=selected.size+" / "+stock.length;
      }
      function paint() {
        const query=search.value.toLowerCase().trim();
        list.replaceChildren();
        for (const i of stock.filter(i=>(i.name+" "+i.id).toLowerCase().includes(query))) {
          const check=E("input");
          check.type="checkbox"; check.checked=selected.has(i.id);
          check.onchange=()=>{if (check.checked) selected.add(i.id); else selected.delete(i.id); update();};
          list.append(E("label","rule-item",check,art(0,i.id,"sm"),D("grow",E("b","",i.name),hint("#"+i.id))));
        }
        if(!list.children.length) list.append(hint("No matching items."));
        watch(list);
      }
      search.oninput=paint;
      body.replaceChildren(hint("Checked items appear next time you open the in-game offline Coin Shop. Your inventory stays intact."),
        D("row apart",search,count,row(B("All",()=>{stock.forEach(i=>selected.add(i.id)); update();changed();paint();}),
        B("Clear",()=>{selected.clear(); update();changed();paint();}))),list);
      update();paint();
    }
    function prizeFields(entry,id="id",weighted=false) {
      const area=D("prize-fields");
      function render() {
        const types={0:"Item"};
        if(outfits(p).length) types[1]="Outfit";
        const type=pick("Type",types,entry.kind || 0);
        const choices=prizes.filter(i=>i.kind===(entry.kind || 0));
        const options=Object.fromEntries(choices.map(i=>[i.id,label(i)]));
        const image=art(entry.kind || 0,entry[id],"sm");
        type.onchange=()=>{
          entry.kind=Number(type.value);
          entry[id]=prizes.find(i=>i.kind===entry.kind).id;entry.amount=1;
          render();watch(area);
        };
        area.replaceChildren(image,caption("Type",type),select(entry,id,"Reward",options,()=>{
          area.firstChild.replaceWith(art(entry.kind || 0,entry[id],"sm"));watch(area);
        }),bind(entry,"amount","Amount","number",entry.kind?99:999999999));
        const input=area.querySelector('[aria-label="Reward"]');
        const tooltip=()=>input.title=options[entry[id]]+" · #"+entry[id];
        input.addEventListener("change",tooltip);tooltip();
        if(weighted) area.append(bind(entry,"weight","Weight","number",1000000));
      }
      render();return area;
    }
    function drawRules(entry,root) {
      entry.limit??=0;entry.period??="daily";
      root.append(D("rule-four",select(entry,"currency","Currency",currency),
        bind(entry,"cost","Cost per draw","number",999999999,0),
        bind(entry,"limit","Limit (0 for unlimited)","number",999999999,0),
        select(entry,"period","Limit period",{daily:"Daily · UTC",lifetime:"Lifetime"})));
      const list=D("rule-prizes");
      function rates() {
        const sum=entry.prizes.reduce((n,r)=>n+r.weight,0);
        [...list.children].forEach((el,i)=>el.querySelector(".rule-rate").textContent=
          sum ? (entry.prizes[i].weight*100/sum).toFixed(2)+"%" : "—");
      }
      function paintPrizes() {
        list.replaceChildren();
        entry.prizes.forEach((prize,index)=>{
          const remove=iconButton("Remove prize","trash",()=>{
            entry.prizes.splice(index,1);changed();paintPrizes();
          },"btn");
          remove.disabled=entry.prizes.length===1;
          list.append(D("rule-prize",prizeFields(prize,"id",true),E("b","rule-rate"),remove));
        });
        rates();watch(list);
      }
      list.oninput=rates;
      root.append(D("row apart",h("Prize pool",3),B("Add prize",()=>{
        if(entry.prizes.length>=64) throw Error("A draw supports 64 prizes.");
        const next=prizes.find(a=>!entry.prizes.some(b=>a.kind===b.kind && a.id===b.id));
        if(!next) throw Error("All available prizes have been added.");
        entry.prizes.push({...blankPrize(),kind:next.kind,id:next.id});changed();paintPrizes();
      },"btn","plus")),list,note("Each chance equals its weight divided by the total weight. A price of zero makes the draw free."));
      paintPrizes();
    }
    function dailyRewards() {
      // Older configurations stay untouched until a control is edited.
      const defaults=stock.filter(item=>item.id>5);
      const calendar=config.calendar || {enabled:false,repeat:false,days:Array.from({length:10},
        (_,i)=>({kind:0,id:defaults.length?defaults[i%defaults.length].id:1,amount:1}))};
      const controls=D("rule-form"), preview=D(""), tabs=D("entry-tabs"), form=D("");
      function toggle(name,title) {
        const check=E("input");
        check.type="checkbox";check.checked=calendar[name];
        check.onchange=()=>{calendar[name]=check.checked;};
        return E("label","rule-toggle",check,title);
      }
      function choose(index) {
        active.calendar=index;
        [...tabs.children].forEach((tab,i)=>tab.setAttribute("aria-pressed",i===index));
        form.replaceChildren(prizeFields(calendar.days[index]));
        watch(form);
      }
      calendar.days.forEach((day,i)=>tabs.append(B("Day "+(i+1),()=>choose(i),"entry-tab")));
      controls.append(row(toggle("enabled","Enabled"),toggle("repeat","Repeat after day 10")),
        note("Open the offline game or Player Club to receive one reward per UTC day. Missed days keep your place. Changing a prize restarts the calendar without giving a second reward today."),
        preview,tabs,form);
      const update=()=>{
        config.calendar=calendar;
        preview.replaceChildren(calendarProgress(calendar,state.calendar));
      };
      controls.onchange=controls.oninput=update;
      preview.append(calendarProgress(calendar,state.calendar));
      body.append(controls);choose(active.calendar ?? ((state.calendar?.next || 1)-1));
    }
    function longText(entry,id,title,max=200) {
      const box=E("textarea");
      box.setAttribute("aria-label",title);box.rows=3;box.maxLength=max;box.value=entry[id] || "";
      const left=hint(box.value.length+" / "+max);
      box.oninput=()=>{entry[id]=box.value;left.textContent=box.value.length+" / "+max;};
      return caption(D("row apart",title,left),box);
    }
    function editEntry(entry,index) {
      const form=D("rule-form");
      const title=bind(entry,"title","Title","text",50,1,()=>{
        body.querySelector(".entry-tab[aria-pressed=true]").textContent=entry.title || "Untitled";
      });
      const enabled=E("input"); enabled.type="checkbox";enabled.checked=entry.enabled!==false;
      enabled.onchange=()=>entry.enabled=enabled.checked;
      form.append(D("row apart",E("label","rule-toggle",enabled,"Enabled"),
        B("Delete",()=>removeEntry(index),"btn danger","trash")),title);
      if(key==="draws") drawRules(entry,form);
      else if(key==="offers") {
        entry.reset??="hours";
        const wait=bind(entry,"cooldown","Cooldown (hours)","number",8760,0);
        const sync=()=>wait.hidden=entry.reset!=="hours";
        form.append(prizeFields(entry),D("rule-four",select(entry,"currency","Currency",currency),
          bind(entry,"cost","Price","number",999999999,0),
          select(entry,"reset","Availability",{hours:"After cooldown",daily:"Daily · UTC",weekly:"Mondays · UTC",monthly:"First of month · UTC"},sync),wait),
          note("Set price to zero for free packs and cooldown to zero for unlimited claims. Offers appear in the offline Club Shop."));
        sync();
      } else if(key==="gifts") {
        const send=B("Send now",()=>confirm("Send this gift?",entry.title+" will be added to your offline inventory.","Send",async()=>{
          const response=await call("gift",{revision:state.revision,version:state.version,index});
          state.version=response.inventoryVersion;
          dialog.close();toast("Gift delivered. Check your offline Inbox.");
        }),"btn primary angle send-gift","send");
        send.disabled=!save.disabled || entry.enabled===false;
        form.append(prizeFields(entry),select(entry,"repeat","Delivery",{
          manual:"Send manually",once:"Once on entry",daily:"Daily on entry",weekly:"Every seven days on entry"}),
          note("Automatic gifts arrive when you open the offline game or Player Club. Daily gifts reset at midnight UTC. Save before sending manually."),
          D("row apart",hint("Recipient · "+p.person.name),send));
      } else {
        form.append(longText(entry,"description","Description"),D("rule-two",
          bind(entry,"start","Starts (local time)","datetime-local"),
          bind(entry,"days","Duration (days)","number",365)));
        if(key==="contests" || key==="events") {
          const repeat=E("input");repeat.type="checkbox";repeat.checked=!!entry.recurring;
          repeat.onchange=()=>entry.recurring=repeat.checked;
          form.append(E("label","rule-toggle",repeat,key==="contests"?"Start a fresh ranking after each round":"Allow a new claim each round"));
        }
        if(key==="events") form.append(D("rule-two",
          select(entry,"goal","Milestone",{cleared:"Stages cleared",cards:"Photo cards collected"}),
          bind(entry,"target","Target","number",1000)),prizeFields(entry,"item"),
          note("Includes progress already in your offline save. Each event reward can be claimed once."));
        if(key==="contests") {
          entry.limit??=5;
          form.append(D("rule-two",select(entry,"character","Character",{0:"Any character",
            ...Object.fromEntries((p.characters||[]).map(c=>[c.id,c.name]))}),
            bind(entry,"limit","Maximum entries","number",5)),
            note("The order you select your cards sets the ranking. Editing contest rules starts a fresh ranking."));
        }
        if(key==="news") {
          const f=entry.format??={tone:"normal",size:"normal",font:"default",bold:false,italic:false,line:"none"};
          const preview=D("session-progress");
          const update=()=>preview.replaceChildren(h(entry.title,3),noticeText(entry));
          function style(k,name) {
            const toggle=E("input");
            toggle.type="checkbox";toggle.checked=f[k];toggle.onchange=()=>{f[k]=toggle.checked;update();};
            return E("label","rule-toggle",toggle,name);
          }
          form.addEventListener("input",update);
          form.append(D("rule-four",
            select(f,"font","Font",{default:"Default",serif:"Serif",mono:"Monospace"},update),
            select(f,"size","Size",{small:"Small",normal:"Normal",large:"Large"},update),
            select(f,"tone","Color",{normal:"Default",accent:"Accent",success:"Success",warning:"Warning"},update),
            select(f,"line","Decoration",{none:"None",underline:"Underline","line-through":"Strike"},update)),
            row(style("bold","Bold"),style("italic","Italic")),preview,
            note("Active notices appear on entry to Player Club and in your Inbox."));
          update();
        }
      }
      return form;
    }
    function paint() {
      heading.textContent=names[key];
      nav.replaceChildren();
      for(const k of sections) {
        if(k==="draws" || k==="stock" || k==="welcome") nav.append(E("small","groupname",
          k==="draws"?"Play":k==="stock"?"Shops":"Player"));
        const b=B(D("grow",names[k]),()=>{key=k;paint();},"manager-link",glyph[k]);
        b.dataset.key=k;
        if(k===key)b.setAttribute("aria-current","page");
        if(Array.isArray(config[k]) && k!=="stock") b.append(E("small","",config[k].length));
        nav.append(b);
      }
      body.replaceChildren();
      if(key==="stock") shop();
      else if(key==="calendar") dailyRewards();
      else if(key==="welcome") {
        body.append(longText(config,"welcome","Welcome message",180),
          note("Shown in the game for 15 seconds on entry and when you open Player Club. Leave blank to turn it off."),
          B("Preview",()=>show("Welcome back",D("wrap",config.welcome || "No welcome message."),B("Done",()=>dialog.close(),"btn primary angle")),"btn","chat"));
      } else {
        const entries=config[key]??=[];
        const index=Math.min(active[key] || 0,entries.length-1);
        const tabs=D("entry-tabs");
        entries.forEach((entry,i)=>{
          const tab=B(entry.title,()=>{active[key]=i;paint();},"entry-tab");
          tab.setAttribute("aria-pressed",i===index);
          tabs.append(tab);
        });
        const add=B("Add "+singular[key],()=>{
          entries.push(make(key));active[key]=entries.length-1;changed();paint();
          body.querySelector("[aria-label=Title]")?.select();
        },"btn","plus");
        add.disabled=entries.length>=12;
        body.append(D("rule-bar",tabs,add));
        if(index<0) body.append(D("rule-empty",icon(glyph[key]),h("No "+(key==="inbox"?"messages":key==="shop"?"offers":names[key].toLowerCase())+" yet"),
          hint("Use Add "+singular[key]+" to configure this section.")));
        else body.append(editEntry(entries[index],index));
      }
      watch(body);
    }
    const reload=iconButton("Reload saved settings","refresh",async()=>{
      await api("reloadLocal");await go("advanced");
    },"btn");
    root.append(D("manager-rail",D("manager-brand",icon("layers"),D("",h("Advanced"),hint("Offline session"))),nav),
      D("manager-content",D("manager-head",heading,D("grow"),status,reload,reset,save),D("panel rule-panel",body)));
    paint();
    return [root];
  }

  async function page(key) {
    const p=await api("profile"),state=await call("list"),items=catalog(state,p),config=state.config;
    const route={draws:"localDraws",events:"localEvents",contests:"localContests",inbox:"localGifts",shop:"localShop"}[key];
    const group={inbox:"news",shop:"offers"}[key] || key;
    const configure=B("Advanced",()=>go("advanced",sections.indexOf(group)+1),"btn angle","layers");
    const content=D("activity-cards "+key);
    const heading=D("session-hero",D("grow",row(icon(glyph[key]),E("span","","OFFLINE CLUB")),h(names[key],1),
      E("span","",subtitle[key])),row(iconButton("Refresh","refresh",async()=>{await api("reloadLocal");await go(route);},"btn"),configure));
    function empty() {
      content.append(D("panel rule-empty",icon(glyph[key]),h("No "+(key==="inbox"?"messages":key==="shop"?"offers":names[key].toLowerCase())+" yet"),
        hint("Open Advanced to set up your offline "+names[key].toLowerCase()+".")));
    }
    if(key==="inbox") {
      if(config.welcome) content.append(D("panel rule-note",h("Welcome back"),D("wrap",config.welcome)));
      if(config.calendar?.enabled) {
        const days=D("rule-two");
        config.calendar.days.forEach((day,i)=>days.append(D("row",
          tag("Day "+(i+1)+(i<state.calendar?.claimed?" ✓":""),i<state.calendar?.claimed?"ok":""),
          reward(items,day))));
        content.append(D("panel rule-note",calendarProgress(config.calendar,state.calendar),days));
      }
      const receipts=state.history || [];
      if(receipts.length) content.append(D("panel rule-note",h("Recently received"),...receipts.map(r=>
        D("receipt-row",D("grow",E("b","",r.title),hint(new Date(r.time*1000).toLocaleString())),reward(items,r)))));
    }
    (config[group] || []).forEach((entry,index)=>{
      if(entry.enabled===false) return;
      const duration=86400*entry.days;
      const start=entry.recurring?entry.start+Math.max(0,Math.floor((state.now-entry.start)/duration))*duration:entry.start;
      const end=start+duration,open=state.now>=start && state.now<end;
      if(key==="inbox" && !open) return;
      const card=D("panel activity-card");
      const heading=D("row apart",h(entry.title));
      card.append(heading);content.append(card);
      const run=async(action,extra={})=>{
        const result=await call(action,{revision:state.revision,index,version:state.version,...extra});
        await go(route);
        if(result.prize) show(({draw:"Your draw",buy:"Purchase complete",claim:"Event reward"})[action],
          reward(items,result.prize),hint(result.prize.kind && p.live?"Added to your wardrobe. Refresh the in-game inventory to see it.":"Added to your offline inventory."),
          B("Done",()=>dialog.close(),"btn primary angle","check"));
        else toast("Contest entries saved.");
      };
      if(key==="draws" || key==="shop") {
        const price=entry.cost ? money(entry.cost)+" "+currency[entry.currency] : "Free";
        const pool=D("session-pool");
        if(key==="draws") {
          const sum=entry.prizes.reduce((n,r)=>n+r.weight,0);
          heading.append(tag(entry.prizes.length+(entry.prizes.length===1?" prize":" prizes")));
          for(const prize of entry.prizes) {
            const rate=100*prize.weight/sum;
            const line=E("progress");line.max=100;line.value=rate;
            pool.append(D("session-prize",D("row apart",reward(items,prize),E("b","rate",rate.toFixed(2)+"%")),line));
          }
        } else {
          heading.append(tag(({daily:"Daily",weekly:"Weekly",monthly:"Monthly"})[entry.reset] || (entry.cooldown?entry.cooldown+" h cooldown":"Unlimited")));
          pool.append(reward(items,entry));
        }
        const wait=key==="shop" && state.ready?.[index]>state.now;
        const used=state.drawn?.[index] || 0;
        const limited=key==="draws" && !!entry.limit;
        if(limited) pool.append(hint(used+" / "+entry.limit+" draws · "+(entry.period==="lifetime"?"Lifetime":"Daily UTC")));
        const low=p.wallet?.[entry.currency]<entry.cost;
        const take=B((key==="draws"?"Draw ×1":entry.cost?"Buy":"Claim")+" · "+price,
          ()=>run(key==="draws"?"draw":"buy"),"btn primary angle",glyph[key]);
        take.disabled=!!(low || wait || (limited && used>=entry.limit));
        card.append(pool,D("grow"),D("row apart",hint(wait?"Available "+new Date(state.ready[index]*1000).toLocaleString():
          low?"Insufficient balance":entry.cost?"Balance · "+money(p.wallet?.[entry.currency])+" "+currency[entry.currency]:"No cost"),take));
        return;
      }
      heading.append(tag(open?"Active":state.now<entry.start?"Upcoming":"Ended",open?"ok":""));
      card.append(D("rule-dates",icon("calendar"),hint(fmt(start)+" – "+fmt(end)+(entry.recurring?" · Repeats":""))));
      if(entry.description) card.append(key==="inbox"?noticeText(entry):D("wrap",entry.description));
      if(key==="events") {
        const current=state.progress[entry.goal];
        const claim=B(state.claimed[index]?"Claimed":"Claim reward",()=>run("claim"),"btn primary angle","check");
        claim.disabled=state.claimed[index] || !open || current<entry.target;
        const bar=E("progress");bar.max=entry.target;bar.value=current;
        card.append(D("session-progress",D("row apart",entry.goal==="cards"?"Cards collected":"Stages cleared",
          E("b","rate",money(Math.min(current,entry.target))+" / "+money(entry.target))),bar),
          D("row apart",reward(items,{id:entry.item,amount:entry.amount,kind:entry.kind || 0}),claim));
      } else if(key==="contests") {
        const eligible=albumRows(p).filter(c=>!entry.character || c.characterId===entry.character);
        const limit=entry.limit || 5;
        const current=(state.entries[index] || []).filter(id=>eligible.some(c=>c.id===id));
        const save=B("Save entries",()=>run("enter",{cards:current}),"btn primary angle","check");
        save.disabled=!open;
        const board=D("rule-entries"),counter=hint("");
        const render=()=>{
          board.replaceChildren();
          counter.textContent=current.length+" / "+limit+(limit===1?" entry":" entries · Select in order");
          for(const c of eligible) {
            const at=current.indexOf(c.id);
            if(!open && at<0)continue;
            const enter=B(at<0?"Enter":at===0?"★ 1":"#"+(at+1),()=>{
              if(at<0 && current.length>=limit)throw Error("Choose up to "+limit+" cards.");
              if(at<0)current.push(c.id);else current.splice(at,1);
              render();
            },"btn mini"+(at>=0?" primary":""));
            enter.disabled=!open;
            enter.title=at>=0?"Remove entry":"Enter card";
            const view=B(c.name || "#"+c.id,()=>viewCard(p,eligible,eligible.indexOf(c)),"name");
            board.append(D("contest-pick"+(at>=0?" chosen":""),art(-1,c.characterId,"sm"),D("grow",view,hint("Card #"+c.id)),enter));
          }
          watch(board);
        };
        render();
        card.append(row(icon("camera"),E("b","",p.characters?.find(a=>a.id===entry.character)?.name || "Any character")),
          board,eligible.length?D("row apart",counter,save):hint("No matching personal photo cards."));
      }
    });
    if(!content.children.length)empty();
    return [heading,content];
  }
  return {editor,page,welcome};
};
