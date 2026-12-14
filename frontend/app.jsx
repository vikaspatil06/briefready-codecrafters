function Ring({value}){
  const r=32, c=2*Math.PI*r, off=c-(value/100)*c;
  return (<svg className="ring" viewBox="0 0 80 80"><defs><linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="#4f46e5"/><stop offset="55%" stopColor="#7c3aed"/><stop offset="100%" stopColor="#ec4899"/></linearGradient></defs>
    <circle cx="40" cy="40" r={r} fill="none" stroke="#e5e8f5" strokeWidth="8"/>
    <circle cx="40" cy="40" r={r} fill="none" stroke="url(#ringGrad)" strokeWidth="8" strokeLinecap="round"
      strokeDasharray={c} strokeDashoffset={off} transform="rotate(-90 40 40)" style={{transition:"stroke-dashoffset .6s"}}/>
    <text x="40" y="46" textAnchor="middle" fontSize="17" fontWeight="700" fill="currentColor">{value}%</text>
  </svg>);
}

function Count({value}){
  const [n,setN]=useState(0);
  useEffect(()=>{ let raf; const t0=performance.now();
    const tick=t=>{ const p=Math.min(1,(t-t0)/750); setN(Math.round(value*(1-Math.pow(1-p,3)))); if(p<1) raf=requestAnimationFrame(tick); };
    raf=requestAnimationFrame(tick); return ()=>cancelAnimationFrame(raf);
  },[value]);
  return <span>{n}</span>;
}
function Spark({versions}){
  const pts=(versions||[]).map(v=>Math.max(0,Math.min(100,+v.readiness||0)));
  if(pts.length<2) return null;
  const w=64,h=24,pad=3;
  const xy=pts.map((p,i)=>[pad+i*(w-2*pad)/(pts.length-1), h-pad-(p/100)*(h-2*pad)]);
  const line=xy.map(q=>q[0].toFixed(1)+","+q[1].toFixed(1)).join(" ");
  const last=xy[xy.length-1];
  return (<svg className="spark" width={w} height={h} viewBox={"0 0 "+w+" "+h} role="img"
    aria-label={"Readiness trend "+pts[0]+"% to "+pts[pts.length-1]+"% over "+pts.length+" versions"}>
    <title>{"Readiness trend: "+pts.join("% → ")+"%"}</title>
    <polyline points={line} fill="none" stroke="#7c3aed" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round"/>
    <circle cx={last[0]} cy={last[1]} r="3" fill="#ec4899"/>
  </svg>);
}
function loadHist(){ try{ const rows=JSON.parse(localStorage.getItem("br_hist_v3")||"[]"); if(!Array.isArray(rows)) return []; return rows.filter(h=>h&&typeof h.full==="string"&&h.result).map(h=>({...h,archived:!!h.archived,rateOverride:typeof h.rateOverride==="string"?h.rateOverride.slice(0,9):"",versions:Array.isArray(h.versions)?h.versions.filter(v=>v&&typeof v==="object").slice(-10):[]})); }catch(e){ return []; } }

/* Automatic cost estimate (14 Dec): deterministic, explainable, frontend-only.
   Base ranges are typical Indian freelance ranges per project type, calibrated
   at ₹3,000/day for an experienced freelancer. Confirmed feature signals add
   capped percentages, confirmed-requirement count scales complexity gently,
   readiness drives range width + confidence, and the user's day rate /
   contingency / experience level (card controls) scale the result live. */
