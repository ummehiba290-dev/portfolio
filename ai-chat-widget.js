/* Client-side FAQ assistant and lead qualification. No model key or secret is exposed. */
(() => {
  "use strict";
  const init = () => {
    const panel=document.getElementById("ai-chat-panel"), open=document.getElementById("ai-chat-open");
    const close=document.getElementById("ai-chat-close"), messages=document.getElementById("ai-chat-messages");
    const form=document.getElementById("ai-chat-form"), input=document.getElementById("ai-chat-input");
    const quick=document.getElementById("ai-chat-quick");
    if(!panel||!open||!close||!messages||!form||!input||!quick)return;
    const endpoint="https://miunbukzbfzhjpbtzmxa.supabase.co/rest/v1/portfolio_inquiries";
    const publishableKey="sb_publishable_hNbqVc9lCGxLK-VRz0w8-g_Qhc55CkS";
    const state={step:"idle",lead:{business_name:"",client_email:"",project_brief:""},sending:false};
    const add=(text,kind="bot")=>{const node=document.createElement("p");node.className="ai-chat-message ai-chat-"+kind;node.textContent=text;messages.appendChild(node);messages.scrollTop=messages.scrollHeight;return node;};
    const setOpen=value=>{panel.hidden=!value;panel.setAttribute("aria-hidden",String(!value));open.setAttribute("aria-expanded",String(value));if(value)input.focus();else open.focus();};
    open.addEventListener("click",()=>setOpen(true));close.addEventListener("click",()=>setOpen(false));
    document.addEventListener("keydown",event=>{if(event.key==="Escape"&&!panel.hidden)setOpen(false);});
    const workEmail=value=>{if(value.length>254||/\s/.test(value))return false;const p=value.split("@");if(p.length!==2||!p[0]||p[0].length>64)return false;const domain=p[1].toLowerCase();if(["gmail.com","googlemail.com","yahoo.com","yahoo.co.uk","outlook.com","hotmail.com","live.com","icloud.com","me.com","aol.com","proton.me","protonmail.com"].includes(domain))return false;return /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i.test(domain);};
    const startLead=()=>{state.step="business";state.lead={business_name:"",client_email:"",project_brief:""};add("Great. I can qualify this project for our team. First, what is your business name?");};
    const scopeQuote=q=>{
      const tiers=[
        {re:/multi.?agent|agent orchestration|agent swarm/,label:"Custom multi-agent AI system",min:3500,max:5500},
        {re:/enterprise|workflow automation|crm automation|erp integration|approval workflow/,label:"Enterprise workflow automation",min:2500,max:3500},
        {re:/chatbot|chat bot|ai agent|ai assistant|rag|llm integration/,label:"AI agent / chatbot integration",min:1800,max:2500},
        {re:/next.?js|full.?stack|web app|web application|client portal|dashboard/,label:"Full-stack Next.js web app",min:2000,max:3000},
        {re:/landing page|speed fix|page speed|technical seo/,label:"Landing page / speed fix",min:1000,max:1500}
      ];
      const tier=tiers.find(x=>x.re.test(q))||tiers[0];
      const complexity=["integration","database","migration","roles","permissions","payments","analytics","api","crm","security"].filter(x=>q.includes(x)).length;
      const amount=Math.round((tier.min+(tier.max-tier.min)*Math.min(.85,.35+complexity*.08))/50)*50;
      return {tier,amount:Math.min(tier.max,Math.max(tier.min,amount))};
    };
    const faq=message=>{
      const q=message.toLowerCase();
      if(/timeline|how long|days|delivery/.test(q))return "Our typical turnkey delivery window is 7–21 days after the scope and access requirements are approved. Complex enterprise work may need a phased plan.";
      if(/price|cost|budget|pricing|how much|quote/.test(q)){const x=scopeQuote(q);return "Based on the scope mentioned, an indicative estimate is $"+x.amount.toLocaleString("en-US")+" for "+x.tier.label+" (range $"+x.tier.min.toLocaleString("en-US")+"–$"+x.tier.max.toLocaleString("en-US")+"). Final price depends on confirmed deliverables and integrations. Shall I qualify your project and prepare a formal scope review?";}
      if(/\b(ai agent|agents|automation|rag|llm|multi.?agent)\b/.test(q))return "Yes. We build custom AI agents, LLM/RAG pipelines, multi-agent orchestration, and governed workflow automation. Advanced AI automation scopes typically start at $5,000+, with delivery planned around a 7–21 day scope depending on complexity.";
      if(/\b(service|services|offer|build|do you do)\b/.test(q))return "We deliver custom full-stack web platforms, production MVPs, AI agents, multi-agent systems, and enterprise workflow automation. Typical scopes start at $1,000 for an MVP, $2,500 for a full-stack platform, and $5,000+ for advanced AI automation.";
      if(/usdt|bep.?20|crypto|payment|usd|contract|secure/.test(q))return "Commercial terms are confirmed in a written agreement. Invoices and approved payment instructions can be issued in USD or USDT on BNB Smart Chain (BEP-20), after scope approval.";
      if(/london|registered office|address|authority/.test(q))return "Ummehiba Enterprises lists its registered office at 71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom.";
      if(/\b(hire|start a project|start project|work together|get started|need a quote|i want to|interested)\b/.test(q)){startLead();return null;}
      return "I can help with services, project pricing, AI agent capabilities, delivery timelines, contracting, or qualifying a new project. What would you like to know?";
    };
    const submitLead=async()=>{
      state.sending=true;const notice=add("Submitting your project details securely…");
      try{
        const response=await fetch(endpoint,{method:"POST",mode:"cors",headers:{"apikey":publishableKey,"Authorization":"Bearer "+publishableKey,"Content-Type":"application/json","Prefer":"return=minimal"},body:JSON.stringify({business_name:state.lead.business_name,client_email:state.lead.client_email,project_tier:"AI Architect Qualified Lead",project_brief:state.lead.project_brief,deal_status:"NEW_LEAD"})});
        if(!response.ok)throw new Error("Lead submission rejected");
        notice.remove();add("Lead received ✓","success");add("Thank you. Your project details have been sent to our team for review. We’ll follow up using your work email.");state.step="complete";state.lead={business_name:"",client_email:"",project_brief:""};
      }catch(error){notice.remove();add("I couldn’t send this just now because the connection or inquiry service is unavailable. Your details are still here—please try sending again.");state.step="retry";}
      finally{state.sending=false;}
    };
    const handle=async raw=>{
      const message=String(raw||"").normalize("NFC").replace(/[\u0000-\u001f\u007f]/g,"").trim().slice(0,1000);if(!message||state.sending)return;
      add(message,"user");
      if(state.step==="business"){if(message.length<2||message.length>120){add("Please enter a business name between 2 and 120 characters.");return;}state.lead.business_name=message;state.step="email";add("Thanks. What is your work email address?");return;}
      if(state.step==="email"){const email=message.toLowerCase();if(!workEmail(email)){add("Please provide a valid business work email (personal email providers are not accepted by this inquiry channel).");return;}state.lead.client_email=email;state.step="scope";add("What would you like built, and what is your approximate project budget?");return;}
      if(state.step==="scope"||state.step==="retry"){if(message.length<20){add("Please add a little more detail (at least 20 characters (Minimum 20 characters)), including the scope and budget if known.");return;}state.lead.project_brief=message;await submitLead();return;}
      if(state.step==="complete"){if(/start|project|hire|quote/i.test(message)){startLead();return;}const answer=faq(message);if(answer)add(answer);return;}
      const answer=faq(message);if(answer)add(answer);
    };
    form.addEventListener("submit",event=>{event.preventDefault();const value=input.value;input.value="";handle(value);});
    quick.addEventListener("click",event=>{const button=event.target.closest("button[data-prompt]");if(button)handle(button.dataset.prompt);});
  };
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