const COST_BASE = {
  portfolio:[12000,25000], website:[15000,35000], photography:[15000,35000],
  legal:[18000,40000], ngo:[15000,35000], education:[18000,40000],
  tuition:[18000,40000], daycare_preschool:[18000,40000], driving_school:[18000,40000],
  bakery_cafe:[20000,40000], restaurant:[25000,55000], salon:[20000,45000],
  fitness:[25000,55000], travel:[25000,55000], coaching_institute:[25000,55000],
  hotel_homestay:[25000,55000], catering:[20000,45000], events:[25000,55000],
  florist:[20000,45000], tailoring:[18000,40000], optical:[25000,55000],
  jewellery:[25000,55000], furniture:[25000,55000], real_estate:[35000,75000],
  healthcare:[25000,50000], booking:[25000,50000], ecommerce:[40000,90000],
  grocery:[30000,60000], pharmacy:[35000,75000], mobile_app:[80000,200000],
  logistics:[35000,80000], manufacturing:[30000,70000], construction:[30000,70000],
  automotive:[30000,65000], home_services:[25000,55000], cleaning:[25000,55000],
  mobile_repair:[25000,55000], laundry:[30000,65000], printing:[25000,55000],
  pet_care:[25000,55000], agriculture:[30000,70000], rental_service:[30000,65000],
  packers_movers:[25000,55000]
};
const COST_FEATURES = [
  ["payment", 12, /\b(pay|payment|upi|checkout|razorpay|stripe|card payment)\b|पेमेंट|भुगतान/],
  ["booking", 12, /\b(book|booking|appointment|slot|reservation|schedule)\b|बुकिंग|अपॉइंटमेंट/],
  ["login", 12, /\b(login|log in|sign up|signup|account|accounts|otp)\b/],
  ["admin", 10, /\b(admin|dashboard|manage|upload|staff (can|will)|update (the )?(menu|prices|listings))\b/],
  ["multilingual", 8, /\b(english|hindi|marathi|multilingual|two languages|both languages)\b|हिन्दी|मराठी/],
  ["delivery", 8, /\b(delivery|deliver|pickup|track|tracking|shipment)\b|डिलीवरी/],
  ["catalogue", 8, /\b(menu|catalogue|catalog|listings|products|items and prices|search|filter)\b/],
  ["reminders", 6, /\b(sms|reminder|reminders|notification|notifications|whatsapp reminder)\b/],
  ["whatsapp", 4, /\bwhatsapp\b/],
  ["privacy", 8, /\b(private|privacy|confidential|records|prescription|secure)\b/],
  ["integration", 12, /\b(api|integration|integrate|third[- ]party|google maps|payment gateway)\b/]
];
const COST_FACTOR_LABEL = {
  en:{base:"project type base",payment:"online payment",booking:"booking / slots",login:"login / accounts",admin:"admin / self-managed content",multilingual:"multiple languages",delivery:"delivery / tracking",catalogue:"catalogue / search",reminders:"SMS / reminders",whatsapp:"WhatsApp ordering",privacy:"privacy / records",integration:"integrations",complexity:"confirmed scope size",gaps:"open decisions widen the range"},
  hi:{base:"प्रोजेक्ट प्रकार आधार",payment:"ऑनलाइन पेमेंट",booking:"बुकिंग / स्लॉट",login:"लॉगिन / खाते",admin:"एडमिन / स्वयं प्रबंधन",multilingual:"कई भाषाएँ",delivery:"डिलीवरी / ट्रैकिंग",catalogue:"कैटलॉग / खोज",reminders:"SMS / रिमाइंडर",whatsapp:"WhatsApp ऑर्डर",privacy:"गोपनीयता / रिकॉर्ड",integration:"इंटीग्रेशन",complexity:"तय दायरे का आकार",gaps:"खुले निर्णय सीमा बढ़ाते हैं"},
  mr:{base:"प्रोजेक्ट प्रकार आधार",payment:"ऑनलाइन पेमेंट",booking:"बुकिंग / स्लॉट",login:"लॉगिन / खाती",admin:"एडमिन / स्वतः व्यवस्थापन",multilingual:"अनेक भाषा",delivery:"डिलिव्हरी / ट्रॅकिंग",catalogue:"कॅटलॉग / शोध",reminders:"SMS / आठवणी",whatsapp:"WhatsApp ऑर्डर",privacy:"गोपनीयता / नोंदी",integration:"इंटिग्रेशन",complexity:"निश्चित व्याप्तीचा आकार",gaps:"खुले निर्णय मर्यादा वाढवतात"}
};
function parseClientBudget(result){
  const text = String(result.original_request||"");
  const m = text.match(/budget[^0-9₹]{0,24}(?:rs\.?|inr|₹)?\s*([\d][\d,]*)\s*(?:-|–|to)?\s*([\d][\d,]*)?\s*(k|lakh|lac)?/i)
         || text.match(/(?:spend|within)[^0-9₹]{0,16}(?:rs\.?|₹)?\s*([\d][\d,]*)\s*(?:-|–|to)?\s*([\d][\d,]*)?\s*(k|lakh|lac)?/i);
  const num = (v,unit)=>{ if(!v) return 0; let n=parseFloat(String(v).replace(/,/g,"")); if(unit==="k") n*=1000; if(unit==="lakh"||unit==="lac") n*=100000; return n; };
  if(m){ const lo=num(m[1],m[3]), hi=num(m[2],m[3]); const v=hi>lo?hi:lo; if(v>=3000) return Math.round(v); }
  const money=((result.entities||{}).money||[]).map(x=>{ const mm=String(x).match(/([\d][\d,]*)\s*(k|lakh|lac)?/i); return mm?num(mm[1],mm[2]):0; }).filter(v=>v>=10000);
  return money.length? Math.round(Math.max(...money)) : 0;
}
function estimateCost(result, score, opts){
  const base = COST_BASE[result.project_type] || [20000,45000];
  const confText = (result.confirmed||[]).map(c=>((c.text||"")+" "+(c.evidence||""))).join(" ").toLowerCase();
  const factors = ["base"]; let featPct = 0;
  for(const [key,pct,re] of COST_FEATURES){
    if(key==="login" && /no login|without login|login (is )?not (needed|required)/.test(confText)) continue;
    if(re.test(confText)){ featPct += pct; factors.push(key); }
  }
  featPct = Math.min(30, featPct);
  const confCount = (result.confirmed||[]).length;
  const complexity = 0.92 + Math.min(confCount,20)*0.01;
  if(confCount>=7) factors.push("complexity");
  const missingCount = (result.missing||[]).length;
  if(missingCount>=4) factors.push("gaps");
  const levelMult = {beginner:0.75, experienced:1, expert:1.4}[opts.level] || 1;
  const rateScale = Math.max(0.3, Math.min(3.5, (opts.dayRate||3000)/3000));
  const mid = ((base[0]+base[1])/2) * (1+featPct/100) * complexity * levelMult * rateScale * (1+(opts.contingency||0)/100);
  const width = 0.18 + (score>=75?0.04 : score>=50?0.15 : score>=30?0.25 : 0.22);
  const round500 = v=>Math.max(5000, Math.round(v/500)*500);
  const low = round500(mid*(1-width)), high = round500(mid*(1+width));
  const budget = parseClientBudget(result);
  return { low, high, budget,
    budgetState: !budget? "" : budget<low? "above" : budget>high? "below" : "within",
    confidence: score>=75? "high" : score>=50? "medium" : "low",
    factors: factors.slice(0,5) };
}
function App(){
  const [view,setView]=useState("new");
  const [text,setText]=useState(()=>{ try{ return localStorage.getItem("br_draft")||""; }catch(e){ return ""; } });
  const [result,setResult]=useState(null);
  const [loading,setLoading]=useState(false);
  const [toast,setToast]=useState("");
  const [done,setDone]=useState({});
  const [tone,setTone]=useState("polite");
  const [listening,setListening]=useState(false);
  const [over,setOver]=useState(false);
  const [newItem,setNewItem]=useState({confirmed:"",missing:""});
  const [history,setHistory]=useState(loadHist);
  const [search,setSearch]=useState("");
  const [answers,setAnswers]=useState(()=>{ try{ return localStorage.getItem("br_draft_answers")||""; }catch(e){ return ""; } });
  const [followLoading,setFollowLoading]=useState(false);
  const [followOpen,setFollowOpen]=useState(false);
  const [dark,setDark]=useState(()=>{ const s=localStorage.getItem("br_dark"); return s!==null? s==="1" : window.matchMedia("(prefers-color-scheme: dark)").matches; });
  const [toastAction,setToastAction]=useState(null);
  const [showKeys,setShowKeys]=useState(false);
  const [uiLang,setUiLang]=useState(()=>{ try{ return localStorage.getItem("br_uilang")||"en"; }catch(e){ return "en"; } });
  const [onlyBlocking,setOnlyBlocking]=useState(false);
  const [sampleQ,setSampleQ]=useState("");
  const [cmpA,setCmpA]=useState("");
  const [cmpB,setCmpB]=useState("");
  const [qaAnswers,setQaAnswers]=useState(()=>{ try{ return JSON.parse(localStorage.getItem("br_qa_answers")||"{}"); }catch(e){ return {}; } });
  const [showWhy,setShowWhy]=useState(false);
  const [dupWarn,setDupWarn]=useState(null);
  const [renaming,setRenaming]=useState(null);
  const [renameText,setRenameText]=useState("");
  const [showTour,setShowTour]=useState(false);
  const [qOnly,setQOnly]=useState(null);
  const [histSort,setHistSort]=useState("recent");
  const [histFilter,setHistFilter]=useState("all");
  const [includeArchived,setIncludeArchived]=useState(false);
  const [sampleTag,setSampleTag]=useState("All");
  const [dayRate,setDayRate]=useState(()=>{ try{ return localStorage.getItem("br_day_rate")||""; }catch(e){ return ""; } });
  const [costCont,setCostCont]=useState(()=>{ try{ const v=localStorage.getItem("br_cost_contingency"); return v===null? null : Math.max(0,Math.min(50,parseInt(v,10)||0)); }catch(e){ return null; } });
  const [costLevel,setCostLevel]=useState(()=>{ try{ const v=localStorage.getItem("br_cost_level"); return ["beginner","experienced","expert"].includes(v)? v : "experienced"; }catch(e){ return "experienced"; } });
  const [selected,setSelected]=useState({});
  const [reminderDays,setReminderDays]=useState(()=>{ try{ const v=parseInt(localStorage.getItem("br_reminder_days")||"1",10); return [1,3,7].includes(v)?v:1; }catch(e){ return 1; } });
  const t=STR[uiLang]||STR.en;
  useEffect(()=>{ try{ localStorage.setItem("br_uilang",uiLang); }catch(e){} document.documentElement.lang=uiLang; },[uiLang]);
  const busyRef=useRef(false);
  const toastTimer=useRef(null);
  const recRef=useRef(null);

  useEffect(()=>{ document.body.classList.toggle("dark",dark); localStorage.setItem("br_dark",dark?"1":"0"); },[dark]);
  useEffect(()=>{ try{ text? localStorage.setItem("br_draft",text) : localStorage.removeItem("br_draft"); }catch(e){} },[text]);
  useEffect(()=>{ try{ answers? localStorage.setItem("br_draft_answers",answers) : localStorage.removeItem("br_draft_answers"); }catch(e){} },[answers]);
  useEffect(()=>{ try{ localStorage.setItem("br_qa_answers",JSON.stringify(qaAnswers)); }catch(e){} },[qaAnswers]);
  useEffect(()=>{ try{ dayRate? localStorage.setItem("br_day_rate",dayRate) : localStorage.removeItem("br_day_rate"); }catch(e){} },[dayRate]);
  useEffect(()=>{ try{ costCont===null? localStorage.removeItem("br_cost_contingency") : localStorage.setItem("br_cost_contingency",String(costCont)); }catch(e){} },[costCont]);
  useEffect(()=>{ try{ localStorage.setItem("br_cost_level",costLevel); }catch(e){} },[costLevel]);
  useEffect(()=>{
    function onKey(e){
      const typing=/^(TEXTAREA|INPUT|SELECT)$/.test(document.activeElement.tagName)||document.activeElement.isContentEditable;
      if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){ e.preventDefault(); if(view==="new") analyse(); }
      else if(e.altKey&&["1","2","3"].includes(e.key)){ e.preventDefault(); setView(["new","briefs","samples"][+e.key-1]); }
      else if(e.altKey&&["p","l","r","q"].includes(e.key.toLowerCase())){ e.preventDefault(); if(!result) showToast("Create a brief first — then Alt+P downloads the proposal, Alt+L copies the share link, Alt+Q copies the questions-only link and Alt+R saves a follow-up reminder."); else if(e.key.toLowerCase()==="p") downloadProposal(); else if(e.key.toLowerCase()==="r") downloadReminder(); else if(e.key.toLowerCase()==="q") shareQuestionsLink(); else shareLink(); }
      else if(e.key==="?"&&!typing){ e.preventDefault(); setShowKeys(s=>!s); }
      else if(e.key==="Escape"){ setShowKeys(false); setShowTour(false); }
    }
    addEventListener("keydown",onKey); return ()=>removeEventListener("keydown",onKey);
  });

  // Open a shared brief (#b=...) or a questions-only link (#q=...)
  useEffect(()=>{
    if(location.hash.startsWith("#q=")){
      try{
        const json=JSON.parse(decodeURIComponent(escape(atob(location.hash.slice(3).replace(/-/g,"+").replace(/_/g,"/")))));
        if(json && Array.isArray(json.questions) && json.questions.length){ setQOnly(json); setView("new"); showToast("Questions for the client opened — no brief details shared."); }
        else showToast("That questions link could not be opened.");
      }catch(e){ showToast("That questions link could not be opened."); }
    }
    if(location.hash.startsWith("#b=")){
      try{
        const json=JSON.parse(decodeURIComponent(escape(atob(location.hash.slice(3).replace(/-/g,"+").replace(/_/g,"/")))));
        if(json && json.confirmed){ setResult(json); setView("new"); showToast("Shared brief opened."); }
      }catch(e){ showToast("That share link could not be opened."); }
    }
  },[]);

  function showToast(m,action){
    setToast(m); setToastAction(action||null);
    clearTimeout(toastTimer.current);
    toastTimer.current=setTimeout(()=>{ setToast(""); setToastAction(null); },action?6000:2600);
  }

  function saveHist(req,res,source){
    const prev=history.find(x=>x.full===req);
    const now=new Date();
    const snap={at:now.toISOString(),when:now.toLocaleString("en-IN",{day:"numeric",month:"short",hour:"numeric",minute:"2-digit"}),source:source||"analyse",readiness:res.readiness_score,confirmed:(res.confirmed||[]).length,unclear:(res.unclear||[]).length,missing:(res.missing||[]).length};
    const oldVersions=prev&&Array.isArray(prev.versions)?prev.versions:[];
    const last=oldVersions[oldVersions.length-1];
    const same=last&&last.source===snap.source&&last.readiness===snap.readiness&&last.confirmed===snap.confirmed&&last.unclear===snap.unclear&&last.missing===snap.missing;
    const versions=(same?oldVersions:[...oldVersions,snap]).slice(-10);
    const entry={t:(prev&&prev.customTitle)?prev.t:req.slice(0,44)+(req.length>44?"…":""),customTitle:!!(prev&&prev.customTitle),full:req,result:res,score:res.readiness_score,pinned:!!(prev&&prev.pinned),archived:!!(prev&&prev.archived),rateOverride:(prev&&prev.rateOverride)||"",versions:versions,when:now.toLocaleDateString("en-IN",{day:"numeric",month:"short"})};
    const h=[entry,...history.filter(x=>x.full!==req)].slice(0,12);
    setHistory(h); try{localStorage.setItem("br_hist_v3",JSON.stringify(h));}catch(e){}
  }

  async function analyse(override,force){
    const req=typeof override==="string"? override : text;
    if(busyRef.current) return;
    if(!req.trim()){ showToast("Paste a request first."); return; }
    if(req.length>MAX_CHARS){ showToast("Request is too long — max 8,000 characters."); return; }
    if(!force){
      const dup=history.find(x=>x.full.trim()===req.trim());
      if(dup){ setDupWarn({entry:dup,req:req}); setView("new"); return; }
    }
    setDupWarn(null);
    busyRef.current=true; setLoading(true); setResult(null);
    try{
      const r=await fetch(API+"/analyse",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({request:req})});
      if(!r.ok){ const d=await r.json().catch(()=>({})); showToast(d.detail||"Something went wrong — try again.",{label:"Retry",fn:()=>analyse(req,true)}); }
      else{
        const data=await r.json(); setResult(data); setDone({}); setAnswers(""); saveHist(req,data,"analyse");
        setTimeout(()=>{ const el=document.getElementById("briefResult"); if(el) el.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"}); },80);
      }
    }catch(e){ showToast("Could not reach the server — check your connection.",{label:"Retry",fn:()=>analyse(req,true)}); }
    busyRef.current=false; setLoading(false);
  }

  function combinedAnswers(){
    const parts=[];
    if(answers.trim()) parts.push(answers.trim());
    (result?result.client_questions:[]).forEach(q=>{
      const a=(qaAnswers[q]||"").trim();
      if(a) parts.push("Q: "+q+"\nA: "+a);
    });
    return parts.join("\n\n");
  }
  async function followup(){
    if(busyRef.current) return;
    const combined=combinedAnswers();
    if(!combined){ showToast("Paste the client's answers, or fill an answer box first."); return; }
    busyRef.current=true; setFollowLoading(true);
    try{
      const r=await fetch(API+"/followup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({original_request:result.original_request,answers:combined})});
      if(!r.ok){ const d=await r.json().catch(()=>({})); showToast(d.detail||"Follow-up failed — try again.",{label:"Retry",fn:followup}); busyRef.current=false; setFollowLoading(false); return; }
      const data=await r.json(); setResult(data); setDone({}); setFollowOpen(true); saveHist(result.original_request,data,"follow-up");
      showToast(data.resolved_gaps.length? `Resolved ${data.resolved_gaps.length} gap(s) — readiness ${data.readiness_before}% → ${data.readiness_after}%` : "Answers added — no gaps resolved yet.");
    }catch(e){ showToast("Could not reach the server.",{label:"Retry",fn:followup}); }
    busyRef.current=false; setFollowLoading(false);
  }

  const score = useMemo(()=>{
    if(!result) return 0;
    return result.readiness_score ?? 0;
  },[result]);

  const stats = useMemo(()=>{
    if(!history.length) return null;
    const avg=Math.round(history.reduce((a,h)=>a+h.score,0)/history.length);
    const counts={};
    history.forEach(h=>{(h.result.missing||[]).forEach(m=>counts[m.key]=(counts[m.key]||0)+1);});
    const top=Object.entries(counts).sort((a,b)=>b[1]-a[1])[0];
    const best=Math.max(...history.map(h=>h.score));
    const langs=[...new Set(history.map(h=>LANG_LABEL[h.result.language]||h.result.language))];
    const ready=history.filter(h=>h.score>=75).length;
    return {total:history.length,avg,top:top?top[0].replace(/_/g," "):"—",best,langs:langs.join(" · "),ready,archived:history.filter(h=>h.archived).length};
  },[history]);

  function styledQuestions(){
    if(!result) return [];
    const i18n=result.client_questions_i18n&&result.client_questions_i18n[uiLang];
    if((uiLang==="hi"||uiLang==="mr")&&Array.isArray(i18n)&&i18n.length===result.client_questions.length) return i18n.slice();
    return result.client_questions.map(q=>{
      if(tone==="formal") return "Could you please confirm: " + q.charAt(0).toLowerCase()+q.slice(1);
      if(tone==="short") return q.replace(/^What is the /,"").replace(/\?$/,"?");
      return q;
    });
  }

  function briefText(){
    const qs=styledQuestions();
    const L=["PROJECT BRIEF (draft) — BriefReady"+(briefTitle?" · "+briefTitle:""),"","SUMMARY: "+(result.summary||""),
      "Readiness: "+score+"% · Project type: "+result.project_type+" · Language: "+(LANG_LABEL[result.language]||result.language)+" · Engine: "+result.engine+" ("+result.engine_version+")","",
      "ORIGINAL REQUEST:",'"'+result.original_request+'"',"",
      "CONFIRMED REQUIREMENTS:",...result.confirmed.map(c=>"- "+c.text),
      "","UNCLEAR — TO CONFIRM:",...result.unclear.map(u=>"- "+u.text),
      "","MISSING DECISIONS:",...result.missing.map(m=>"- "+m.question),
      "","NEXT STEPS:",...(result.next_steps||[]).map(s=>"- "+s),
      "","DELIVERABLES CHECKLIST:",...result.deliverables_checklist.map(d=>"[ ] "+d.item),
      "","QUESTIONS FOR THE CLIENT:",...qs.map((q,i)=>(i+1)+". "+q)];
    return L.join("\n");
  }
  function copyAll(){ navigator.clipboard.writeText(briefText()).then(()=>showToast("Full brief copied!")).catch(()=>showToast("Copy failed — select the text manually.")); }
  function copyQs(){ navigator.clipboard.writeText(styledQuestions().map((q,i)=>(i+1)+". "+q).join("\n")).then(()=>showToast("Client questions copied!")).catch(()=>showToast("Copy failed.")); }
  function download(){ const b=new Blob([briefText()],{type:"text/plain"}); const a=document.createElement("a"); a.href=URL.createObjectURL(b); a.download="briefready-brief.txt"; a.click(); showToast("Brief downloaded!"); }
  function briefMarkdown(){
    const qs=styledQuestions();
    return ["# Project Brief (draft) — BriefReady"+(briefTitle?" · "+briefTitle:""),"","**Readiness:** "+score+"% · **Project type:** "+result.project_type.replace(/_/g," ")+" · **Language:** "+(LANG_LABEL[result.language]||result.language),"",
      "## Summary",result.summary||"","",
      "## Original request","> "+String(result.original_request).replace(/\n/g,"\n> "),"",
      "## ✅ Confirmed requirements",...result.confirmed.map(c=>"- "+c.text+"  \n  _Evidence: \""+c.evidence+"\"_"),
      "","## ⚠️ Unclear — to confirm",...result.unclear.map(u=>"- "+u.text),
      "","## ❓ Missing decisions",...result.missing.map(m=>"- "+m.question),
      "","## Deliverables checklist",...result.deliverables_checklist.map(d=>"- [ ] "+d.item),
      "","## Questions for the client",...qs.map((q,i)=>(i+1)+". "+q),
      "","---","_Generated with BriefReady — nothing was invented; every confirmed item quotes the client's own words._"].join("\n");
  }
  function downloadMd(){ const b=new Blob([briefMarkdown()],{type:"text/markdown"}); const a=document.createElement("a"); a.href=URL.createObjectURL(b); a.download="briefready-brief.md"; a.click(); showToast("Markdown brief downloaded — paste it into Notion, Docs or GitHub."); }
  function downloadJson(){ const b=new Blob([JSON.stringify(result,null,2)],{type:"application/json"}); const a=document.createElement("a"); a.href=URL.createObjectURL(b); a.download="briefready-brief.json"; a.click(); showToast("Brief JSON downloaded."); }
  function downloadProposal(){
    const est=result.effort_estimate;
    const rate=parseFloat((currentEntry&&currentEntry.rateOverride)||dayRate);
    const costOk=est&&isFinite(rate)&&rate>0&&rate<=1000000;
    const L=["PROJECT PROPOSAL (draft)"+(briefTitle?" — "+briefTitle:""),"",
      "Summary: "+(result.summary||""),"",
      "What we understood (confirmed):",...(result.confirmed.length?result.confirmed.map(c=>"- "+c.text):["- To be confirmed together."]),"",
      "Still to decide:",...(result.missing.length?result.missing.map(m=>"- "+m.question):["- Nothing — every decision is covered."]),"",
      ...(est?["Indicative effort: "+est.low_days+"–"+est.high_days+" working days (includes "+est.contingency_percent+"% contingency for open points; confidence: "+est.confidence+"). This is a planning range, not a final quote.",""]:[]),
      ...(costEst?["Estimated cost: ₹"+costEst.low.toLocaleString("en-IN")+" – ₹"+costEst.high.toLocaleString("en-IN")+" ("+costEst.confidence+" confidence, includes "+contVal+"% contingency). Estimate only — not a quote. Final price depends on confirmed scope.",""]:[]),
      ...(costOk?["Indicative cost range: ₹"+Math.round(est.low_days*rate).toLocaleString("en-IN")+" – ₹"+Math.round(est.high_days*rate).toLocaleString("en-IN")+" at ₹"+rate.toLocaleString("en-IN")+"/day (includes "+est.contingency_percent+"% contingency). Indicative only — not a quote; taxes and third-party costs excluded.",""]:[]),
      "Next steps:",...(result.next_steps||[]).map(s=>"- "+s),"",
      "Prepared with BriefReady from your own request — nothing was invented; every confirmed item quotes your words."];
    const b=new Blob([L.join("\n")],{type:"text/plain"}); const a=document.createElement("a");
    a.href=URL.createObjectURL(b); a.download="briefready-proposal.txt"; a.click();
    showToast("Client-ready proposal downloaded.");
  }
  function setBriefRate(v){
    if(!result) return;
    const h=history.map(x=>x.full===result.original_request?{...x,rateOverride:v}:x);
    setHistory(h); try{localStorage.setItem("br_hist_v3",JSON.stringify(h));}catch(e){}
  }
  function downloadReminder(){
    if(!result) return;
    const esc=s=>String(s||"").replace(/\\/g,"\\\\").replace(/;/g,"\\;").replace(/,/g,"\\,").replace(/\n/g,"\\n");
    const pad=n=>String(n).padStart(2,"0");
    const days=[1,3,7].includes(reminderDays)?reminderDays:1;
    const start=new Date(); start.setDate(start.getDate()+days); start.setHours(10,0,0,0);
    const end=new Date(start.getTime()+30*60000);
    const local=d=>d.getFullYear()+pad(d.getMonth()+1)+pad(d.getDate())+"T"+pad(d.getHours())+pad(d.getMinutes())+"00";
    const stamp=new Date().toISOString().replace(/[-:]/g,"").split(".")[0]+"Z";
    const qs=styledQuestions();
    const desc="Follow up on this BriefReady brief ("+score+"% ready)."+(qs.length?"\n\nQuestions still open:\n"+qs.map((q,i)=>(i+1)+". "+q).join("\n"):"\n\nNo open questions — brief is ready to work from.");
    const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//BriefReady//Follow-up reminder//EN","BEGIN:VEVENT",
      "UID:briefready-"+Date.now()+"@briefready","DTSTAMP:"+stamp,"DTSTART:"+local(start),"DTEND:"+local(end),
      "SUMMARY:"+esc("Follow up: "+(briefTitle||result.summary||"client brief")),
      "DESCRIPTION:"+esc(desc),
      "BEGIN:VALARM","TRIGGER:-PT15M","ACTION:DISPLAY","DESCRIPTION:"+esc("BriefReady follow-up in 15 minutes"),"END:VALARM",
      "END:VEVENT","END:VCALENDAR"];
    const b=new Blob([lines.join("\r\n")+"\r\n"],{type:"text/calendar"});
    const a=document.createElement("a"); a.href=URL.createObjectURL(b);
    a.download="briefready-followup-reminder.ics"; a.click();
    showToast("Reminder saved for "+(days===1?"tomorrow":days===3?"in 3 days":"in 1 week")+" 10:00 AM — open the .ics file to add it to your calendar.");
  }
  function exportAllHistory(){ const b=new Blob([JSON.stringify(history,null,2)],{type:"application/json"}); const a=document.createElement("a"); a.href=URL.createObjectURL(b); a.download="briefready-briefs-backup.json"; a.click(); showToast("Backup of "+history.length+" brief(s) downloaded."); }
  function importHistory(f){ if(!f) return; const rd=new FileReader(); rd.onload=()=>{ try{ const data=JSON.parse(String(rd.result||"")); const rows=Array.isArray(data)?data:[]; const valid=rows.filter(h=>h&&typeof h.full==="string"&&h.result&&typeof h.result==="object"); if(!valid.length){ showToast("That file has no BriefReady briefs in it."); return; } const clean=valid.map(h=>({...h,archived:!!h.archived,rateOverride:typeof h.rateOverride==="string"?h.rateOverride.slice(0,9):"",versions:Array.isArray(h.versions)?h.versions.filter(v=>v&&typeof v==="object").slice(-10):[]})); const merged=[...clean,...history.filter(h=>!clean.some(v=>v.full===h.full))].slice(0,12); setHistory(merged); try{localStorage.setItem("br_hist_v3",JSON.stringify(merged));}catch(e){} showToast("Imported "+valid.length+" brief(s) — "+merged.length+" total in My briefs."); }catch(e){ showToast("Could not read that backup file."); } }; rd.readAsText(f); }
  function copyAnswerForm(){
    const intro=uiLang==="hi"?"नमस्ते! अपने प्रोजेक्ट ब्रीफ़ को अंतिम रूप देने के लिए, कृपया हर सवाल के नीचे जवाब दें:"
      :uiLang==="mr"?"नमस्कार! तुमच्या प्रोजेक्ट ब्रीफला अंतिम रूप देण्यासाठी, कृपया प्रत्येक प्रश्नाखाली उत्तर द्या:"
      :"Hi! To finalise your project brief, please reply below each question:";
    const label=uiLang==="hi"?"आपका जवाब:":uiLang==="mr"?"तुमचे उत्तर:":"Your answer:";
    const lines=[intro,""];
    styledQuestions().forEach((q,i)=>{ lines.push((i+1)+". "+q); lines.push("   "+label+" "); lines.push(""); });
    navigator.clipboard.writeText(lines.join("\n"))
      .then(()=>showToast("Answer form copied — paste it into WhatsApp or email, then drop the replies into the follow-up round."))
      .catch(()=>showToast("Copy failed."));
  }
  function copyOne(q){ navigator.clipboard.writeText(q).then(()=>showToast("Question copied!")).catch(()=>showToast("Copy failed.")); }
  function whatsapp(){ window.open("https://wa.me/?text="+encodeURIComponent(styledQuestions().map((q,i)=>(i+1)+". "+q).join("\n"))," _blank"); }
  function emailIt(){ location.href="mailto:?subject="+encodeURIComponent("Quick questions to finalise your project brief")+"&body="+encodeURIComponent(styledQuestions().map((q,i)=>(i+1)+". "+q).join("\n")); }

  function downloadImage(){
    try{
      const c=document.createElement("canvas"); c.width=1200; c.height=630;
      const x=c.getContext("2d");
      const g=x.createLinearGradient(0,0,1200,630);
      g.addColorStop(0,"#312e81"); g.addColorStop(.55,"#7c3aed"); g.addColorStop(1,"#ec4899");
      x.fillStyle=g; x.fillRect(0,0,1200,630);
      x.fillStyle="rgba(255,255,255,.14)"; x.beginPath(); x.arc(1060,60,240,0,7); x.fill();
      x.beginPath(); x.arc(80,600,200,0,7); x.fill();
      const wrap=(txt,max)=>{ const words=String(txt||"").split(/\s+/); const lines=[]; let cur="";
        words.forEach(w=>{ if((cur+" "+w).trim().length>max){ lines.push(cur.trim()); cur=w; } else cur+=" "+w; });
        if(cur.trim()) lines.push(cur.trim()); return lines; };
      x.fillStyle="#fff"; x.font="700 34px Inter, sans-serif";
      x.fillText("✦ BriefReady — Project Brief",64,84);
      x.font="700 52px Inter, sans-serif";
      wrap(briefTitle||result.summary||"Project brief",34).slice(0,2)
        .forEach((ln,i)=>x.fillText(ln,64,168+i*62));
      x.font="800 120px Inter, sans-serif"; x.fillText(score+"%",64,430);
      x.font="600 30px Inter, sans-serif";
      x.fillText("brief readiness · "+String(result.project_type).replace(/_/g," ")+" · "+(LANG_LABEL[result.language]||result.language),64,482);
      x.font="500 28px Inter, sans-serif";
      x.fillText("✅ "+result.confirmed.length+" confirmed    🟠 "+result.unclear.length+" unclear    ❓ "+result.missing.length+" missing",64,540);
      const blockers=(quote&&quote.blockers)||[];
      x.font="600 27px Inter, sans-serif";
      x.fillText(blockers.length? "⛔ Blocking: "+blockers.map(b=>b.replace(/_/g," ")).join(", ")
                                 : "✅ Safe to quote from this brief",64,586);
      c.toBlob(b=>{ if(!b){ showToast("Image export failed in this browser."); return; }
        const a=document.createElement("a"); a.href=URL.createObjectURL(b);
        a.download="briefready-brief-card.png"; a.click();
        showToast("Image card downloaded — share it on WhatsApp or social media."); },"image/png");
    }catch(e){ showToast("Image export failed in this browser."); }
  }
  function splitAnswers(){
    const lines=answers.split(/\n+/).map(s=>s.trim()).filter(Boolean);
    const found={}; let seq=0;
    lines.forEach(ln=>{
      let m=ln.match(/^(\d+)[.)]\s*(?:your answer\s*:\s*)?(.+)$/i);
      if(m && +m[1]>=1 && +m[1]<=result.client_questions.length){ found[result.client_questions[+m[1]-1]]=m[2].trim(); return; }
      m=ln.match(/^(?:a|answer|your answer|आपका जवाब|तुमचे उत्तर)\s*:\s*(.+)$/i);
      if(m && seq<result.client_questions.length){ found[result.client_questions[seq]]=m[1].trim(); seq++; }
    });
    const n=Object.keys(found).length;
    if(!n){ showToast("No numbered replies found — paste replies like \"1. Budget is Rs 40,000\" or \"Your answer: …\"."); return; }
    setQaAnswers({...qaAnswers,...found});
    showToast("Split "+n+" pasted repl"+(n===1?"y":"ies")+" into the answer boxes above — check them, then update the brief.");
  }

  function printProposal(){
    document.body.classList.add("print-proposal");
    const clean=()=>{ document.body.classList.remove("print-proposal"); window.removeEventListener("afterprint",clean); };
    window.addEventListener("afterprint",clean);
    setTimeout(()=>window.print(),60);
    setTimeout(clean,4000);
  }
  function printQuestions(){
    document.body.classList.add("print-questions");
    const clean=()=>{ document.body.classList.remove("print-questions"); window.removeEventListener("afterprint",clean); };
    window.addEventListener("afterprint",clean);
    setTimeout(()=>window.print(),60);
    setTimeout(clean,4000);
  }
  function shareLink(){
    try{
      const payload=btoa(unescape(encodeURIComponent(JSON.stringify({...result,_title:briefTitle})))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
      const url=location.origin+location.pathname+"#b="+payload;
      if(url.length>6000){ showToast("Brief is too long for a share link — use Download instead."); return; }
      navigator.clipboard.writeText(url).then(()=>showToast("Share link copied — opens this exact brief, no account needed.")).catch(()=>{ prompt("Copy this share link:",url); });
    }catch(e){ showToast("Could not build a share link."); }
  }

  function shareQuestionsLink(){
    try{
      const payload=btoa(unescape(encodeURIComponent(JSON.stringify({qonly:1,title:briefTitle,questions:styledQuestions(),lang:uiLang})))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
      const url=location.origin+location.pathname+"#q="+payload;
      if(url.length>6000){ showToast("Too many questions for a link — use Copy answer form instead."); return; }
      navigator.clipboard.writeText(url).then(()=>showToast("Questions-only link copied — the client sees only the questions, not your brief.")).catch(()=>{ prompt("Copy this questions-only link:",url); });
    }catch(e){ showToast("Could not build a questions link."); }
  }
  function healthOf(h){
    const flags=(h.result&&h.result.risk_flags)||[];
    const why=flags.length? flags.map(f=>(RISK_LABEL_I18N[uiLang]||RISK_LABEL)[f]||RISK_LABEL[f]||f.replace(/_/g," ")).join(" · ") : "No risk flags";
    if(h.score>=75 && flags.length===0) return [t.healthGood,"good",why];
    if(h.score<40 || flags.includes("urgent_without_date") || flags.length>=3) return [t.healthRisk,"low",why];
    return [t.healthWarn,"mid",why];
  }
  async function trySampleFollowup(k){
    setText(EXAMPLES[k]); setView("new");
    await analyse(EXAMPLES[k],true);
    setAnswers(SAMPLE_FOLLOWUPS[k]);
    setFollowOpen(true); showToast("Sample client answers loaded in the follow-up section — click Update brief to watch readiness rise.");
    setTimeout(()=>{ const el=document.querySelector(".followup"); if(el) el.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"}); },120);
  }

  function toggleMic(){
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if(!SR){ showToast("Voice input not supported in this browser."); return; }
    if(listening){ recRef.current && recRef.current.stop(); setListening(false); return; }
    const rec=new SR(); rec.lang=uiLang==="hi"?"hi-IN":uiLang==="mr"?"mr-IN":"en-IN"; rec.interimResults=false;
    rec.onresult=e=>{ setText(t=>(t?t+" ":"")+e.results[0][0].transcript); };
    rec.onend=()=>setListening(false);
    rec.onerror=()=>{ setListening(false); showToast("Voice input failed — try typing instead."); };
    recRef.current=rec; try{ rec.start(); setListening(true); }catch(e){ showToast("Voice input failed — try typing instead."); }
  }

  function onFile(f){
    if(!f) return;
    if(f.size>200000){ showToast("File is too large (max ~200 KB of text)."); return; }
    const rd=new FileReader(); rd.onload=()=>{ const t=String(rd.result||""); if(t.length>MAX_CHARS){ showToast("File text is too long — max 8,000 characters."); } else setText(t); }; rd.readAsText(f);
  }

  function addCustom(kind){
    const v=newItem[kind].trim(); if(!v||!result) return;
    const r={...result};
    if(kind==="confirmed"){ r.confirmed=[...r.confirmed,{text:v,evidence:"added by you"}]; r.deliverables_checklist=[...r.deliverables_checklist,{item:v,done:false}]; }
    else { r.missing=[...r.missing,{key:"custom",question:v}]; r.client_questions=[...r.client_questions,v];
      if(r.client_questions_i18n){ r.client_questions_i18n={hi:[...(r.client_questions_i18n.hi||[]),v],mr:[...(r.client_questions_i18n.mr||[]),v]}; } }
    setResult(r); setNewItem({...newItem,[kind]:""}); showToast("Added!");
  }
  function removeItem(kind,i){
    const prev=result;
    const r={...result}; r[kind]=r[kind].filter((_,j)=>j!==i);
    if(kind==="missing"&&i<result.client_questions.length){
      r.client_questions=result.client_questions.filter((_,j)=>j!==i);
      if(result.client_questions_i18n){ r.client_questions_i18n={hi:(result.client_questions_i18n.hi||[]).filter((_,j)=>j!==i),mr:(result.client_questions_i18n.mr||[]).filter((_,j)=>j!==i)}; }
    }
    setResult(r);
    showToast("Removed.",{label:"Undo",fn:()=>setResult(prev)});
  }
  function saveRename(h){
    const title=renameText.trim().slice(0,80);
    if(!title){ showToast("Title cannot be empty."); return; }
    const next=history.map(x=>x.full===h.full?{...x,t:title,customTitle:true}:x);
    setHistory(next); try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
    setRenaming(null); showToast("Brief renamed.");
  }
  function togglePin(h){
    const next=history.map(x=>x.full===h.full?{...x,pinned:!x.pinned}:x);
    setHistory(next); try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
  }
  function clearHistory(){
    const prev=history; setHistory([]);
    try{localStorage.removeItem("br_hist_v3");}catch(e){}
    showToast("All briefs cleared.",{label:"Undo",fn:()=>{ setHistory(prev); try{localStorage.setItem("br_hist_v3",JSON.stringify(prev));}catch(e){} }});
  }
  function openHist(h){ setText(h.full); setResult(h.result); setDone({}); setAnswers(""); setView("new"); }
  function deleteHist(i){
    const prev=history;
    const h=history.filter((_,j)=>j!==i); setHistory(h);
    try{localStorage.setItem("br_hist_v3",JSON.stringify(h));}catch(e){}
    showToast("Brief deleted.",{label:"Undo",fn:()=>{ setHistory(prev); try{localStorage.setItem("br_hist_v3",JSON.stringify(prev));}catch(e){} }});
  }
  /* Run 13: merge near-duplicate briefs (same request ignoring case,
     extra spaces and trailing punctuation — e.g. after a backup import).
     Keeps the highest-readiness copy, any pin/custom title/rate override,
     and the union of version snapshots. Undo restores the exact list. */
  const normReq=s=>String(s||"").trim().toLowerCase().replace(/\s+/g," ").replace(/[.!?]+$/,"");
  const dupExtraCount=(()=>{ const seen=new Set(); let extra=0;
    history.forEach(h=>{ const k=normReq(h.full); if(seen.has(k)) extra++; else seen.add(k); });
    return extra; })();
  function mergeDuplicates(){
    const prev=history; const groups=new Map(); const order=[];
    history.forEach(h=>{ const k=normReq(h.full);
      if(!groups.has(k)){ groups.set(k,[]); order.push(k); } groups.get(k).push(h); });
    const merged=order.map(k=>{ const g=groups.get(k); if(g.length===1) return g[0];
      const best=g.slice().sort((a,b)=>(b.score-a.score)||((b.pinned?1:0)-(a.pinned?1:0)))[0];
      const titled=g.find(h=>h.customTitle);
      const rated=g.find(h=>h.rateOverride);
      const vSeen=new Set(); const versions=[];
      g.forEach(h=>(h.versions||[]).forEach(v=>{ const vk=[v.at,v.source,v.readiness,v.confirmed,v.missing].join("|");
        if(!vSeen.has(vk)){ vSeen.add(vk); versions.push(v); } }));
      versions.sort((a,b)=>String(a.at||"").localeCompare(String(b.at||"")));
      return {...best,pinned:g.some(h=>h.pinned),
        t:titled?titled.t:best.t,customTitle:!!titled,
        archived:g.every(h=>h.archived),
        rateOverride:best.rateOverride||(rated?rated.rateOverride:""),
        versions:versions.slice(-10)}; });
    if(merged.length===prev.length){ showToast("No duplicate briefs found."); return; }
    setHistory(merged); try{localStorage.setItem("br_hist_v3",JSON.stringify(merged));}catch(e){}
    showToast("Merged "+(prev.length-merged.length)+" duplicate brief(s) — "+merged.length+" left.",
      {label:"Undo",fn:()=>{ setHistory(prev); try{localStorage.setItem("br_hist_v3",JSON.stringify(prev));}catch(e){} }});
  }

  /* Run 14: bulk-select briefs in My briefs — export or delete several at
     once (delete has Undo). Selection keys on the request text, like pin/
     rename, so it survives sorting/filtering. */
  const selectedList=history.filter(h=>selected[h.full]);
  function toggleSelect(h){ setSelected(s=>{ const n={...s}; if(n[h.full]) delete n[h.full]; else n[h.full]=1; return n; }); }
  function exportSelected(){
    if(!selectedList.length){ showToast("Select at least one brief first."); return; }
    const b=new Blob([JSON.stringify(selectedList,null,2)],{type:"application/json"});
    const a=document.createElement("a"); a.href=URL.createObjectURL(b);
    a.download="briefready-selected-briefs.json"; a.click();
    showToast("Exported "+selectedList.length+" selected brief(s) — importable via Import backup.");
  }
  function deleteSelected(){
    if(!selectedList.length){ showToast("Select at least one brief first."); return; }
    const prev=history; const next=history.filter(h=>!selected[h.full]);
    setHistory(next); setSelected({});
    try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
    showToast("Deleted "+(prev.length-next.length)+" selected brief(s).",
      {label:"Undo",fn:()=>{ setHistory(prev); try{localStorage.setItem("br_hist_v3",JSON.stringify(prev));}catch(e){} }});
  }

  /* Run 15: pin/unpin every selected brief at once. */
  function bulkPin(pin){
    if(!selectedList.length){ showToast("Select at least one brief first."); return; }
    const next=history.map(h=>selected[h.full]?{...h,pinned:pin}:h);
    setHistory(next);
    try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
    showToast((pin?"Pinned ":"Unpinned ")+selectedList.length+" selected brief(s).");
  }

  /* Run 16: archive/unarchive every selected brief at once. Archived
     briefs leave the default list (see filteredHist) but stay saved,
     exportable and one filter away. Selection clears so hidden briefs
     are never acted on unseen. */
  function bulkArchive(arch){
    if(!selectedList.length){ showToast("Select at least one brief first."); return; }
    const next=history.map(h=>selected[h.full]?{...h,archived:arch}:h);
    setHistory(next); setSelected({});
    try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
    showToast((arch?"Archived ":"Unarchived ")+selectedList.length+" selected brief(s)."+(arch?" Find them under the Archived filter.":""));
  }

  /* Run 17: archive/unarchive a single brief from its row. */
  function toggleArchive(h){
    const next=history.map(x=>x.full===h.full?{...x,archived:!x.archived}:x);
    setHistory(next);
    try{localStorage.setItem("br_hist_v3",JSON.stringify(next));}catch(e){}
    showToast(h.archived?"Brief unarchived — back in the main list.":"Brief archived — find it under the Archived filter.");
  }

  const words = text.trim()? text.trim().split(/\s+/).length : 0;
  const archivedCount = history.filter(h=>h.archived).length;
  const filteredHist = history.filter(h=>(histFilter==="archived"?h.archived:(!h.archived||(includeArchived&&search.trim()))&&(histFilter==="all"||(histFilter==="pinned"&&h.pinned)||(histFilter==="ready"&&h.score>=75)||(histFilter==="needs"&&h.score<50)))
      &&(!search.trim()||h.t.toLowerCase().includes(search.toLowerCase())||h.full.toLowerCase().includes(search.toLowerCase())||(h.result.project_type||"").includes(search.toLowerCase())||(h.result.language||"")===search.trim().toLowerCase()))
    .slice().sort((a,b)=> histSort==="score-desc"? (b.score-a.score)||((b.pinned?1:0)-(a.pinned?1:0))
      : histSort==="score-asc"? (a.score-b.score)||((b.pinned?1:0)-(a.pinned?1:0))
      : histSort==="title"? a.t.localeCompare(b.t)
      : (b.pinned?1:0)-(a.pinned?1:0));
  const filteredSamples = Object.keys(EXAMPLES).filter(k=>(sampleTag==="All"||(SAMPLE_TAGS[k]||[]).includes(sampleTag))&&(!sampleQ.trim()||(k+" "+EXAMPLES[k]+" "+(SAMPLE_TAGS[k]||[]).join(" ")).toLowerCase().includes(sampleQ.trim().toLowerCase())));
  const blockingCount = result? result.missing.filter(m=>BLOCKING.includes(m.key)).length : 0;
  const bd = (result && result.readiness_breakdown) || null;
  const settledKeys = bd? (bd.settled||[]) : [];
  const qaFilledCount = result? result.client_questions.filter(q=>(qaAnswers[q]||"").trim()).length : 0;
  const verdict = !result? null : score>=75? ["🟢 Ready to start","The key decisions are in place — confirm the remaining questions and you can begin.","v-ready"]
    : score>=50? ["🟡 Nearly there","A few decisions are still open. Send the client questions below before quoting.","v-nearly"]
    : score>=30? ["🟠 Needs key answers","Important decisions are missing"+(blockingCount?" ("+blockingCount+" blocking)":"")+" — do not start or quote yet.","v-needs"]
    : ["🔴 Too vague yet","Most decisions are still missing. Send the questions below and use the follow-up round when the client replies.","v-vague"];
  const ent = (result && result.entities) || {};
  const facts = [
    ...((ent.dates||[]).map(x=>"📅 "+x)),
    ...((ent.money||[]).map(x=>"💰 "+x)),
    ...((ent.platforms||[]).map(x=>"📱 "+x)),
    ...((ent.emails||[]).map(x=>"✉️ "+x)),
    ...((ent.phones||[]).map(x=>"☎️ "+x)),
    ...((ent.urls||[]).map(x=>"🔗 "+x))
  ];
  const briefTitle = result? (((history.find(h=>h.full===result.original_request)||{}).t) || result._title || "") : "";
  const currentEntry = result? history.find(h=>h.full===result.original_request) : null;
  const briefVersions = currentEntry&&Array.isArray(currentEntry.versions)? currentEntry.versions : [];
  const briefRate = (currentEntry&&currentEntry.rateOverride)||"";
  const rateNum = parseFloat(briefRate||dayRate);
  const costOk = !!(result&&result.effort_estimate&&isFinite(rateNum)&&rateNum>0&&rateNum<=1000000);
  const costLow = costOk? Math.round(result.effort_estimate.low_days*rateNum) : 0;
  const costHigh = costOk? Math.round(result.effort_estimate.high_days*rateNum) : 0;
  const quote = !result? null : (result.quote_readiness || (()=>{
    const blockers=result.missing.filter(m=>BLOCKING.includes(m.key)).map(m=>m.key);
    return {can_quote:!blockers.length&&score>=50&&result.confirmed.length>=3,
            blockers: blockers, scope_items: result.confirmed.length,
            open_questions: result.missing.length, note:""};
  })());
  const autoCont = result&&result.effort_estimate? Math.min(25, Math.round((result.effort_estimate.contingency_percent||0)/2)) : 10;
  const contVal = costCont===null? autoCont : costCont;
  const rateVal = (isFinite(rateNum)&&rateNum>0)? Math.min(10000,Math.max(500,rateNum)) : 3000;
  const costEst = result? estimateCost(result, score, {dayRate:rateVal, contingency:contVal, level:costLevel}) : null;
  useEffect(()=>{ document.title = result? ("BriefReady — "+(briefTitle||score+"% ready")) : "BriefReady — Vague request in, clear brief out"; },[result,briefTitle,score]);
  const cmpAObj = history.find(h=>h.full===cmpA) || history[0];
  const cmpBObj = history.find(h=>h.full===cmpB) || history[1] || history[0];
  const doneCount = result? result.deliverables_checklist.filter((_,i)=>done[i]).length : 0;

  return (<div className="app">
    <aside className="side" aria-label="BriefReady navigation">
      <div className="logo"><span className="logoMark">✦</span><h1>BriefReady</h1></div>
      <p className="tag">CodeCrafters India 2026 · Team Skillzify</p>
      <button className={"navbtn"+(view==="new"?" active":"")} aria-current={view==="new"?"page":undefined} onClick={()=>setView("new")}>✨ {t.newBrief}</button>
      <button className={"navbtn"+(view==="briefs"?" active":"")} aria-current={view==="briefs"?"page":undefined} onClick={()=>setView("briefs")}>📂 {t.myBriefs} ({history.length-archivedCount}{archivedCount?" · 🗄 "+archivedCount:""})</button>
      <button className={"navbtn"+(view==="samples"?" active":"")} aria-current={view==="samples"?"page":undefined} onClick={()=>setView("samples")}>🧪 {t.samples}</button>
      <button className="navbtn" onClick={()=>setShowKeys(true)} aria-label="Keyboard shortcuts">⌨️ {t.shortcuts} <span className="kbd" style={{marginLeft:"auto"}}>?</span></button>
      <button className="navbtn" onClick={()=>setShowTour(true)}>{t.how}</button>
      {view==="briefs" && <input className="search" placeholder="Search briefs…" value={search} onChange={e=>setSearch(e.target.value)}/>}
      {view==="briefs" && <div style={{overflowY:"auto",paddingBottom:10}}>
        {filteredHist.length===0 && <p style={{fontSize:13,color:"#fff",opacity:.94,padding:"8px"}}>{history.length?"No briefs match that search.":"No briefs yet — create your first one."}</p>}
        {filteredHist.map((h,i)=><div className={"histitem"+(h.pinned?" pinned":"")} key={i} onClick={()=>openHist(h)}>
          <button className="x" title="Delete" aria-label={"Delete brief "+h.t} onClick={e=>{e.stopPropagation();deleteHist(history.indexOf(h));}}>✕</button>
          <button className={"x pinbtn"+(h.pinned?" on":"")} title={h.pinned?"Unpin":"Pin to top"} aria-label={(h.pinned?"Unpin ":"Pin ")+h.t} onClick={e=>{e.stopPropagation();togglePin(h);}}>📌</button>
          {h.t}<small>{h.when} · readiness {h.score}%{h.pinned?" · pinned":""}{(h.versions&&h.versions.length>1)?" · 🕘 "+h.versions.length+" versions":""}</small></div>)}
      </div>}
      <div className="foot">No accounts. Nothing you paste is stored on the server — history lives only in your browser.</div>
    </aside>

    <main className="main" id="main" aria-label="BriefReady workspace">
      <div className="topbar">
        <h2>{view==="new"?t.newBrief:view==="briefs"?t.myBriefs:t.sampleTitle}</h2>
        <span className="sp"></span>
        <select className="langsel" aria-label="Interface language" value={uiLang} onChange={e=>setUiLang(e.target.value)}>
          <option value="en">🌐 English</option>
          <option value="hi">🌐 हिन्दी</option>
          <option value="mr">🌐 मराठी</option>
        </select>
        <button className="themebtn" aria-pressed={dark} aria-label="Toggle dark mode" onClick={()=>setDark(!dark)}>{dark?"☀️ Light":"🌙 Dark"}</button>
      </div>

      {view==="samples" && <div className="panel">
        <p style={{marginTop:0}}>Pick a sample to load it into a new brief — including Hindi, Marathi and Hinglish requests.</p>
        <input type="text" aria-label="Search samples" placeholder="🔎 Search samples (e.g. clinic, Hindi, gym)…" value={sampleQ} onChange={e=>setSampleQ(e.target.value)} style={{width:"100%",marginBottom:12}}/>
        <div className="tagfilter" role="group" aria-label="Filter samples by tag">
          <span>Filter by tag:</span>
          {SAMPLE_TAG_FILTERS.map(tag=><button key={tag} className="ghost" aria-pressed={sampleTag===tag} onClick={()=>setSampleTag(tag)}>{tag}</button>)}
          <span>{filteredSamples.length} of {Object.keys(EXAMPLES).length} samples</span>
        </div>
        {filteredSamples.length===0 && <p style={{color:"var(--muted)"}}>No samples match that search and tag — clear the search or pick “All”.</p>}
        {filteredSamples.map(k=><div key={k} style={{marginBottom:14}}>
          <button className="ghost sampleBtn" onClick={()=>{setText(EXAMPLES[k]);setView("new");}}>{k} →</button>
          <button className="ghost sampleBtn" style={{marginLeft:8}} onClick={()=>{setText(EXAMPLES[k]);setView("new");analyse(EXAMPLES[k]);}}>⚡ Analyse now</button>
          {SAMPLE_FOLLOWUPS[k] && <button className="ghost sampleBtn" style={{marginLeft:8}} onClick={()=>trySampleFollowup(k)}>🔄 Try follow-up answers</button>}
          {(SAMPLE_TAGS[k]||[]).map(tag=><span key={tag} className="sampletag">{tag}</span>)}
          <div style={{color:"var(--muted)",fontSize:13.5,marginTop:6}}>{EXAMPLES[k]}</div></div>)}
        <h3 style={{fontFamily:"Sora,Inter,sans-serif",margin:"22px 0 6px"}}>📝 Start from a template</h3>
        <p style={{color:"var(--muted)",fontSize:13.5,marginTop:0}}>A fill-in skeleton that already covers budget, deadline, content and success criteria — replace the [brackets].</p>
        <div className="row" style={{marginTop:6}}>
          {Object.keys(TEMPLATES).map(k=><button key={k} className="ghost sampleBtn" onClick={()=>{setText(TEMPLATES[k]);setView("new");showToast("Template loaded — replace the [brackets].");}}>{k}<span className="sampletag">Template</span></button>)}
        </div>
      </div>}

      {view==="briefs" && <div>
        {stats && <div className="stats">
          <div className="stat"><b>{stats.total}</b><span>Briefs created</span></div>
          <div className="stat"><b>{stats.avg}%</b><span>Average readiness</span></div>
          <div className="stat"><b style={{textTransform:"capitalize"}}>{stats.top}</b><span>Most common missing item</span></div>
          <div className="stat"><b>{stats.best}%</b><span>Best readiness</span></div>
          <div className="stat"><b>{stats.ready}</b><span>Ready to start (75%+)</span></div>
          <div className="stat"><b style={{fontSize:15}}>{stats.langs}</b><span>Languages analysed</span></div>
          <div className="stat"><b>{stats.archived}</b><span>{t.archivedStat}</span></div>
        </div>}
        {history.length>=2 && cmpAObj && cmpBObj && <div className="panel">
          <h3 style={{fontFamily:"Sora,Inter,sans-serif",margin:"0 0 6px"}}>⚖️ Compare briefs</h3>
          <div className="row" style={{marginTop:6}}>
            <select aria-label="First brief to compare" value={cmpAObj.full} onChange={e=>setCmpA(e.target.value)} style={{flex:1,minWidth:180}}>
              {history.map(h=><option key={h.full} value={h.full}>{h.t} ({h.score}%)</option>)}
            </select>
            <b>vs</b>
            <select aria-label="Second brief to compare" value={cmpBObj.full} onChange={e=>setCmpB(e.target.value)} style={{flex:1,minWidth:180}}>
              {history.map(h=><option key={h.full} value={h.full}>{h.t} ({h.score}%)</option>)}
            </select>
          </div>
          <table className="cmp"><tbody>
            <tr><th></th><th>{cmpAObj.t}</th><th>{cmpBObj.t}</th></tr>
            <tr><td>Readiness</td><td><b>{cmpAObj.score}%</b></td><td><b>{cmpBObj.score}%</b>{cmpAObj!==cmpBObj && <span style={{color:"var(--muted)"}}> ({cmpBObj.score-cmpAObj.score>=0?"+":""}{cmpBObj.score-cmpAObj.score} vs first)</span>}</td></tr>
            <tr><td>Confirmed / Unclear / Missing</td><td>{cmpAObj.result.confirmed.length} / {cmpAObj.result.unclear.length} / {cmpAObj.result.missing.length}</td><td>{cmpBObj.result.confirmed.length} / {cmpBObj.result.unclear.length} / {cmpBObj.result.missing.length}</td></tr>
            <tr><td>Project type · Language</td><td>{String(cmpAObj.result.project_type).replace(/_/g," ")} · {LANG_LABEL[cmpAObj.result.language]||cmpAObj.result.language}</td><td>{String(cmpBObj.result.project_type).replace(/_/g," ")} · {LANG_LABEL[cmpBObj.result.language]||cmpBObj.result.language}</td></tr>
            <tr><td>Still missing</td><td>{cmpAObj.result.missing.map(m=>m.key.replace(/_/g," ")).join(", ")||"nothing 🎉"}</td><td>{cmpBObj.result.missing.map(m=>m.key.replace(/_/g," ")).join(", ")||"nothing 🎉"}</td></tr>
          </tbody></table>
        </div>}
        {history.length===0 && <div className="panel empty"><b>No briefs yet</b>Create your first brief and it will appear here with its readiness score.<div className="row" style={{justifyContent:"center"}}><label className="ghost" style={{cursor:"pointer",padding:"10px 18px",borderRadius:12,border:"1px solid var(--line)",fontWeight:600}}>⬆ Import backup<input type="file" accept=".json,application/json" style={{display:"none"}} onChange={e=>{importHistory(e.target.files[0]);e.target.value="";}}/></label></div></div>}
        {history.length>0 && <div className="panel">
          <div style={{display:"flex",gap:10,alignItems:"center",flexWrap:"wrap"}}>
            <span style={{color:"var(--muted)",fontSize:13.5}}>{filteredHist.length} of {history.length} briefs{search.trim()?' matching "'+search.trim()+'"':""}{histSort==="recent"?" · 📌 pinned first":""}</span>
            <select aria-label="Filter briefs" value={histFilter} onChange={e=>setHistFilter(e.target.value)}>
              <option value="all">All briefs</option><option value="pinned">📌 Pinned only</option>
              <option value="ready">🟢 Ready (75%+)</option><option value="needs">🟠 Needs answers (&lt;50%)</option>
              <option value="archived">{t.filterArchived} ({archivedCount})</option>
            </select>
            <select aria-label="Sort briefs" value={histSort} onChange={e=>setHistSort(e.target.value)}>
              <option value="recent">Sort: recent, pinned first</option><option value="score-desc">Sort: readiness high → low</option>
              <option value="score-asc">Sort: readiness low → high</option><option value="title">Sort: title A–Z</option>
            </select>
            {archivedCount>0 && histFilter!=="archived" && <label className="archsearch" style={{display:"inline-flex",gap:6,alignItems:"center",fontSize:13.5,color:"var(--muted)",cursor:"pointer"}} title="Archived briefs matching your search also appear in this list"><input type="checkbox" className="bulkcheck" checked={includeArchived} onChange={e=>setIncludeArchived(e.target.checked)} aria-label={t.includeArchived}/>{t.includeArchived}</label>}
            <span style={{flex:1}}></span>
            {search.trim() && <button className="ghost" onClick={()=>setSearch("")}>Clear search</button>}
            {dupExtraCount>0 && <button className="ghost" onClick={mergeDuplicates} title="Combine briefs whose request text is the same apart from case, spacing or trailing punctuation">{t.mergeDup} ({dupExtraCount})</button>}
            {selectedList.length>0 && <span className="bulkbar" role="group" aria-label="Bulk actions for selected briefs">
              <b>{selectedList.length} {t.selectBriefs.replace("☑ ","")}</b>
              <button className="ghost" onClick={()=>bulkPin(true)}>{t.bulkPin}</button>
              <button className="ghost" onClick={()=>bulkPin(false)}>{t.bulkUnpin}</button>
              <button className="ghost" onClick={()=>bulkArchive(true)}>{t.bulkArchive}</button>
              <button className="ghost" onClick={()=>bulkArchive(false)}>{t.bulkUnarchive}</button>
              <button className="ghost" onClick={exportSelected}>{t.bulkExport}</button>
              <button className="ghost" onClick={deleteSelected}>{t.bulkDelete}</button>
              <button className="ghost" onClick={()=>setSelected({})}>{t.bulkClear}</button>
            </span>}
            {filteredHist.length>1 && <button className="ghost" onClick={()=>{ const n={...selected}; filteredHist.forEach(h=>{n[h.full]=1;}); setSelected(n); }}>{t.bulkAll}</button>}
            <button className="ghost" onClick={exportAllHistory}>⬇ Export backup</button>
            <label className="ghost" style={{cursor:"pointer",padding:"10px 18px",borderRadius:12,border:"1px solid var(--line)",fontWeight:600}}>⬆ Import backup<input type="file" accept=".json,application/json" style={{display:"none"}} onChange={e=>{importHistory(e.target.files[0]);e.target.value="";}}/></label>
            <button className="ghost" onClick={clearHistory}>Clear all</button>
          </div>
          {filteredHist.length===0 && <p style={{color:"var(--muted)"}}>{histFilter==="archived"?"No archived briefs yet — select briefs and choose Archive selected to tuck them away here.":"No briefs match that search."}</p>}
          {filteredHist.map((h,i)=><div key={i} style={{display:"flex",gap:10,alignItems:"center",padding:"10px 0",borderBottom:"1px solid var(--line)"}}>
            <input type="checkbox" className="bulkcheck" checked={!!selected[h.full]} onChange={()=>toggleSelect(h)} aria-label={"Select brief "+h.t} title={t.selectBriefs}/>
            <button className={"pinbtn"+(h.pinned?" on":"")} title={h.pinned?"Unpin":"Pin to top"} aria-label={(h.pinned?"Unpin ":"Pin ")+h.t} onClick={()=>togglePin(h)}>📌</button>
            <div style={{flex:1}}>{renaming===h.full
              ? <span className="renameRow"><input autoFocus aria-label="New brief title" value={renameText} maxLength={80}
                  onChange={e=>setRenameText(e.target.value)}
                  onKeyDown={e=>{ if(e.key==="Enter") saveRename(h); if(e.key==="Escape") setRenaming(null); }}/>
                <button className="ghost" onClick={()=>saveRename(h)}>Save title</button>
                <button className="ghost" onClick={()=>setRenaming(null)}>Cancel</button></span>
              : <b>{h.t}</b>}<div style={{color:"var(--muted)",fontSize:13}}>{h.when} · readiness {h.score}% · {String(h.result.project_type).replace(/_/g," ")}{(h.versions&&h.versions.length)?" · 🕘 "+h.versions.length+" version"+(h.versions.length===1?"":"s")+(h.versions.length>1?" ("+h.versions[0].readiness+"% → "+h.versions[h.versions.length-1].readiness+"%)":""):""}</div></div>
            {h.versions&&h.versions.length>1 && <Spark versions={h.versions}/>}
            {(()=>{ const hb=healthOf(h); return <span className={"healthbadge "+hb[1]} title={hb[2]} aria-label={"Brief health: "+hb[0]+". "+hb[2]}>{hb[0]}</span>; })()}
            {h.archived && <span className="archbadge">{t.archivedBadge}</span>}
            <span className={"scorepill "+(h.score>=75?"good":h.score>=50?"mid":"low")}>{h.score}%</span>
            <button className="ghost" aria-label={"Rename brief "+h.t} onClick={()=>{setRenaming(h.full);setRenameText(h.t);}}>✏️ Rename</button>
            <button className="ghost" aria-label={(h.archived?"Unarchive brief ":"Archive brief ")+h.t} onClick={()=>toggleArchive(h)}>{h.archived?t.unarchiveOne:t.archiveOne}</button>
            <button className="ghost" onClick={()=>openHist(h)}>Open</button>
            <button className="ghost" onClick={()=>deleteHist(history.indexOf(h))}>Delete</button>
          </div>)}
        </div>}
      </div>}

      {view==="new" && <div>
        {qOnly && <div className="panel qonly" role="region" aria-label="Questions for the client">
          <h3 style={{fontFamily:"Sora,Inter,sans-serif",margin:"0 0 6px"}}>❓ Questions for the client{qOnly.title?" — "+qOnly.title:""}</h3>
          <p style={{color:"var(--muted)",fontSize:14,marginTop:0}}>Please answer these so the brief can be completed. Nothing else from the brief is shared in this link.</p>
          <ol>{qOnly.questions.map((q,i)=><li key={i}>{q}</li>)}</ol>
          <div className="row">
            <button onClick={()=>{ const txt=qOnly.questions.map((q,i)=>(i+1)+". "+q+"\nYour answer: ").join("\n\n"); navigator.clipboard.writeText(txt).then(()=>showToast("Answer form copied — fill in your answers and send it back.")).catch(()=>prompt("Copy this answer form:",txt)); }}>📝 Copy answer form</button>
            <button className="ghost" onClick={()=>{ setQOnly(null); try{ history.replaceState(null,"",location.pathname); }catch(e){} }}>Open full BriefReady</button>
          </div>
        </div>}
        <div className="hero">
          <span className="kicker"><i></i> AI brief builder · EN · हिन्दी · मराठी · Hinglish</span>
          <h2>{t.hero1}<br/><span className="grad">{t.hero2}</span></h2>
          <p>{t.heroP}</p>
        </div>
        <div className="panel">
          <textarea aria-label="Client request" value={text} onChange={e=>setText(e.target.value.slice(0,MAX_CHARS+200))} placeholder={t.placeholder}></textarea>
          <div style={{display:"flex",justifyContent:"space-between",fontSize:12.5,color:"var(--muted)",marginTop:6}}>
            <span>{text.length>MAX_CHARS? "⚠️ Over the 8,000-character limit — shorten it before analysing.": words? words+" words · ~"+Math.max(1,Math.round(words/200*60))+"s read":""}</span>
            <span>{text.length} / {MAX_CHARS}</span>
          </div>
          {text.trim().length>20 && <div className="hints" aria-label="Request completeness hints">
            <span>A strong request mentions:</span>
            {HINTS.map(([label,re])=><span key={label} className={"hint"+(re.test(text)?" ok":"")}>{re.test(text)?"✓ ":"○ "}{label}</span>)}
          </div>}
          {text.trim() && <p className="draftnote" style={{margin:"10px 0 0"}}>💾 Draft auto-saved in this browser — a refresh will not lose it. Press <span className="kbd">Ctrl</span>+<span className="kbd">Enter</span> to analyse.</p>}
          <div className={"drop"+(over?" over":"")}
            onDragOver={e=>{e.preventDefault();setOver(true);}} onDragLeave={()=>setOver(false)}
            onDrop={e=>{e.preventDefault();setOver(false);onFile(e.dataTransfer.files[0]);}}>
            📂 Drag & drop a .txt file here, or <label style={{color:"#4f46e5",cursor:"pointer",textDecoration:"underline"}}>browse<input type="file" accept=".txt" style={{display:"none"}} onChange={e=>onFile(e.target.files[0])}/></label>
          </div>
          <div className="row">
            <button onClick={analyse} disabled={loading||!text.trim()||text.length>MAX_CHARS}>{loading?<span><span className="spin"></span>{t.analysing}</span>:t.create}</button>
            <button className={"ghost"+(listening?" mic-on":"")} onClick={toggleMic}>{listening?t.stop:t.voice}</button>
            <select defaultValue="" onChange={e=>{ if(e.target.value){ setText(EXAMPLES[e.target.value]); e.target.value=""; } }}>
              <option value="">Try a sample request…</option>
              {Object.keys(EXAMPLES).map(k=><option key={k} value={k}>{k}</option>)}
            </select>
            {text && <button className="ghost" onClick={()=>{setText("");setAnswers("");setResult(null);showToast("Cleared — draft removed.");}}>{t.clear}</button>}
          </div>
        </div>

        {dupWarn && <div className="card dupwarn" role="alert">
          <p><b>⚠️ You already have a brief for this request</b> — “{dupWarn.entry.t}” ({dupWarn.entry.when}, readiness {dupWarn.entry.score}%). Open the existing brief, or analyse it again for a fresh one.</p>
          <div className="row" style={{margin:0}}>
            <button onClick={()=>{ openHist(dupWarn.entry); setDupWarn(null); }}>📂 Open existing brief</button>
            <button className="ghost" onClick={()=>analyse(dupWarn.req,true)}>Analyse anyway</button>
            <button className="ghost" onClick={()=>setDupWarn(null)}>Dismiss</button>
          </div>
        </div>}
        {loading && <div className="panel"><div className="skel" style={{width:"40%"}}></div><div className="skel"></div><div className="skel"></div><div className="skel" style={{width:"70%"}}></div><p style={{color:"var(--muted)",fontSize:13.5}}>Reading the request and building your brief…</p></div>}

        {result && <div id="briefResult">
          <div className="printhead"><h1>BriefReady — Project Brief (draft){briefTitle?" · "+briefTitle:""}</h1><p>{result.summary} · Readiness {score}%</p></div>
          <div className="stats">
            <div className="stat"><b style={{color:"#16a34a"}}><Count value={result.confirmed.length}/></b><span>Confirmed</span></div>
            <div className="stat"><b style={{color:"#d97706"}}><Count value={result.unclear.length}/></b><span>Unclear</span></div>
            <div className="stat"><b style={{color:"#dc2626"}}><Count value={result.missing.length}/></b><span>Missing decisions</span></div>
            <div className="stat"><b style={{color:"#4f46e5"}}><Count value={result.client_questions.length}/></b><span>Client questions</span></div>
            <div className="stat"><Ring value={score}/><span>Brief readiness</span></div>
            <div className="stat"><b>{result.engine==="ai"?"🤖 AI":"⚙️ Rules"}</b><span>Analysis engine</span></div>
          </div>
          {verdict && <div className={"card verdict "+verdict[2]} role="status">
            <div><b>{verdict[0]}</b><p>{verdict[1]}</p></div>
            <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score} aria-label={"Readiness "+score+" percent"}><i style={{width:score+"%"}}></i></div>
            <b>{score}%</b>
            <button className="ghost whybtn" aria-expanded={showWhy} onClick={()=>setShowWhy(!showWhy)}>{showWhy?"Hide":"Why this score?"}</button>
            {showWhy && <div className="why" style={{flexBasis:"100%"}}>
              <div>Readiness = confirmed ÷ (confirmed + unclear + missing) = {result.confirmed.length} ÷ ({result.confirmed.length} + {result.unclear.length} + {result.missing.length}) = <b>{score}%</b>.</div>
              {settledKeys.length>0 && <div style={{marginTop:6}}>✅ Already settled: {settledKeys.map(k=><span className="chip" key={k}>{k.replace(/_/g," ")}</span>)}</div>}
              {blockingCount>0 && <div style={{marginTop:6}}>🚧 Blocking decisions still missing: {result.missing.filter(m=>BLOCKING.includes(m.key)).map(m=><span className="chip" key={m.key}>{m.key.replace(/_/g," ")}</span>)}</div>}
              {result.unclear.length>0 && <div style={{marginTop:6}}>🟠 {result.unclear.length} unclear point(s) hold the score down until the client clarifies them.</div>}
              {result.missing.length===0 && result.unclear.length===0 && <div style={{marginTop:6}}>🎉 Nothing is missing or unclear — this brief is ready to work from.</div>}
            </div>}
          </div>}

          {costEst && <div className="card costcard">
            <div className="costhead"><h3>💰 {t.estCost}</h3><span className={"healthbadge "+(costEst.confidence==="high"?"good":costEst.confidence==="medium"?"mid":"low")}>{costEst.confidence==="high"?t.estConfHigh:costEst.confidence==="medium"?t.estConfMedium:t.estConfLow} {t.estConfidence}</span></div>
            <div className="costrange">₹{costEst.low.toLocaleString("en-IN")} – ₹{costEst.high.toLocaleString("en-IN")}</div>
            {costEst.budget>0 && <p className="costbudget">{t.estBudget}: <b>₹{costEst.budget.toLocaleString("en-IN")}</b> · {costEst.budgetState==="within"?t.estWithin:costEst.budgetState==="above"?t.estAbove:t.estBelow}</p>}
            <div className="facts"><b>{t.estFactors}:</b>{costEst.factors.map(f=><span className="fact" key={f}>{(COST_FACTOR_LABEL[uiLang]||COST_FACTOR_LABEL.en)[f]||f}</span>)}</div>
            <div className="costcontrols">
              <label className="costctl"><span>{t.dayRate}{dayRate?"":" ("+t.estAuto+" ₹3,000)"}</span>
                <span className="costctlrow"><input type="range" min="500" max="10000" step="100" value={rateVal} aria-label={t.dayRate} onChange={e=>setDayRate(e.target.value)}/>
                <input type="number" min="500" max="10000" step="100" inputMode="numeric" aria-label={t.dayRate} value={dayRate||3000} onChange={e=>setDayRate(e.target.value.slice(0,9))}/></span></label>
              <label className="costctl"><span>{t.estContingency}: <b>{contVal}%</b>{costCont===null?" ("+t.estAuto+")":""}</span>
                <span className="costctlrow"><input type="range" min="0" max="50" step="1" value={contVal} aria-label={t.estContingency} onChange={e=>setCostCont(parseInt(e.target.value,10))}/></span></label>
              <div className="costctl"><span>{t.estLevel}</span>
                <span className="costlevels" role="group" aria-label={t.estLevel}>
                  {[["beginner",t.estBeginner],["experienced",t.estExperienced],["expert",t.estExpert]].map(([v,label])=><button key={v} type="button" className={"ghost"+(costLevel===v?" on":"")} aria-pressed={costLevel===v} onClick={()=>setCostLevel(v)}>{label}</button>)}
                </span></div>
              <button type="button" className="ghost costreset" onClick={()=>{ setDayRate(""); setCostCont(null); setCostLevel("experienced"); }}>{t.estReset}</button>
            </div>
            <p className="costnote" style={{marginTop:10}}>{t.estDisclaimer}</p>
          </div>}

          <div className="card summarycard" style={{marginTop:14}}>
            <h3>📌 {t.summary} <span className="langbadge">{LANG_LABEL[result.language]||result.language}</span> <span className="langbadge" style={{background:"#f0fdf4",color:"#166534"}}>{result.project_type.replace(/_/g," ")}</span></h3>
            <p style={{margin:"0 0 8px"}}>{(uiLang!=="en"&&result.summary_i18n&&result.summary_i18n[uiLang])||result.summary}</p>
            {(()=>{ const steps=(uiLang!=="en"&&result.next_steps_i18n&&result.next_steps_i18n[uiLang])||result.next_steps||[]; return steps.length>0 && <div><b style={{fontSize:13.5}}>{t.nextSteps}:</b><ul style={{margin:"6px 0 0",paddingLeft:20}}>{steps.map((s,i)=><li key={i} style={{fontSize:14}}>{s}</li>)}</ul></div>; })()}
            {facts.length>0 && <div className="facts"><b>🔎 Extracted facts:</b>{facts.map((f,i)=><span className="fact" key={i}>{f}</span>)}</div>}
            {(result.risk_flags||[]).length>0 && <div className="facts" role="status"><b>{t.watchOut}</b>{result.risk_flags.map(f=><span className="fact" key={f}>{(RISK_LABEL_I18N[uiLang]||RISK_LABEL)[f]||RISK_LABEL[f]||f.replace(/_/g," ")}</span>)}</div>}
            {quote && <div className="facts" role="status"><b>🧾 {t.quoteCheck}:</b><span className="fact">{quote.can_quote?t.quoteSafe:t.quoteWait}</span><span className="fact">{quote.scope_items} scope item(s) · {quote.open_questions} open question(s)</span>{(quote.blockers||[]).map(b=><span className="fact" key={b}>🚧 {b.replace(/_/g," ")}</span>)}</div>}
            {result.effort_estimate && <div className="facts" role="status"><b>{t.effort}:</b><span className="fact">{result.effort_estimate.low_days}–{result.effort_estimate.high_days} working days</span><span className="fact">+{result.effort_estimate.contingency_percent}% contingency</span><span className="fact">confidence: {result.effort_estimate.confidence}</span><span style={{color:"var(--muted)",fontSize:12.5}}>{result.effort_estimate.note}</span></div>}
            {result.effort_estimate && <div className="costrow"><b>{t.cost}:</b><label>{t.dayRate}<input type="number" min="0" max="1000000" step="100" inputMode="numeric" aria-label={t.dayRate} placeholder="e.g. 3000" value={dayRate} onChange={e=>setDayRate(e.target.value.slice(0,9))}/></label>{costOk?<span className="fact">₹{costLow.toLocaleString("en-IN")} – ₹{costHigh.toLocaleString("en-IN")}</span>:<span className="costnote">{t.costHint}</span>}{costOk && <span className="costnote">{t.costNote}</span>}{currentEntry && <label>{t.rateBrief}<input type="number" min="0" max="1000000" step="100" inputMode="numeric" aria-label={t.rateBrief} placeholder={dayRate||"e.g. 3000"} value={briefRate} onChange={e=>setBriefRate(e.target.value.slice(0,9))}/></label>}{briefRate && <button className="ghost" style={{padding:"6px 12px",fontSize:12.5}} onClick={()=>setBriefRate("")}>{t.useUsual}</button>}</div>}
            {briefVersions.length>0 && <div className="versions"><b>{t.versionHistory}</b> <span style={{color:"var(--muted)",fontSize:12.5}}>(latest {briefVersions.length} kept, up to 10)</span><div className="vtimeline">{briefVersions.map((v,i)=><span key={i} style={{display:"contents"}}>{i>0 && <span className="varrow" aria-hidden="true">→</span>}<span className="vstep">v{i+1} · {v.source==="follow-up"?"Follow-up":"Analyse"} · {v.readiness}%<small>{v.when||""} · ✅ {v.confirmed} confirmed · ❓ {v.missing} missing</small></span></span>)}</div>
            {briefVersions.length>1 && (()=>{ const a=briefVersions[0],b=briefVersions[briefVersions.length-1];
              const d=(x,y)=>((y-x)>=0?"+":"")+(y-x);
              return <div className="vdiff"><b>{t.versionDiff} (v1 → v{briefVersions.length}):</b> readiness {a.readiness}% → {b.readiness}% ({d(a.readiness,b.readiness)}) · ✅ confirmed {d(a.confirmed,b.confirmed)} · ❓ missing {d(a.missing,b.missing)}</div>; })()}
            </div>}
            {result.request_stats && <p style={{color:"var(--muted)",fontSize:13,margin:"8px 0 0"}}>Request size: {result.request_stats.words} words · {result.request_stats.clauses} clauses{result.request_stats.vague_term_count? " · vague terms: "+result.request_stats.vague_terms.join(", "):" · no vague terms"}</p>}
            {result.readiness_after!==undefined && <div className="resolved" style={{marginTop:10}}>🔄 Follow-up applied — readiness {result.readiness_before}% → {result.readiness_after}%.
              {result.resolved_gaps.length>0 && <div className="stillmissing"><span>✅ Resolved:</span>{result.resolved_gaps.map(g=><span className="chip" key={g}>{g.replace(/_/g," ")}</span>)}</div>}
              {result.resolved_gaps.length===0 && <div>No gaps resolved yet — the answers did not cover a missing decision.</div>}
              {result.missing.length>0 && <div className="stillmissing"><span>⏳ Still missing:</span>{result.missing.map(m=><span className="chip" key={m.key}>{m.key.replace(/_/g," ")}</span>)}</div>}
              {result.missing.length===0 && <div>🎉 Nothing missing — every decision is covered.</div>}
            </div>}
          </div>

          <div className="card originalcard" style={{marginTop:14}}><h3>📩 {t.original}</h3><div className="quote">"{result.original_request}"</div></div>

          <div className="grid">
            <div className="card"><h3><span className="dot" style={{background:"#16a34a"}}></span>{t.confirmed}</h3>
              {result.confirmed.length===0?<p className="ev">Nothing stated clearly yet.</p>:result.confirmed.map((c,i)=>
                <div className="item confirmed" key={i}><button className="del" onClick={()=>removeItem("confirmed",i)}>✕</button><span contentEditable suppressContentEditableWarning>{c.text}</span>{c.confidence!==undefined && <span className="conf">{Math.round(c.confidence*100)}% sure</span>}<div className="ev">Evidence: "{c.evidence}"</div></div>)}
              <div className="addrow"><input type="text" placeholder="Add a confirmed requirement…" value={newItem.confirmed} onChange={e=>setNewItem({...newItem,confirmed:e.target.value})} onKeyDown={e=>e.key==="Enter"&&addCustom("confirmed")}/><button className="ghost" onClick={()=>addCustom("confirmed")}>+ Add</button></div>
            </div>
            <div className="card"><h3><span className="dot" style={{background:"#d97706"}}></span>{t.unclear}</h3>
              {result.unclear.length===0?<p className="ev">No vague wording found.</p>:result.unclear.map((u,i)=>
                <div className="item unclear" key={i}><button className="del" onClick={()=>removeItem("unclear",i)}>✕</button>{u.text}{u.confidence!==undefined && <span className="conf">{Math.round(u.confidence*100)}% sure</span>}<div>{(u.vague_terms||[]).map((t,j)=><span className="chip" key={j}>{t}</span>)}</div></div>)}
            </div>
            <div className="card"><h3><span className="dot" style={{background:"#dc2626"}}></span>{t.missing}
              {blockingCount>0 && <button className="ghost" style={{marginLeft:"auto",padding:"6px 12px",fontSize:12.5}} aria-pressed={onlyBlocking} onClick={()=>setOnlyBlocking(!onlyBlocking)}>{onlyBlocking?"Show all":"🚧 Blocking only ("+blockingCount+")"}</button>}</h3>
              {onlyBlocking && blockingCount===0 && <p className="ev">No blocking decisions missing 🎉</p>}
              {result.missing.length===0?<p className="ev">No gaps detected.</p>:result.missing.map((m,i)=>
                (!onlyBlocking||BLOCKING.includes(m.key)) && <div className="item missing" key={i}><button className="del" onClick={()=>removeItem("missing",i)}>✕</button>{styledQuestions()[i]||m.question}<span className={"prio "+(BLOCKING.includes(m.key)?"blocking":i<4?"important":"normal")}>{BLOCKING.includes(m.key)?"BLOCKING":i<4?"IMPORTANT":"NORMAL"}</span></div>)}
              <div className="addrow"><input type="text" placeholder="Add a missing decision / question…" value={newItem.missing} onChange={e=>setNewItem({...newItem,missing:e.target.value})} onKeyDown={e=>e.key==="Enter"&&addCustom("missing")}/><button className="ghost" onClick={()=>addCustom("missing")}>+ Add</button></div>
            </div>
            <div className="card"><h3>✅ {t.checklist} <span style={{color:"#5b6478",fontWeight:400,fontSize:13}}>(confirmed only{result.deliverables_checklist.length?" · "+doneCount+"/"+result.deliverables_checklist.length+" done":""})</span>
              {doneCount>0 && <button className="ghost" style={{marginLeft:"auto",padding:"6px 12px",fontSize:12.5}} onClick={()=>setDone({})}>↺ Reset ticks</button>}</h3>
              {result.deliverables_checklist.length>0 && <div className="bar" style={{marginBottom:12}}><i style={{width:(doneCount/result.deliverables_checklist.length*100)+"%"}}></i></div>}
              {result.deliverables_checklist.length===0?<p className="ev">No confirmed deliverables yet.</p>:result.deliverables_checklist.map((d,i)=>
                <label className="check" key={i}><input type="checkbox" checked={!!done[i]} onChange={e=>setDone({...done,[i]:e.target.checked})}/><span style={{textDecoration:done[i]?"line-through":"none"}}>{d.item}</span></label>)}
            </div>
          </div>

          <div className="card questionscard" style={{marginTop:14}}><h3>❓ {t.questionsFollowup} <span style={{color:"var(--muted)",fontWeight:400,fontSize:13}}>({styledQuestions().length})</span></h3>
            <p style={{color:"var(--muted)",fontSize:13,margin:"0 0 8px"}}>{t.qLangNote}</p>
            <div className="row" style={{margin:"0 0 10px"}}>
              <span style={{fontSize:13.5,color:"#5b6478"}}>Tone:</span>
              <select aria-label="Question tone" value={tone} onChange={e=>setTone(e.target.value)}>
                <option value="polite">Polite (default)</option>
                <option value="formal">Formal</option>
                <option value="short">Short & direct</option>
              </select>
            </div>
            {styledQuestions().map((q,i)=>
              <div className="check" key={i}><span className="qnum">{i+1}</span><span contentEditable suppressContentEditableWarning>{q}</span><button className="ghost qcopy" title="Copy this question" aria-label={"Copy question "+(i+1)} onClick={()=>copyOne(q)}>⧉</button></div>)}
            <div className="row">
              <button onClick={copyAll}>{t.copyBrief}</button>
              <button className="ghost" onClick={copyQs}>Copy questions</button>
              <button className="ghost" onClick={copyAnswerForm}>📝 Copy answer form</button>
              <button className="ghost" title="Alt+L" onClick={shareLink}>{t.share}</button>
              <button className="ghost" title="Alt+Q" onClick={shareQuestionsLink}>{t.qShare}</button>
              <button className="ghost" onClick={whatsapp}>💬 WhatsApp</button>
              <button className="ghost" onClick={emailIt}>✉️ Email</button>
              <button className="ghost" onClick={download}>⬇ .txt</button>
              <button className="ghost" onClick={downloadMd}>⬇ Markdown</button>
              <button className="ghost" onClick={downloadJson}>⬇ JSON</button>
              <button className="ghost" onClick={downloadImage}>{t.imageCard}</button>
              <button className="ghost" title="Alt+P" onClick={downloadProposal}>{t.proposal}</button>
              <button className="ghost" onClick={()=>window.print()}>🖨 Print / PDF</button>
              <button className="ghost" onClick={printProposal}>{t.proposalPdf}</button>
              <button className="ghost" onClick={printQuestions}>{t.questionsCard}</button>
              <label style={{fontSize:13.5,color:"#5b6478"}}>{t.reminderWhen}
                <select aria-label={t.reminderWhen} value={reminderDays} onChange={e=>{ const v=parseInt(e.target.value,10); setReminderDays(v); try{localStorage.setItem("br_reminder_days",String(v));}catch(err){} }} style={{marginLeft:6}}>
                  <option value={1}>{t.remTomorrow}</option>
                  <option value={3}>{t.rem3}</option>
                  <option value={7}>{t.rem7}</option>
                </select>
              </label>
              <button className="ghost" title="Alt+R" onClick={downloadReminder}>{t.reminder}</button>
            </div>
            <div className="followup" style={{marginTop:16,borderTop:"1px solid var(--line)",paddingTop:14}}>
              <button type="button" className="ghost followToggle" aria-expanded={followOpen} aria-controls="followupBody" onClick={()=>setFollowOpen(!followOpen)}>
                <span>{followOpen?t.followHide:t.followToggle}{qaFilledCount>0?" ("+qaFilledCount+" answered)":""}</span>
                <span className={"chev"+(followOpen?" open":"")} aria-hidden="true">▾</span>
              </button>
              <div id="followupBody" className={"followBody"+(followOpen?" open":"")} aria-hidden={!followOpen}>
                <div className="followInner">
            <p style={{color:"var(--muted)",fontSize:14,marginTop:0}}>Paste the client's replies below, or answer each question in its own box. The brief updates itself: answered gaps move to Confirmed and the readiness score rises.</p>
            {result.client_questions.length>0 && <div>
              <b style={{fontSize:14}}>✍️ Answer each question ({qaFilledCount} of {result.client_questions.length} answered)</b>
              {result.client_questions.map((q,i)=><div className="qa" key={i}>
                <label htmlFor={"qa-"+i}>{i+1}. {styledQuestions()[i]||q}</label>
                <textarea id={"qa-"+i} aria-label={"Answer to question "+(i+1)} value={qaAnswers[q]||""}
                  onChange={e=>setQaAnswers({...qaAnswers,[q]:e.target.value.slice(0,1000)})}
                  placeholder="Client's answer to this question…"></textarea>
              </div>)}
              {qaFilledCount>0 && <button className="ghost" onClick={()=>{ const next={...qaAnswers}; result.client_questions.forEach(q=>delete next[q]); setQaAnswers(next); }}>Clear answer boxes</button>}
              <p style={{color:"var(--muted)",fontSize:13}}>💾 Answer boxes auto-save in this browser — a refresh will not lose them.</p>
            </div>}
            <textarea aria-label="Client answers" style={{minHeight:90}} value={answers} onChange={e=>setAnswers(e.target.value.slice(0,MAX_CHARS+200))} placeholder="e.g. Budget is Rs 40,000. Deadline is 20 January 2027. We will provide all photos and prices by 10 January."></textarea>
            <div style={{display:"flex",justifyContent:"space-between",fontSize:12.5,color:"var(--muted)",marginTop:6}}>
              <span>{answers.length>MAX_CHARS?"⚠️ Over the 8,000-character limit.":answers.trim()?"💾 Answers auto-saved in this browser.":""}</span>
              <span>{answers.length} / {MAX_CHARS}</span>
            </div>
            {answers.trim() && result.client_questions.length>0 && <div className="row" style={{margin:"10px 0 0"}}><button className="ghost" onClick={splitAnswers}>↪ Split pasted replies into answer boxes</button></div>}
            <div className="row"><button onClick={followup} disabled={followLoading||(!answers.trim()&&qaFilledCount===0)||answers.length>MAX_CHARS}>{followLoading?<span><span className="spin"></span>Updating…</span>:"🔄 Update brief with answers"}</button>
            {answers && <button className="ghost" onClick={()=>setAnswers("")}>Clear answers</button>}</div>
                </div>
              </div>
            </div>
          </div>
          <p className="foot">Tip: click any line to edit it. Nothing you paste is stored on the server.</p>
          <nav className="mobilebar" aria-label="Brief actions">
            <button onClick={copyAll}>📋 Copy</button>
            <button onClick={copyAnswerForm}>📝 Questions</button>
            <button onClick={shareLink}>🔗 Share</button>
            <button onClick={()=>window.print()}>🖨 PDF</button>
          </nav>
        </div>}
        {!result && !loading && <div className="panel empty"><span className="big">🪄</span><b>Paste a request to begin</b>BriefReady turns a vague client message into a structured brief — confirmed requirements, unclear wording, missing decisions and the exact questions to ask next.</div>}
      </div>}
    </main>
    {toast && <div className="toast" role="status" aria-live="polite">{toast}
      {toastAction && <button onClick={()=>{ const fn=toastAction.fn; setToast(""); setToastAction(null); fn(); }}>{toastAction.label}</button>}</div>}
    {showTour && <div className="overlay" onClick={()=>setShowTour(false)}>
      <div className="modal" role="dialog" aria-modal="true" aria-label="How BriefReady works" onClick={e=>e.stopPropagation()}>
        <h3 style={{marginTop:0}}>{t.how}</h3>
        <ol style={{lineHeight:1.75,paddingLeft:22,margin:"0 0 14px"}}>
          <li><b>Paste the client request</b> — English, Hindi, Marathi or Hinglish, by typing, voice or a .txt file. Drafts auto-save.</li>
          <li><b>Read the brief</b> — confirmed requirements quote the client's own words; unclear wording and missing decisions are separated, with a readiness score.</li>
          <li><b>Ask the exact questions</b> — copy them, send an answer form on WhatsApp/email, or share the brief link. Nothing is invented.</li>
          <li><b>Follow-up round</b> — paste the client's replies (or fill each answer box) and watch readiness rise as gaps resolve.</li>
          <li><b>Export anywhere</b> — copy, Markdown, JSON, print/PDF or a share link. History stays only in your browser.</li>
        </ol>
        <div className="row" style={{margin:0}}>
          <button onClick={()=>{ setShowTour(false); setView("new"); setText(EXAMPLES["Bakery WhatsApp ordering"]); analyse(EXAMPLES["Bakery WhatsApp ordering"],true); }}>⚡ Try a sample now</button>
          <button className="ghost" onClick={()=>{ setShowTour(false); setView("samples"); }}>Browse samples</button>
          <button className="ghost" onClick={()=>setShowTour(false)}>Close</button>
        </div>
      </div>
    </div>}
    {showKeys && <div className="overlay" onClick={()=>setShowKeys(false)}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label="Keyboard shortcuts" onClick={e=>e.stopPropagation()}>
        <h3>⌨️ Keyboard shortcuts</h3>
        <table><tbody>
          <tr><td><span className="kbd">Ctrl</span> + <span className="kbd">Enter</span></td><td>Create brief from the pasted request</td></tr>
          <tr><td><span className="kbd">Alt</span> + <span className="kbd">1</span> / <span className="kbd">2</span> / <span className="kbd">3</span></td><td>New brief / My briefs / Samples</td></tr>
          <tr><td><span className="kbd">Alt</span> + <span className="kbd">P</span></td><td>Download proposal (needs a brief)</td></tr>
          <tr><td><span className="kbd">Alt</span> + <span className="kbd">L</span></td><td>Copy share link (needs a brief)</td></tr>
          <tr><td><span className="kbd">Alt</span> + <span className="kbd">R</span></td><td>Save follow-up reminder (.ics, needs a brief)</td></tr>
          <tr><td><span className="kbd">Alt</span> + <span className="kbd">Q</span></td><td>Copy questions-only link (needs a brief)</td></tr>
          <tr><td><span className="kbd">?</span></td><td>Show or hide this panel</td></tr>
          <tr><td><span className="kbd">Esc</span></td><td>Close this panel</td></tr>
        </tbody></table>
        <div className="row"><button onClick={()=>setShowKeys(false)}>Done</button></div>
      </div>
    </div>}
  </div>);
}
ReactDOM.createRoot(document.getElementById("root")).render(<App/>);
