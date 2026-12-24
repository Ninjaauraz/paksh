const {useState,useEffect,useMemo,useRef}=React;
    // App context: save/clip state (feed cards get a ✂ CLIP action) + go() for nav from deep
    // components (e.g. a clicked ad box → the advertiser form) without prop-drilling.
    const SaveCtx = React.createContext({ saved:new Set(), toggle:()=>{}, on:false, go:()=>{} });
    // Set true when a reader clicks an ad box, so the Contact form opens pre-set to "Advertise".
    let _adIntent = false;
    /* ---------------- icons ---------------- */
    const Search = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>;
    const ArrowLeft = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>;
    const Eye = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={p.strokeWidth||2} strokeLinecap="round" strokeLinejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>;
    const Sparkles = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3L12 3Z"/></svg>;
    const Layers = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m12 2 3 7h7l-5 5 2 7-7-4-7 4 2-7-5-5h7z"/></svg>;
    const ChevronRight = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m9 18 6-6-6-6"/></svg>;
    const Menu = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="6" y2="6"/><line x1="4" x2="20" y1="18" y2="18"/></svg>;
    const X = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>;
    const Scale = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10M12 3v18M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/></svg>;
    const Home = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/></svg>;
    const Grid = (p) => <svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>;

    /* ---------------- config ---------------- */
    // Each side carries a COLOUR (mid-tone hex, used everywhere - dots, badges, BiasPill).
    // `tex` (a seg-* class name) is now unread data - the textured hatch/rule instrument it
    // fed (BiasSegments/GapColumns/GapRateColumns/BriefBar) was confirmed dead code and
    // removed in Paksh 7; left as-is rather than pruned, since it's inert and harmless.
    // Paksh 7: left/center/right now match BiasPill's PILL_COLOR values exactly (was a
    // second, slightly different triad - #4A6E80/#7E7768/#96603F). BiasPill is what a
    // reader sees most often (every card, every day); every other lean-coloured element
    // in the product (StoryPage tabs, SourcesPage legend/headers, the Method page) now
    // reads the same "left" as the card grammar does, rather than a visibly different
    // blue. PILL_COLOR itself is retired below - BiasPill reads BIAS[k].color directly.
    const BIAS = {
      left:   { color:"#3F8EAF", ink:"#25667F", tex:"seg-left",   soft:"#D7E4E6", en:"Left",   hi:"वामपंथी" },
      center: { color:"#77736A", ink:"#5C5850", tex:"seg-center", soft:"#E0DFD9", en:"Centre", hi:"मध्यमार्गी" },
      right:  { color:"#C46645", ink:"#9A4526", tex:"seg-right",  soft:"#EFDDD2", en:"Right",  hi:"दक्षिणपंथी" },
      international: { color:"#5E7E78", ink:"#46635E", tex:"", soft:"#E3EAE8", en:"International", hi:"अंतरराष्ट्रीय" },
    };
    // Editorial tonality axes (0-100), set per PUBLISHER by editors in sources.py -
    // additive detail alongside the arithmetic Left/Centre/Right bias bar, never a
    // per-article or AI-decided score. Each value is a position between two named poles.
    const AXES = [
      { key:"secular_authoritative", color:"#4A6E80",
        en:{ name:"Ideological",   lo:"Authoritative", hi:"Secular" },
        hi:{ name:"वैचारिक",       lo:"सत्तावादी",     hi:"धर्मनिरपेक्ष" } },
      { key:"market_orientation", color:"#7E7768",
        en:{ name:"Economic",      lo:"State-leaning", hi:"Pro-market" },
        hi:{ name:"आर्थिक",        lo:"राज्य-समर्थक",  hi:"बाज़ार-समर्थक" } },
      { key:"incumbent_stance", color:"#96603F",
        en:{ name:"Establishment", lo:"Critical",      hi:"Pro-govt" },
        hi:{ name:"सत्ता के प्रति", lo:"आलोचनात्मक",    hi:"सत्ता-समर्थक" } },
    ];
    const TOKENS = {
      light: { bg:"bg-[#F8F7F2]", surface:"bg-[#F4F1EA]", soft:"bg-[#EFEBE1]", border:"border-[#D8D3C6]",
        tp:"text-[#15140F]", ts:"text-[#3A372F]", tf:"text-[#6B6557]", brand:"text-[#15140F]", brandBg:"bg-[#15140F]",
        blind:"text-[#75442E]", blindSoft:"bg-[#EFE3DB]", nav:"glass-nav-light",
        // dev — the one new accent (6.3B.3): muted indigo, ONE job only ("developing/ongoing"),
        // so it never competes with blind's "gap/warning" meaning. Same light/dark AA-tuning
        // pattern as blind above. Used ONLY by DevelopingRail's header + update marker.
        dev:"text-[#2E3A52]",
        cta:"bg-[#15140F]", ctaT:"text-[#F4F1EA]", line:"#D8D3C6", ink:"#15140F", chip:"bg-[#EAE6DB]", centerSeg:"#8C8579",
        track:"#EAE6DB", gap:"#F4F1EA" },
      // 6.3B.10: dark mode retired - the approved direction is paper-white only, and the UI
      // toggle to reach dark mode was already removed in 6.3B.4. TOKENS.dark, the `dark`/
      // `setDark` state, and the dead UtilityStrip component that used to hold the toggle
      // (never rendered by any route) are gone; `t` is now always TOKENS.light.
    };
    const TOPIC_HI = {Politics:"राजनीति", Economy:"अर्थव्यवस्था", International:"अंतरराष्ट्रीय", Sports:"खेल",
      "Crime & Law":"अपराध व कानून", "Science & Tech":"विज्ञान व तकनीक", Health:"स्वास्थ्य",
      Entertainment:"मनोरंजन", Environment:"पर्यावरण", Society:"समाज", General:"सामान्य"};
    const SIGNALS = [
      {en:"Editorial stance", hi:"संपादकीय रुख", w:30}, {en:"Framing & word choice", hi:"फ़्रेमिंग और शब्द-चयन", w:25},
      {en:"Story selection", hi:"खबरों का चयन", w:20}, {en:"Sourcing & who they quote", hi:"स्रोत और उद्धरण", w:10},
      {en:"Ownership & affiliations", hi:"स्वामित्व और संबद्धता", w:10}, {en:"Cross-spectrum panel check", hi:"क्रॉस-स्पेक्ट्रम पैनल जाँच", w:5},
    ];
    const M_READ = {
      en:["The coloured bar shows how many of the covering outlets lean Left, Centre or Right.",
          "“Coverage Gaps” marks a story that outlets on one side of the spectrum covered while few or none on the other did, shown with the full Left · Centre · Right count.",
          "The neutral summary is generated automatically from the outlets' own coverage; the outlet labels and the counts come from editors and the registry, not the summary engine."],
      hi:["रंगीन बार दिखाता है कि कवर करने वाले कितने आउटलेट वाम, केंद्र या दक्षिण की ओर हैं।",
          "“कवरेज का अंतर” उस खबर को चिह्नित करता है जिसे स्पेक्ट्रम के एक तरफ़ के आउटलेट्स ने कवर किया पर दूसरी तरफ़ के बहुत कम या किसी ने नहीं, पूरे वाम · केंद्र · दक्षिण आँकड़े के साथ।",
          "तटस्थ सारांश आउटलेट्स की अपनी कवरेज से स्वचालित रूप से तैयार होता है; आउटलेट के लेबल और गिनती संपादकों और रजिस्ट्री से आती है, सारांश इंजन से नहीं।"],
    };
    const FORMSPREE_ENDPOINT = "https://formspree.io/f/mkolqann";
    // Google AdSense publisher id, e.g. "ca-pub-1234567890123456". Empty = ads OFF: slots
    // render as clean labelled placeholders and NO ad script/cookie loads (privacy-safe).
    // To go live: set this, and uncomment the AdSense loader <script> in static/index.html.
    const ADSENSE_CLIENT = "";

    // --- Reader support (visible now; the CTA works the moment you fill these in) ----------
    // Paksh is reader-supported. Fill in whichever you use - leave the rest "". While ALL are
    // empty the Support page still shows the pitch but says "coming soon" instead of a dead
    // button. `upi` = your UPI id (e.g. "paksh@okhdfcbank"); `url` = a Razorpay/Buy-Me-a-Coffee
    // /donation page; `payeeName` labels the UPI intent. Nothing here loads a tracker or cookie.
    const SUPPORT = { upi: "", url: "", payeeName: "Paksh" };
    const supportReady = () => !!(SUPPORT.upi || SUPPORT.url);
    // A UPI deep link that opens the user's UPI app pre-filled (no amount forced).
    const upiLink = (amt) => SUPPORT.upi
      ? `upi://pay?pa=${encodeURIComponent(SUPPORT.upi)}&pn=${encodeURIComponent(SUPPORT.payeeName||"Paksh")}&cu=INR${amt?`&am=${amt}`:""}`
      : "";

    // --- Sponsorship (stays INVISIBLE until you actually have a sponsor) -------------------
    // Unlike reader support, an empty "Supported by ___" slot looks broken, so this renders
    // NOTHING until a sponsor is configured. Fill one in only when a deal is signed.
    const SPONSOR = { name: "", url: "", line: "" };   // e.g. {name:"Acme", url:"https://…", line:"Media literacy for all"}

    /* ---------------- accounts (Supabase, NO SDK - direct REST, like the Formspree fetch) ----------------
       Static-site-safe: talks to Supabase's hosted Auth (GoTrue) + PostgREST over plain fetch.
       No CDN script, no bundler, no runtime dependency added. The key below is the PUBLIC
       "anon"/publishable key - it is DESIGNED to ship to browsers and is guarded by row-level
       security on every table, so it is NOT a secret. The secret service_role key is never used
       on the client and never appears here. News is NEVER gated by an account - only the personal
       features (Reading Lens, Saved) are. Leave SUPABASE.url = "" to switch accounts fully OFF:
       the Sign-in / account UI simply disappears and the rest of the site is unaffected. */
    const SUPABASE = {
      url: "https://zzjsjqqcpyyodatlmcux.supabase.co",
      anonKey: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp6anNqcXFjcHl5b2RhdGxtY3V4Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzgxNzU1OTIsImV4cCI6MjA5Mzc1MTU5Mn0.U-TRJegvnt7iO1mM9nok319FJHszJ9HNzuRZLfuuvys",
    };
    const authOn = () => !!(SUPABASE.url && SUPABASE.anonKey);
    const AUTH_LS = "paksh-auth";
    const _readSession = () => { try { return JSON.parse(localStorage.getItem(AUTH_LS)||"null"); } catch(e){ return null; } };
    const _writeSession = (s) => { try { if(s) localStorage.setItem(AUTH_LS, JSON.stringify(s)); else localStorage.removeItem(AUTH_LS); } catch(e){} };
    const _mkSession = (s) => ({ access_token:s.access_token, refresh_token:s.refresh_token,
      expires_at:(Math.floor(Date.now()/1000))+(s.expires_in||3600), user:s.user||null });
    async function _sb(path, opts){
      opts=opts||{};
      const headers=Object.assign({ apikey:SUPABASE.anonKey, "Content-Type":"application/json" }, opts.headers||{});
      const r=await fetch(SUPABASE.url+path, Object.assign({}, opts, {headers}));
      const ct=(r.headers.get("content-type")||"");
      const body=ct.includes("json")?await r.json().catch(()=>({})):await r.text().catch(()=>"");
      if(!r.ok){ const m=(body&&(body.error_description||body.msg||body.error||body.message))||(typeof body==="string"&&body)||("HTTP "+r.status); throw new Error(m); }
      return body;
    }
    // Send a 6-digit email code. create_user:true means one flow both signs in AND registers.
    async function authSendCode(email){ return _sb("/auth/v1/otp", { method:"POST", body:JSON.stringify({ email, create_user:true }) }); }
    // Verify the code -> a session; persist it.
    async function authVerifyCode(email, token){ const s=_mkSession(await _sb("/auth/v1/verify",{ method:"POST", body:JSON.stringify({ type:"email", email, token }) })); _writeSession(s); return s; }
    // Password sign-in (GoTrue password grant). Supabase stores only a salted hash, never plaintext.
    async function authPasswordSignIn(email, password){ const s=_mkSession(await _sb("/auth/v1/token?grant_type=password",{ method:"POST", body:JSON.stringify({ email, password }) })); _writeSession(s); return s; }
    // Password sign-up. If email-confirmation is ON, no session is returned (user must confirm);
    // if OFF, a session comes back immediately. Caller handles the "confirm your email" case.
    async function authPasswordSignUp(email, password){ const r=await _sb("/auth/v1/signup",{ method:"POST", body:JSON.stringify({ email, password }) });
      if(r&&r.access_token){ const s=_mkSession(r); _writeSession(s); return { session:s }; } return { needsConfirm:true }; }
    // Magic-link / email-confirmation return: GoTrue redirects back with either an implicit hash
    // (#access_token=…&refresh_token=…) or a ?token_hash=…&type=… (PKCE-less verify). Parse whichever
    // is present on load, establish the session, and scrub the URL so tokens never linger in history.
    async function authSessionFromUrl(){
      try{
        const h=window.location.hash||""; const qs=new URLSearchParams(window.location.search||"");
        if(h.indexOf("access_token=")>-1){ const p=new URLSearchParams(h.replace(/^#/,""));
          const at=p.get("access_token"), rt=p.get("refresh_token");
          if(at&&rt){ const s={ access_token:at, refresh_token:rt, expires_at:(Math.floor(Date.now()/1000))+parseInt(p.get("expires_in")||"3600",10), user:null };
            _writeSession(s); try{ const u=await _sb("/auth/v1/user",{ headers:{ Authorization:"Bearer "+at } }); s.user=u; _writeSession(s); }catch(e){}
            history.replaceState(null,"",window.location.pathname); return s; } }
        const th=qs.get("token_hash"), ty=qs.get("type");
        if(th&&ty){ const s=_mkSession(await _sb("/auth/v1/verify",{ method:"POST", body:JSON.stringify({ token_hash:th, type:ty }) })); _writeSession(s);
          const clean=window.location.pathname; history.replaceState(null,"",clean); return s; }
      }catch(e){ /* leave signed-out on any failure */ }
      return null;
    }
    async function authRefresh(refresh_token){ const s=_mkSession(await _sb("/auth/v1/token?grant_type=refresh_token",{ method:"POST", body:JSON.stringify({ refresh_token }) })); _writeSession(s); return s; }
    async function authSignOut(){ const s=_readSession(); if(s&&s.access_token){ try{ await _sb("/auth/v1/logout",{ method:"POST", headers:{ Authorization:"Bearer "+s.access_token } }); }catch(e){} } _writeSession(null); }
    // Return a valid session, refreshing if the access token is within 2 min of expiry; null if signed out.
    async function authEnsure(){ let s=_readSession(); if(!s||!s.refresh_token) return null;
      if((s.expires_at||0)-(Date.now()/1000)<120){ try{ s=await authRefresh(s.refresh_token); }catch(e){ _writeSession(null); return null; } } return s; }
    // Authenticated PostgREST call (row-level security enforced by the user's bearer token).
    async function dbFetch(path, opts){ const s=await authEnsure(); if(!s) throw new Error("not signed in");
      opts=opts||{};
      const headers=Object.assign({ apikey:SUPABASE.anonKey, Authorization:"Bearer "+s.access_token, "Content-Type":"application/json" }, opts.headers||{});
      const r=await fetch(SUPABASE.url+"/rest/v1"+path, Object.assign({}, opts, {headers}));
      if(!r.ok){ const b=await r.text().catch(()=>""); throw new Error(b||("HTTP "+r.status)); }
      const ct=(r.headers.get("content-type")||""); return ct.includes("json")?r.json():null; }
    // Per-account preferences live in profiles.prefs (jsonb): { a11y:{...}, lang:"en"|"hi" }.
    async function loadPrefs(){ try{ const rows=await dbFetch("/profiles?select=prefs&limit=1"); return (rows&&rows[0]&&rows[0].prefs)||{}; }catch(e){ return {}; } }
    // Read-modify-write so a partial save (just lang, or just a11y) never clobbers the rest.
    async function savePrefsRemote(patch){ try{ const s=await authEnsure(); if(!s) return; const cur=await loadPrefs();
      const next=Object.assign({}, cur, patch);
      await dbFetch("/profiles?id=eq."+s.user.id, { method:"PATCH", headers:{ Prefer:"return=minimal" }, body:JSON.stringify({ prefs:next, updated_at:new Date().toISOString() }) }); }catch(e){} }
    const _uid = () => { const s=_readSession(); return s&&s.user?s.user.id:null; };
    // Since You Were Last Here (Phase 31, G6): read the PREVIOUS marker before ever overwriting
    // it - the caller must derive "what's new" from this value first, then only advance the
    // marker after that read+derive succeeded. Never advance on a failed read.
    async function getLastSeen(){ const rows=await dbFetch("/profiles?select=last_seen_at&limit=1"); return (rows&&rows[0]&&rows[0].last_seen_at)||null; }
    async function bumpLastSeen(){ const uid=_uid(); if(!uid) return; return dbFetch("/profiles?id=eq."+uid, { method:"PATCH", headers:{ Prefer:"return=minimal" }, body:JSON.stringify({ last_seen_at:new Date().toISOString() }) }); }
    const _sideOf = (story) => { const c=(story&&story.counts)||{}; const L=c.left||0,C=c.center||0,R=c.right||0; if(L+C+R===0) return null; return R>L&&R>=C?"right":(L>=C&&L>=R?"left":"center"); };
    // Reading Lens: record each opened story (upsert refreshes opened_at). Best-effort, never blocks.
    async function recordRead(story){ if(!authOn()||!_uid()||!story) return; try{
      await dbFetch("/reading_history", { method:"POST", headers:{ Prefer:"resolution=merge-duplicates,return=minimal" },
        body:JSON.stringify({ user_id:_uid(), story_id:String(story.id), topic:story.topic||null, side:_sideOf(story), title:(story.headline||story.title||"").slice(0,300), opened_at:new Date().toISOString() }) });
    }catch(e){} }
    async function listReading(days){ const since=new Date(Date.now()-(days||30)*86400000).toISOString();
      return dbFetch("/reading_history?select=story_id,topic,side,title,opened_at&opened_at=gte."+since+"&order=opened_at.desc"); }
    // Saved / clippings.
    async function listSaved(){ return dbFetch("/saved_stories?select=story_id,topic,title,saved_at&order=saved_at.desc"); }
    async function saveStory(story){ return dbFetch("/saved_stories", { method:"POST", headers:{ Prefer:"resolution=merge-duplicates,return=minimal" },
      body:JSON.stringify({ user_id:_uid(), story_id:String(story.id), topic:story.topic||null, title:(story.headline||story.title||"").slice(0,300), saved_at:new Date().toISOString() }) }); }
    async function unsaveStory(id){ return dbFetch("/saved_stories?story_id=eq."+encodeURIComponent(String(id)), { method:"DELETE", headers:{ Prefer:"return=minimal" } }); }
    // Following (Phase 31): "tell me when this develops" - independent of Save ("I want to
    // keep this"). Never changes ranking, framing or the bias bar; only feeds Since You Were
    // Last Here on My Paksh. Same REST/upsert idiom as saved_stories above, one row per follow.
    async function listFollowedTopics(){ return dbFetch("/follows_topic?select=topic"); }
    async function followTopic(topic){ return dbFetch("/follows_topic", { method:"POST", headers:{ Prefer:"resolution=merge-duplicates,return=minimal" },
      body:JSON.stringify({ user_id:_uid(), topic }) }); }
    async function unfollowTopic(topic){ return dbFetch("/follows_topic?topic=eq."+encodeURIComponent(topic), { method:"DELETE", headers:{ Prefer:"return=minimal" } }); }
    async function listFollowedStories(){ return dbFetch("/follows_story?select=story_id,topic,title,created_at&order=created_at.desc"); }
    async function followStory(story){ return dbFetch("/follows_story", { method:"POST", headers:{ Prefer:"resolution=merge-duplicates,return=minimal" },
      body:JSON.stringify({ user_id:_uid(), story_id:String(story.id), topic:story.topic||null, title:(story.headline||story.title||"").slice(0,300) }) }); }
    async function unfollowStory(storyId){ return dbFetch("/follows_story?story_id=eq."+encodeURIComponent(String(storyId)), { method:"DELETE", headers:{ Prefer:"return=minimal" } }); }

    /* ---------------- accessibility (works on EVERY page, not just Settings) ----------------
       Stored in localStorage so it applies for guests too (news is never gated), and mirrored
       into the account's profile when signed in. Applied as attributes/classes on <html>; the
       real CSS lives in styles.css (text-size zoom, high-contrast overrides, dyslexia font). */
    const A11Y_LS = "paksh-a11y";
    const DEFAULT_A11Y = { textSize:"standard", highContrast:false, dyslexiaFont:false };
    const readA11y = () => { try{ return Object.assign({}, DEFAULT_A11Y, JSON.parse(localStorage.getItem(A11Y_LS)||"{}")); }catch(e){ return Object.assign({}, DEFAULT_A11Y); } };
    const writeA11y = (p) => { try{ localStorage.setItem(A11Y_LS, JSON.stringify(p)); }catch(e){} };
    // Phase 31 (G5): onboarding interest picks. Same local-first, mirrored-to-account-on-sign-in
    // idiom as accessibility above - works for guests (news is never gated) and survives sign-in.
    const INTERESTS_LS = "paksh-interests";
    const readInterests = () => { try{ const a=JSON.parse(localStorage.getItem(INTERESTS_LS)||"[]"); return Array.isArray(a)?a:[]; }catch(e){ return []; } };
    const writeInterests = (list) => { try{ localStorage.setItem(INTERESTS_LS, JSON.stringify(list||[])); }catch(e){} };
    // Personalization (G-onboarding): a guest's Follow/Save attempt redirects to sign-in same as
    // today, but first remembers WHAT they were trying to do and WHERE they were, one-shot,
    // local-first (same idiom as interests above) so it survives the OTP page's own re-render
    // (client-side route change, no reload) and a real reload if the visitor's mail client opens
    // the confirmation link in a new tab. onAuthed() consumes and clears it exactly once by
    // replaying the SAME toggleSave/toggleFollowTopic/toggleFollowStory call, never a second
    // Follow/Save implementation. Malformed/unavailable storage fails safe to "no pending action".
    const PENDING_LS = "paksh-pending-action";
    const readPendingAction = () => { try{ const a=JSON.parse(localStorage.getItem(PENDING_LS)||"null"); return (a&&typeof a==="object"&&a.type)?a:null; }catch(e){ return null; } };
    const writePendingAction = (action) => { try{ if(action) localStorage.setItem(PENDING_LS, JSON.stringify(action)); else localStorage.removeItem(PENDING_LS); }catch(e){} };
    // 2026-09-25 onboarding hardening: Hindi labels for the 13 curated section_rank.py keys -
    // sections.json only ships an English "label" (section_rank.py has no label_hi), so the
    // onboarding interest picker (the one place today that must show these in Hindi) keeps its
    // own small map rather than inventing a server-side field for a single client-only use.
    const SECTION_HI = {
      india:"भारत", politics_policy:"राजनीति और नीति", economy:"अर्थव्यवस्था",
      finance_markets:"वित्त और बाज़ार", defence_security:"रक्षा और सुरक्षा", technology:"तकनीक",
      india_world:"भारत और विश्व", world:"विश्व", society:"समाज", health:"स्वास्थ्य",
      science_space:"विज्ञान और अंतरिक्ष", sports:"खेल", culture_entertainment:"संस्कृति और मनोरंजन",
    };
    const applyA11y = (p) => { try{ const el=document.documentElement;
      el.setAttribute("data-pk-text", p.textSize||"standard");
      el.classList.toggle("pk-hc", !!p.highContrast);
      el.classList.toggle("pk-dys", !!p.dyslexiaFont);
    }catch(e){} };
    const UI = {
      seeAll:{en:"See all", hi:"सभी देखें"}, top:{en:"Top", hi:"मुख्य"},
      sections:{en:"Sections", hi:"खंड"}, oneSided:{en:"One-Sided", hi:"एकतरफ़ा"},
      searchTab:{en:"Search", hi:"खोज"}, browse:{en:"Browse by topic", hi:"विषय से देखें"},
      searchHint:{en:"Search across all coverage", hi:"सभी कवरेज में खोजें"},
      searchLoading:{en:"Loading the search index…", hi:"खोज सूची लोड हो रही है…"},
      searchPending:{en:"Searching…", hi:"खोजा जा रहा है…"},
      searchUnavailable:{en:"Search data couldn't be loaded. Please try again.", hi:"खोज डेटा लोड नहीं हो सका। कृपया फिर से प्रयास करें।"},
      latestCoverage:{en:"Latest coverage", hi:"ताज़ा कवरेज"},
      gapAll:{en:"All", hi:"सभी"}, gapLeftMissing:{en:"Left missing", hi:"वाम ग़ायब"},
      gapRightMissing:{en:"Right missing", hi:"दक्षिण ग़ायब"}, showMore:{en:"Show more", hi:"और दिखाएँ"},
      developingStories:{en:"Developing Stories", hi:"विकसित होती खबरें"},
      viewAllDeveloping:{en:"View all developing stories", hi:"सभी विकसित होती खबरें देखें"},
      soleOutlet:{en:"Based on the sole rated outlet covering this", hi:"इसे कवर करने वाले एकमात्र रेटेड आउटलेट पर आधारित"},
      groupBy:{en:"Group by", hi:"समूह"}, gLean:{en:"Lean", hi:"झुकाव"},
      gLang:{en:"Language", hi:"भाषा"}, gRegion:{en:"Region", hi:"क्षेत्र"},
      findOutlet:{en:"Find an outlet…", hi:"आउटलेट खोजें…"},
      National:{en:"National", hi:"राष्ट्रीय"}, Regional:{en:"Regional", hi:"क्षेत्रीय"},
      International:{en:"International", hi:"अंतरराष्ट्रीय"},
      registry:{en:"outlets tracked", hi:"आउटलेट"}, expandAll:{en:"Expand all", hi:"सभी खोलें"},
      collapseAll:{en:"Collapse all", hi:"सभी बंद करें"}, noOutlets:{en:"No outlets match.", hi:"कोई आउटलेट नहीं मिला।"},
      // Story-page maturity P1 (2026-09-27): a coverage-DEPTH note, not a factual-confidence
      // one - see thinCoverage's use site for the exact total_sources<=3 gate.
      thinCoverage:{en:"Early coverage", hi:"शुरुआती कवरेज"},
      // Verbatim copy of BlindspotPage's own `methodNote` (the Coverage Gaps page's
      // existing plain-language explanation) - reused here so the Blindspot badge on a
      // story page is understandable without visiting that page. Not a new definition.
      blindspotNote:{en:"A story is flagged a Coverage Gap by the same arithmetic as the bar: distinct covering outlets per lean, one vote per owner. No article is judged, only counted.",
        hi:"किसी खबर को कवरेज का अंतर उसी अंकगणित से चिह्नित किया जाता है जैसे बार: प्रति झुकाव अलग कवर करने वाले आउटलेट, एक स्वामी एक वोट। कोई लेख आँका नहीं जाता, केवल गिना जाता है।"},
    };
    const ui=(k,lang)=>(UI[k]||{})[lang]||(UI[k]||{}).en||k;

    const STR = {
      en: {
        navTop:"Top Stories", navOS:"Coverage Gaps", navSrc:"Sources", navMethod:"Method",
        search:"Search coverage…", tagline:"How India's media — Left, Centre and Right — covers each story.",
        topNews:"Top Stories", osTitle:"Coverage Gaps",
        gapLeftHead:"Covered more by Left-leaning outlets", gapRightHead:"Covered more by Right-leaning outlets",
        gapShowing:"Showing the {n} most lopsided of {total}", gapCovered:"Covered by",
        m_gapH:"How coverage gaps break down",
        m_gap:"Of the {total} stories Paksh flags as one-sided, {rh} are covered mainly by right-leaning outlets and {lh} mainly by left-leaning. This is not a measure of which side ignores more news. Paksh counts {lo} left-leaning and {ro} right-leaning outlets on India's spectrum, but they publish at very different volumes, the right-leaning set includes several high-volume TV and mass-market outlets, so right-leaning outlets appear about twice as often across all stories. Most of this imbalance reflects that volume difference, not editorial choice.",
        more:"More Top Stories", resultsFor:"Results for", noResults:"No stories match your search.",
        noResultsSub:"Try different keywords or browse top news.", noStories:"No stories to show right now. Please check back soon.",
        seeCoverage:"See coverage", most:"Most coverage", even:"Fairly even coverage", sources:"sources", source:"source",
        onlyLabel:"Only", back:"Back to feed", aiSummary:"Paksh neutral summary", aiSub:"neutral synthesis",
        autoTag:"Auto-summary", autoFrom:"from coverage",
        autoNote:"This headline comes straight from a covering outlet, a neutral Paksh summary is being prepared.",
        framingTitle:"How each side is framing it", framingPending:"The side-by-side framing comparison appears once a full summary is generated for this story.", framingThin:"Not enough unique coverage to create a summary.",
        // Phase 40D-B: exactly one lean covered - the section is a synthesis of that
        // lean's sources, not a side-by-side comparison, so the heading/sub-copy say
        // that instead of implying a comparison the page can't actually show.
        framingTitleSingle:"How sources are covering it",
        whereLean:"Where the sources lean",
        aiNote:"Lean describes each publisher and is set by Paksh's editors, not generated per story. Summaries are generated automatically from the outlets' own coverage; the counts come from the sources.",
        // Phase 41: comprehension copy - what the bar counts, where to verify, what "lean" is
        // (and isn't). Plain description only; no rating/quality language.
        barCaption:"Outlets covering this story, by leaning", originalReports:"Original reports",
        nonVoting:"International and unrated outlets are listed but not counted in the bar.",
        srcTitle:"Source ratings", srcIntro:"Every outlet Paksh tracks, how it's rated, and why.",
        srcDisclaimer:"All ratings are provisional, a documented starting point reviewed against our rubric, not a final verdict. Lean describes the publication, not any single article, and is open to appeal.",
        srcSignalsIntro:"“Signals” are the six weighted parts of that rubric (stance, framing, story selection, sourcing, ownership, a cross-spectrum panel check); the scales under each entry are the three axes Paksh tracks separately (ideological, economic, and stance toward the incumbent). Full rubric and weights →",
        filterLean:"Lean", filterLang:"Language", langEN:"English", langHI:"Hindi", all:"All",
        ownership:"Ownership", whyRated:"Why this rating", signals:"Signals", confidence:"confidence",
        contested:"Contested", provisional:"Provisional", suggestFix:"Suggest a correction",
        methodTitle:"How Paksh works", m_doesH:"What Paksh does",
        m_does:"Paksh maps how India's media covers every story — coverage, gaps, and how it develops, in English and Hindi.",
        m_ruleH:"The golden rule",
        m_rule:"A lean label belongs to the publication, not to any single article, and never to an algorithm. Paksh editors assign each outlet a lean using a fixed rubric. The automated summary only describes the coverage; it never decides anyone's politics. A story's bias bar is simple arithmetic: we count how many covering outlets fall on each side. And it is one vote per owner: when two mastheads share a parent company, say The Times of India and Navbharat Times, both Times Group, they count once on their side, so a single company cannot tilt the bar by publishing the same story under several names. We still show every masthead that covered the story; they just share one vote, which is why a story can read “9 publishers · 13 mastheads” on a side.",
        m_aiH:"What the software does, and never does",
        m_ai:"Automation does exactly three things at Paksh, and no more: it groups articles about the same event into one story, writes the neutral summary, and drafts the per-side framing notes from the collected headlines. That is the entire role of the model. It never assigns an outlet's lean, never decides the bias bar, and never weighs one outlet more than another, those are fixed, editor-set labels and plain counts. If the summary engine is momentarily unavailable, a story still publishes with a headline taken straight from a covering outlet, clearly marked as automatic, rather than waiting.",
        m_orderH:"How the home feed is ordered",
        m_order:"The front page is India-first. Stories are ranked by how many distinct outlets across the spectrum are covering them, decayed by how recent they are, so a broadly-covered breaking story leads and yesterday's fades. On top of that arithmetic, the coverage that matters most to an Indian reader, politics and governance, the economy, the courts, big movements and amendments, is given priority over high-volume sport and entertainment, which sit in their own sections. No story is promoted or buried because of its politics; the weighting is a fixed, published rule, not an editorial thumb on the scale for any side.",
        m_freshH:"How current a story is",
        m_fresh:"The time on each story is the real publish time of its newest source article, not when our software last touched it, so “updated 2h ago” means the news itself is about two hours old. Paksh refreshes continuously as new coverage arrives; a story's bar and summary keep updating as more outlets pick it up.",
        m_rateH:"How we rate a publication",
        m_rateLede:"We rate each publication on six signals, each scored from −2 to +2 and combined into one score from −10 (left) to +10 (right):",
        m_rateFoot:"Scores near zero are Centre; the further from zero, the stronger the lean.",
        m_axisH:"What “Left” and “Right” mean in India",
        m_axis:"In India, Left and Right aren't only about economics. Paksh blends a social-and-ideological axis (secular ↔ Hindutva) with an institutional one (critical of ↔ aligned with the incumbent), and tracks economic stance separately. “Left” and “Right” are descriptive, not insults, and the same scrutiny is applied across the spectrum.",
        m_partiesH:"Where India's parties roughly sit",
        m_parties:"These labels describe ideas, not teams, and they're rough, because parties shift over time and many regional parties don't fit neatly on one line. As a common-usage guide: the Left includes communist and socialist parties such as CPI(M) and CPI, and is associated with secular, pro-welfare, labour-first positions; the Right, most prominently the BJP, is associated with Hindutva-influenced cultural nationalism and a more market-friendly economic stance; the Centre spans the middle, where the Congress is often described as centre-left and many regional parties mix positions by issue. Remember: Paksh rates news outlets, not parties, an outlet's lean is about how it covers the news, not who it votes for.",
        m_provH:"Confidence, contested & provisional",
        m_prov:"Every rating today is provisional: a documented starting point based on ownership, self-described stance and well-established reputation, reviewed against the rubric, not a final verdict. Each shows a confidence level, and some are flagged Contested where lean is genuinely debated or ownership recently changed.",
        m_readH:"How to read a Paksh story", m_appealH:"Corrections & appeals",
        m_appeal:"Think a rating is wrong? Tell us the outlet, the rating you dispute, and a few specific examples, headlines or articles, and we'll re-review it against the rubric. Ratings are meant to be challenged.",
        footIndependence:"Paksh is an independent project and is not affiliated with any outlet shown. Lean labels are provisional and open to appeal.",
      },
      hi: {
        navTop:"मुख्य खबरें", navOS:"कवरेज का अंतर", navSrc:"समाचार स्रोत", navMethod:"कार्यप्रणाली",
        search:"कवरेज खोजें…", tagline:"भारत का मीडिया — वाम, केंद्र और दक्षिण — हर खबर को कैसे कवर करता है।",
        topNews:"मुख्य खबरें", osTitle:"कवरेज का अंतर",
        gapLeftHead:"ज़्यादातर वाम-झुकाव आउटलेट्स द्वारा कवर", gapRightHead:"ज़्यादातर दक्षिण-झुकाव आउटलेट्स द्वारा कवर",
        gapShowing:"{total} में से {n} सबसे असंतुलित दिखाई जा रही हैं", gapCovered:"कवर किया गया:",
        m_gapH:"कवरेज के अंतर का ब्यौरा",
        m_gap:"पक्ष जिन {total} खबरों को एकतरफ़ा चिह्नित करता है, उनमें से {rh} ज़्यादातर दक्षिण-झुकाव आउटलेट्स ने और {lh} ज़्यादातर वाम-झुकाव आउटलेट्स ने कवर कीं। यह इस बात का माप नहीं है कि कौन-सा पक्ष ज़्यादा खबरें अनदेखा करता है। पक्ष भारत के स्पेक्ट्रम पर {lo} वाम-झुकाव और {ro} दक्षिण-झुकाव आउटलेट गिनता है, पर वे बहुत अलग मात्रा में प्रकाशित करते हैं, दक्षिण-झुकाव समूह में कई उच्च-आयतन टीवी और मास-मार्केट आउटलेट हैं, इसलिए दक्षिण-झुकाव आउटलेट सभी खबरों में लगभग दोगुनी बार दिखते हैं। इस असंतुलन का ज़्यादातर हिस्सा उस आयतन-अंतर को दर्शाता है, संपादकीय चयन को नहीं।",
        more:"और मुख्य खबरें", resultsFor:"खोज परिणाम:", noResults:"आपकी खोज से मेल खाती कोई खबर नहीं।",
        noResultsSub:"अलग शब्द आज़माएँ या मुख्य खबरें देखें।", noStories:"अभी दिखाने के लिए कोई खबर नहीं है। कृपया थोड़ी देर बाद देखें।",
        seeCoverage:"कवरेज देखें", most:"सबसे ज़्यादा कवरेज", even:"लगभग बराबर कवरेज", sources:"स्रोत", source:"स्रोत",
        onlyLabel:"केवल", back:"फ़ीड पर वापस", aiSummary:"पक्ष तटस्थ सारांश", aiSub:"तटस्थ संश्लेषण",
        autoTag:"स्वतः सारांश", autoFrom:"कवरेज से",
        autoNote:"यह शीर्षक सीधे कवरेज करने वाले एक आउटलेट से लिया गया है, पक्ष का तटस्थ सारांश तैयार किया जा रहा है।",
        framingTitle:"हर पक्ष इसे कैसे पेश कर रहा है", framingPending:"इस खबर का पूरा सारांश तैयार होने पर पक्षों की तुलना यहाँ दिखाई देगी।", framingThin:"सारांश बनाने के लिए पर्याप्त स्वतंत्र कवरेज नहीं।",
        framingTitleSingle:"स्रोत इसे कैसे कवर कर रहे हैं",
        whereLean:"स्रोत किस ओर झुके हैं",
        aiNote:"झुकाव हर प्रकाशक का वर्णन करता है और पक्ष के संपादक तय करते हैं, हर खबर के लिए नहीं। सारांश आउटलेट्स की अपनी कवरेज से स्वचालित रूप से तैयार होते हैं; आँकड़े स्रोतों से आते हैं।",
        barCaption:"इस खबर को कवर करने वाले आउटलेट, झुकाव के अनुसार", originalReports:"मूल रिपोर्टें",
        nonVoting:"अंतरराष्ट्रीय और बिना रेटिंग वाले आउटलेट सूची में दिखते हैं, पर बार में गिने नहीं जाते।",
        srcTitle:"समाचार स्रोत और रेटिंग", srcIntro:"पक्ष जिन आउटलेट्स को ट्रैक करता है, उनकी रेटिंग और कारण।",
        srcDisclaimer:"सभी रेटिंग अस्थायी हैं, रूब्रिक के विरुद्ध समीक्षित एक प्रलेखित शुरुआती बिंदु, अंतिम फ़ैसला नहीं। झुकाव प्रकाशन का वर्णन करता है, किसी एक लेख का नहीं, और अपील के लिए खुला है।",
        srcSignalsIntro:"“संकेत” उसी रूब्रिक के छह भाग हैं (रुख, फ़्रेमिंग, खबरों का चयन, स्रोत, स्वामित्व, क्रॉस-स्पेक्ट्रम पैनल जाँच); हर प्रविष्टि के नीचे के पैमाने वे तीन अक्ष हैं जिन्हें पक्ष अलग से देखता है (वैचारिक, आर्थिक, और सत्ता के प्रति रुख)। पूरा रूब्रिक और भार →",
        filterLean:"झुकाव", filterLang:"भाषा", langEN:"अंग्रेज़ी", langHI:"हिंदी", all:"सभी",
        ownership:"स्वामित्व", whyRated:"यह रेटिंग क्यों", signals:"संकेत", confidence:"विश्वास",
        contested:"विवादित", provisional:"अस्थायी", suggestFix:"सुधार सुझाएँ",
        methodTitle:"पक्ष कैसे काम करता है", m_doesH:"पक्ष क्या करता है",
        m_does:"पक्ष दिखाता है कि भारत का मीडिया हर खबर को कैसे कवर करता है — कवरेज, कवरेज का अंतर, और खबर कैसे आगे बढ़ती है, अंग्रेज़ी और हिंदी में।",
        m_ruleH:"मूल नियम",
        m_rule:"झुकाव का लेबल प्रकाशन का होता है, किसी एक लेख का नहीं, और कभी किसी एल्गोरिद्म का नहीं। पक्ष के संपादक एक निश्चित रूब्रिक से हर आउटलेट को झुकाव देते हैं। स्वचालित सारांश केवल कवरेज का वर्णन करता है; वह किसी की राजनीति तय नहीं करता। किसी खबर का बायस बार सीधा गणित है: हम गिनते हैं कि कवर करने वाले कितने आउटलेट किस ओर हैं। और यह एक-स्वामी-एक-वोट है: जब दो आउटलेट एक ही मूल कंपनी के हों, जैसे The Times of India और Navbharat Times, दोनों Times Group, तो वे अपने पक्ष में एक ही बार गिने जाते हैं, ताकि कोई एक कंपनी कई नामों से एक ही खबर छापकर बायस बार को झुका न सके। कवर करने वाला हर आउटलेट फिर भी दिखाया जाता है; बस उनका वोट एक साझा होता है, इसीलिए किसी पक्ष पर खबर “9 प्रकाशक · 13 मास्टहेड” पढ़ सकती है।",
        m_aiH:"सॉफ़्टवेयर क्या करता है, और क्या कभी नहीं करता",
        m_ai:"पक्ष पर स्वचालन ठीक तीन काम करता है, इससे ज़्यादा नहीं: एक ही घटना के लेखों को एक खबर में समूहित करना, तटस्थ सारांश लिखना, और एकत्र हेडलाइनों से हर पक्ष के फ़्रेमिंग नोट तैयार करना। मॉडल की भूमिका बस इतनी है। यह किसी आउटलेट का झुकाव तय नहीं करता, बायस बार तय नहीं करता, और किसी आउटलेट को दूसरे से ज़्यादा भार नहीं देता, वे निश्चित, संपादक-निर्धारित लेबल और सीधी गिनती हैं। यदि सारांश इंजन कुछ देर के लिए उपलब्ध न हो, तो खबर फिर भी एक कवर करने वाले आउटलेट से लिया गया शीर्षक (स्पष्ट रूप से स्वतः चिह्नित) के साथ प्रकाशित होती है, प्रतीक्षा नहीं करती।",
        m_orderH:"मुख्य फ़ीड किस क्रम में सजती है",
        m_order:"मुख्य पृष्ठ भारत-पहले है। खबरों को इस आधार पर क्रम दिया जाता है कि स्पेक्ट्रम भर के कितने अलग-अलग आउटलेट उन्हें कवर कर रहे हैं, और वे कितनी हाल की हैं, ताकि व्यापक रूप से कवर की गई ताज़ा खबर आगे रहे और पुरानी पीछे चली जाए। इस अंकगणित के ऊपर, भारतीय पाठक के लिए सबसे मायने रखने वाली कवरेज, राजनीति और शासन, अर्थव्यवस्था, अदालतें, बड़े आंदोलन और संशोधन, को उच्च-आयतन खेल और मनोरंजन से पहले प्राथमिकता दी जाती है, जो अपने अलग सेक्शन में रहते हैं। किसी खबर को उसकी राजनीति के कारण न आगे बढ़ाया जाता है न दबाया जाता है; यह भार एक निश्चित, प्रकाशित नियम है, किसी पक्ष के लिए संपादकीय पक्षपात नहीं।",
        m_freshH:"कोई खबर कितनी ताज़ा है",
        m_fresh:"हर खबर पर दिखने वाला समय उसमें शामिल सबसे नए स्रोत-लेख का वास्तविक प्रकाशन समय है, न कि जब हमारे सॉफ़्टवेयर ने उसे आख़िरी बार छुआ, इसलिए “2 घंटे पहले अपडेट” का अर्थ है कि खबर स्वयं लगभग दो घंटे पुरानी है। जैसे-जैसे नई कवरेज आती है पक्ष लगातार ताज़ा होता रहता है; जैसे-जैसे और आउटलेट इसे उठाते हैं, खबर का बार और सारांश अपडेट होते रहते हैं।",
        m_rateH:"हम किसी प्रकाशन को कैसे आँकते हैं",
        m_rateLede:"हम हर प्रकाशन को छह संकेतों पर आँकते हैं, हर एक को −2 से +2 तक अंक देकर एक स्कोर में जोड़ा जाता है, −10 (वाम) से +10 (दक्षिण):",
        m_rateFoot:"शून्य के पास के स्कोर केंद्र हैं; शून्य से जितना दूर, झुकाव उतना मज़बूत।",
        m_axisH:"भारत में “वाम” और “दक्षिण” का अर्थ",
        m_axis:"भारत में वाम और दक्षिण केवल अर्थशास्त्र के बारे में नहीं हैं। पक्ष एक सामाजिक-वैचारिक अक्ष (धर्मनिरपेक्ष ↔ हिंदुत्व) को एक संस्थागत अक्ष (सत्ता के आलोचक ↔ सत्ता के साथ) के साथ जोड़ता है, और आर्थिक रुख को अलग से देखता है। “वाम” और “दक्षिण” वर्णनात्मक हैं, अपमान नहीं, और एक ही कसौटी पूरे स्पेक्ट्रम पर लागू होती है।",
        m_partiesH:"भारत की पार्टियाँ मोटे तौर पर कहाँ हैं",
        m_parties:"ये लेबल विचारों का वर्णन करते हैं, टीमों का नहीं, और ये मोटे अनुमान हैं, क्योंकि पार्टियाँ समय के साथ बदलती हैं और कई क्षेत्रीय पार्टियाँ किसी एक रेखा पर ठीक से नहीं बैठतीं। आम समझ के अनुसार: वाम में CPI(M) और CPI जैसी कम्युनिस्ट और समाजवादी पार्टियाँ आती हैं, जो धर्मनिरपेक्ष और कल्याण-समर्थक, श्रमिक-पहले रुख से जुड़ी हैं; दक्षिण, सबसे प्रमुख रूप से भाजपा, हिंदुत्व-प्रभावित सांस्कृतिक राष्ट्रवाद और अधिक बाज़ार-समर्थक आर्थिक रुख से जुड़ी है; केंद्र बीच में फैला है, जहाँ कांग्रेस को अक्सर केंद्र-वाम कहा जाता है और कई क्षेत्रीय पार्टियाँ मुद्दे के हिसाब से रुख मिलाती हैं। याद रखें: पक्ष समाचार आउटलेट्स को आँकता है, पार्टियों को नहीं, किसी आउटलेट का झुकाव इस बारे में है कि वह खबरों को कैसे कवर करता है, इस बारे में नहीं कि वह किसे वोट देता है।",
        m_provH:"विश्वास, विवादित और अस्थायी",
        m_prov:"आज हर रेटिंग अस्थायी है: स्वामित्व, स्व-घोषित रुख और स्थापित प्रतिष्ठा पर आधारित एक प्रलेखित शुरुआती बिंदु, रूब्रिक के विरुद्ध समीक्षित, अंतिम फ़ैसला नहीं। हर एक के साथ एक विश्वास-स्तर दिखता है, और कुछ को ‘विवादित’ चिह्नित किया गया है जहाँ झुकाव सचमुच बहस में है या स्वामित्व हाल में बदला है।",
        m_readH:"पक्ष की खबर कैसे पढ़ें", m_appealH:"सुधार और अपील",
        m_appeal:"लगता है कोई रेटिंग ग़लत है? हमें आउटलेट, जिस रेटिंग से असहमत हैं, और कुछ ठोस उदाहरण, हेडलाइन या लेख, बताएँ, और हम उसे रूब्रिक के विरुद्ध फिर से देखेंगे। रेटिंग्स को चुनौती देने के लिए ही हैं।",
        footIndependence:"पक्ष एक स्वतंत्र परियोजना है और किसी दिखाए गए आउटलेट से संबद्ध नहीं है। झुकाव के लेबल अस्थायी हैं और अपील के लिए खुले हैं।",
      }
    };

    /* ---------------- analytics (consent-gated, cookieless) ---------------- */
    // Vercel Web Analytics via its SCRIPT-TAG integration (not the npm/@vercel/analytics
    // package, which needs a bundler Paksh deliberately doesn't have). It's cookieless, does
    // no cross-site fingerprinting, and is aggregate - the privacy-first posture we chose.
    // NOTHING loads or fires until the visitor accepts in the consent banner.
    const consentState = () => { try { return localStorage.getItem("paksh-consent") || ""; } catch(e){ return ""; } };  // "" | "granted" | "denied"
    const loadVercelAnalytics = () => {
      if (window.__pakshVA || consentState()!=="granted") return;
      window.__pakshVA = true;
      window.va = window.va || function(){ (window.vaq = window.vaq || []).push(arguments); };
      const s = document.createElement("script"); s.defer = true; s.src = "/_vercel/insights/script.js";
      document.head.appendChild(s);
    };
    /* ---------------- advertising (consent-gated, OFF until the visitor allows it) ---------------- */
    // The analytics consent above is NOT ad consent: its banner text promises "no ad-tracking", so
    // it can never authorise an ad network. Advertising has its own choice, stored separately as
    // "paksh-consent-ads" ("" undecided | "granted" | "denied"), never pre-selected. Google AdSense
    // (whose cookies and cross-site measurement are the reason this needs consent) is not in
    // static/index.html any more; this is the ONLY place it can be loaded, and only after "granted".
    const ADSENSE_PUBLISHER = "ca-pub-3441154254234680";
    const adsConsentState = () => { try { return localStorage.getItem("paksh-consent-ads") || ""; } catch(e){ return ""; } };
    const loadAdSense = () => {
      if (window.__pakshAds) return;
      window.__pakshAds = true;
      const s = document.createElement("script");
      s.async = true; s.crossOrigin = "anonymous";
      s.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" + ADSENSE_PUBLISHER;
      document.head.appendChild(s);
    };
    // track(name, props) - a no-op unless the user consented. Send only low-cardinality,
    // non-identifying props (topic, side, device class) - NEVER the search query text, a URL,
    // or anything that could single out a person. This is the one place events are emitted.
    const track = (name, props) => {
      try {
        if (consentState()!=="granted" || typeof window.va!=="function") return;
        window.va("event", { name, ...(props||{}) });
      } catch(e){}
    };
    const deviceClass = () => { try { const w=window.innerWidth||0; return w<768?"mobile":(w<1024?"tablet":"desktop"); } catch(e){ return "unknown"; } };

    /* ---------------- helpers ---------------- */
    const imgFor = (hue) => {
      const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='480' height='300'><defs><linearGradient id='a' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='hsl(${hue} 36% 44%)'/><stop offset='1' stop-color='hsl(${(hue+38)%360} 42% 19%)'/></linearGradient><radialGradient id='b' cx='28%' cy='22%' r='65%'><stop offset='0' stop-color='rgba(255,255,255,0.30)'/><stop offset='1' stop-color='rgba(255,255,255,0)'/></radialGradient></defs><rect width='480' height='300' fill='url(%23a)'/><rect width='480' height='300' fill='url(%23b)'/></svg>`;
      return `data:image/svg+xml,${encodeURIComponent(svg)}`;
    };
    const hueOf = (s) => { let h=0; for (const c of String(s||"")) h=(h*31+c.charCodeAt(0))%360; return h; };
    const biasPct = (lc) => { const tot=(lc.left+lc.center+lc.right)||1; return {left:Math.round(lc.left/tot*100), center:Math.round(lc.center/tot*100), right:Math.round(lc.right/tot*100)}; };
    const dominant = (b) => { const k=Object.keys(b).sort((x,y)=>b[y]-b[x])[0]; return {side:k, pct:b[k]}; };
    const lbl = (side, lang) => BIAS[side][lang] || BIAS[side].en;
    const confName = (c, lang) => (({en:{low:"Low",medium:"Medium",high:"High"},hi:{low:"कम",medium:"मध्यम",high:"उच्च"}}[lang])||{})[c] || c;

    // PAKSH 3.0/3.1 staging integration: optional override so a locally-served copy of this
    // SAME frontend can point its API calls at a remote backend (e.g. the Render staging
    // API) instead of same-origin /api/*. Empty string by default -> every fetch below is
    // byte-identical to before ("" + "/api/topics" === "/api/topics"), so production/_site/
    // behavior is completely unchanged. Checked in priority order:
    //   1. window.PAKSH_API_BASE - for a build/host that injects it deliberately (none does
    //      today; index.html carries no such script - see the 3.1 report for why that
    //      matters: index.html's content flows into _site/index.html on every
    //      export_static.py run, so a hardcoded value there would leak into production).
    //   2. localStorage "paksh_api_base" - a pure browser-runtime value nothing in source
    //      ever sets, so it can never be committed or exported. Set it from devtools to test
    //      staging locally: localStorage.setItem("paksh_api_base","https://paksh-staging-api.onrender.com")
    //      then reload; localStorage.removeItem("paksh_api_base") to go back to relative /api/*.
    const API_BASE = (typeof window!=="undefined" && window.PAKSH_API_BASE)
      || (typeof localStorage!=="undefined" && localStorage.getItem("paksh_api_base"))
      || "";
    // Paksh perf phase 1: _mode is a memoized Promise, resolved exactly once and reused by
    // every apiGet() call (no re-probing). The probe itself is bounded to 3s via
    // AbortController so a slow/sleeping backend can never hold the whole app hostage - a
    // timeout or any failure falls through to "static" exactly like the old unbounded catch
    // did. The probe's own /api/topics response body is kept in _topicsProbe and handed to
    // the FIRST real apiGet("topics") call instead of being fetched a second time - the only
    // change in observable behaviour is that topics is no longer requested twice.
    let _mode;
    let _topicsProbe;
    function detectMode(){
      // The published site has no API, so the probe was a guaranteed 404 before every first paint. It now
      // runs only where an API can exist: an explicit override, or a copy served on this computer.
      const host=(typeof location!=="undefined"&&location.hostname)||"";
      if(!_mode && !API_BASE && host && host!=="localhost" && host!=="127.0.0.1") _mode=Promise.resolve("static");
      if(!_mode) _mode=(async()=>{
        const ctrl=new AbortController();
        const timer=setTimeout(()=>ctrl.abort(),3000);
        try{
          const r=await fetch(API_BASE+"/api/topics",{signal:ctrl.signal});
          if(r.ok && (r.headers.get("content-type")||"").includes("json")){
            _topicsProbe=await r.json().catch(()=>undefined);
            return "api";
          }
        }catch(e){}
        finally{ clearTimeout(timer); }
        return "static";
      })();
      return _mode;
    }
    // Stable sentinel for a story id that resolved (per-id JSON fetch failed, and the id isn't
    // in the loaded feed/blindspot/archive data either) to genuinely not exist, as opposed to
    // "not fetched yet". Referential identity, not shape, is what callers check (=== , not a
    // property probe), so one shared object is enough - see the story-route effect below.
    const STORY_NOT_FOUND = { __notFound: true };
    async function apiGet(res){
      if(await detectMode()==="api"){
        if(res==="topics" && _topicsProbe!==undefined){ const d=_topicsProbe; _topicsProbe=undefined; return d; }
        const r=await fetch(API_BASE+"/api/"+res); if(r.ok && (r.headers.get("content-type")||"").includes("json")) return r.json();
      }
      const r=await fetch("/data/"+res+".json",{cache:"no-cache"}); if(!r.ok) throw new Error(res); const ct=(r.headers.get("content-type")||""); if(!ct.includes("json")) throw new Error("not-json:"+res); return r.json();
    }
    async function loadAll(front){
      // Only the feed is essential. Everything else is best-effort: one missing file must not blank the site.
      const soft=(res)=>apiGet(res).catch(()=>({}));
      const first=front?apiGet("front").catch(()=>apiGet("events")):apiGet("events");
      try { const [e,b,tp,sr,st,sc,fr]=await Promise.all([first,front?first.then(x=>x.gaps||soft("blindspots")):soft("blindspots"),soft("topics"),soft("sources"),soft("storylines"),soft("sections"),soft("freshness")]);
        return {partial:!!front, events:e.events||[], blindspots:b.events||(b.left_heavier||[]).concat(b.right_heavier||[]), gaps:{left:b.left_heavier||[], right:b.right_heavier||[], agg:b.aggregate||{}}, topics:tp.topics||[], sources:sr.sources||[], summary:sr.summary||{}, storylines:st.storylines||[], sections:sc.sections||[], freshness:fr||{}, failed:false}; }
      catch(err){ console.error(err); return {events:[],blindspots:[],gaps:{left:[],right:[],agg:{}},topics:[],sources:[],summary:{},storylines:[],sections:[],freshness:{},failed:true}; }
    }

    // These pages list stories beyond the front page, so they wait for the whole feed. The rest open from
    // front.json (a tenth of the size) and the full feed arrives behind them.
    const NEEDS_FULL=["section","topics","all-topics","my-paksh"];
    const topicSlug=(n)=>String(n).toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
    const _boot={search:null, topic:null, data:null, ready:null, detail:{}};   // what was loaded before the app took over the page

    const toCard = (e, lang) => {
      const lc = e.lean_counts || {left:0,center:0,right:0};
      // created_at on the CARD is the real article publish time (published_at) when we have
      // it, so "x ago" reflects when the news happened, not when our pipeline touched it.
      // No fallback: the few stories whose reports carry no date show none, rather than Paksh's own processing time.
      return { id:e.id, topic:e.topic, region:e.region||"India", srclang:e.lang||"en", created_at:(e.published_at||""),
        headline:(lang==="hi")?(e.title_hi||`${e.title} (अंग्रेज़ी में)`):e.title,
        lead:(lang==="hi"&&e.summary_hi)?e.summary_hi:e.summary,
        summary:(lang==="hi"&&e.summary_points_hi&&e.summary_points_hi.length)?e.summary_points_hi:(e.summary_points||[]),
        bias:biasPct(lc), counts:lc, sources:(lc.left+lc.center+lc.right)||e.total_sources||0,
        international:(e.international||0),
        importance:(typeof e.importance==="number"?e.importance:0),
        feed_rank:(typeof e.feed_rank==="number"?e.feed_rank:(typeof e.importance==="number"?e.importance:0)),
        unrated:Math.max(0,(e.source_count||0)-(lc.left+lc.center+lc.right)-(e.international||0)),
        blindspot:e.blindspot?e.blindspot.side:null,
        auto:e.summary_method==="extractive",
        storyline_id:e.storyline_id||null,
        outletIdx:e.outlets||null,
        img:e.image_url||"",
        image:e.image_url||imgFor(hueOf(e.topic||e.title)) };
    };

    // Keep each language view free of the OTHER language's script. The summary
    // engine occasionally writes a framing note in the wrong language; this drops
    // any bullet whose script doesn't match the active language, so the English
    // view never shows Devanagari (and vice-versa). A side left empty just shows
    // the usual "not enough unique coverage" note.
    const _DEV=/[ऀ-ॿ]/;
    const framingFor=(e,lang)=>{
      const src=(lang==="hi"&&e.framing_hi&&Object.keys(e.framing_hi).length)?e.framing_hi:(e.framing||{});
      const wantHi=lang==="hi"; const out={};
      Object.keys(src||{}).forEach(k=>{
        const arr=Array.isArray(src[k])?src[k]:(src[k]?[src[k]]:[]);
        out[k]=arr.filter(s=>typeof s==="string"&&s.trim()&&(wantHi?_DEV.test(s):!_DEV.test(s)));
      });
      return out;
    };
    const toDetail = (e, lang) => { const c=toCard(e,lang);
      c.coverage=e.coverage||{}; c.outlets=e.sources||[];
      c.framing=framingFor(e,lang);
      c.storyline=e.storyline||null;   // the saga thread this story belongs to (from the per-story JSON)
      // Phase 21G: verified, single-relationship context (a DIFFERENT mechanism from
      // storyline above - Stage-2-verified, one specific prior event, frozen snapshot).
      // Already fully shaped by reader_context.py at export time: only relationship_label
      // (bilingual {en,hi}), historical_event {id,title,date}, and optional delta_text ever
      // reach the browser - no relationship-type code, confidence, or evidence.
      c.story_context=e.story_context||null;
      c.notes=e.notes||[]; c.noHiSummary=!e.summary_hi; c.noHiFraming=!Object.keys(e.framing_hi||{}).length&&Object.keys(e.framing||{}).length>0;
      c.first_report_at=e.first_report_at||null; c.analysed_at=e.created_at||null;
      return c; };

    const isHi = (lang) => lang==="hi" ? "deva" : "";
    // Reading text is serif in BOTH scripts: Source Serif 4 (Latin) / Tiro Devanagari
    // Hindi (with extra leading). Chrome/labels keep isHi() -> "deva" (Plex Devanagari).
    const readCls = (lang) => lang==="hi" ? "read-hi" : "serif";





    /* ---------------- extra icons ---------------- */
    const ArrowUpRight=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M7 17 17 7M7 7h10v10"/></svg>;
    const Compass=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.2 7.8 14.1 14.1 7.8 16.2 9.9 9.9"/></svg>;
    const Globe=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 4 10 15 15 0 0 1-4 10 15 15 0 0 1-4-10 15 15 0 0 1 4-10Z"/></svg>;
    const Clock=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 7v5l3 2"/></svg>;
    const LinkIcon=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/></svg>;
    const Check=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6 9 17l-5-5"/></svg>;
    const ShareIcon=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 10.5 6.8-3.9M8.6 13.5l6.8 3.9"/></svg>;
    const Bookmark=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill={p.fill||"none"} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>;
    const User=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 21a8 8 0 0 0-16 0"/><circle cx="12" cy="7" r="4"/></svg>;
    const Help=(p)=><svg width={p.size||24} height={p.size||24} className={p.className||""} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/></svg>;

    /* ---------------- helpers ---------------- */
    const _ts=(iso)=>{ if(!iso) return NaN; let x=(""+iso).replace(" ","T"); if(!/[zZ]|[+\-]\d\d:?\d\d$/.test(x)) x+="Z"; return Date.parse(x); };
    const timeAgo=(iso,lang)=>{ const ts=_ts(iso); if(isNaN(ts)) return ""; const m=Math.max(0,(Date.now()-ts)/60000); const hi=lang==="hi";
      if(m<60) return hi?`${Math.round(m)} मिनट पहले`:`${Math.round(m)}m ago`;
      const h=m/60; if(h<24) return hi?`${Math.round(h)} घंटे पहले`:`${Math.round(h)}h ago`;
      const d=Math.round(h/24); return hi?`${d} दिन पहले`:`${d}d ago`; };
    // Absolute publish date+time, e.g. "6 Aug 2026, 2:14 PM" (en) / Devanagari locale (hi).
    // Shown ALONGSIDE the relative "x ago" so the timestamp is unambiguous on a story page.
    const absDate=(iso,lang)=>{ const ts=_ts(iso); if(isNaN(ts)) return ""; try{ return new Date(ts).toLocaleString(lang==="hi"?"hi-IN":"en-IN",{day:"numeric",month:"short",year:"numeric",hour:"numeric",minute:"2-digit",timeZone:"Asia/Kolkata"})+" IST"; }catch(e){ return ""; } };
    const tx=(lang,en,hi)=>lang==="hi"?hi:en;
    // Calendar day in India, whatever the reader's own timezone: "today" on Paksh means today in IST.
    const istDay=(ts)=>{ try{ return new Date(ts).toLocaleDateString("en-CA",{timeZone:"Asia/Kolkata"}); }catch(e){ return ""; } };
    const isTodayIST=(iso,now)=>{ const ts=_ts(iso); return !isNaN(ts) && istDay(ts)===istDay(now||Date.now()); };
    const hoursOld=(iso,now)=>{ const ts=_ts(iso); return isNaN(ts)?Infinity:Math.max(0,((now||Date.now())-ts)/3600000); };
    const STALE_HOURS=24;        // older than this and the site stops implying the news is current
    const DEVELOPING_HOURS=72;   // a thread counts as "developing" only while it is still being updated
    // Labels are claims, so each has a rule. "Most covered today" is used only when the story has a report
    // from today (IST) AND no other story from today has more rated publications.
    const ratedVotes=(c)=>{ const n=(c&&c.counts)||{}; return (n.left||0)+(n.center||0)+(n.right||0); };
    const leadLabel=(lead,cards,lang,now)=>{
      if(!lead) return "";
      if(isTodayIST(lead.created_at,now)){
        const most=(cards||[]).filter(c=>isTodayIST(c.created_at,now)).every(c=>ratedVotes(c)<=ratedVotes(lead));
        return most?tx(lang,"Most covered today","आज सबसे ज़्यादा कवरेज"):tx(lang,"Leading today","आज की प्रमुख खबर");
      }
      // "Widely" has to be earned: at least five rated publishers.
      return ratedVotes(lead)>=5?tx(lang,"Widely covered","व्यापक रूप से कवर"):tx(lang,"Lead story","मुख्य खबर");
    };
    const domSide=(bias)=>["left","center","right"].reduce((a,b)=>(bias[b]||0)>(bias[a]||0)?b:a,"left");
    const tword=(lang)=> (n)=> n===1?STR[lang].source:STR[lang].sources;
    const covLine=(story,lang)=>{ const d=domSide(story.bias); const tot=story.sources+(story.unrated||0)+(story.international||0); return `${story.bias[d]}% ${lbl(d,lang)} · ${tot} ${tot===1?STR[lang].source:STR[lang].sources}`; };
    // Newspaper count line: raw distinct-outlet counts L · C · R, plus n and age. Reads
    // straight from the real per-lean counts (never a hardcoded ratio).
    // Newspaper count caption with L/C/R labels (design card): "L 4 · C 9 · R 3 · n=16".
    // Hindi uses वा/कें/द short marks. Reads straight from the real per-lean owner counts.
    const countLine=(story,lang)=>{ const c=story.counts||{}; const L=c.left||0,C=c.center||0,R=c.right||0; const n=L+C+R; const ta=timeAgo(story.created_at,lang);
      const lab=lang==="hi"?["वा","कें","द"]:["L","C","R"]; return `${lab[0]} ${L} · ${lab[1]} ${C} · ${lab[2]} ${R} · n=${n}${ta?" · "+ta:""}`; };

    function Thumb({ src, topic, title, ratio, t, lang, className, eager, optional }) {
      const [err,setErr]=useState(false);
      const real=src && !err;
      if(optional && !real) return null;   // a photo that adds nothing when it fails leaves no hole
      const tp=lang==="hi"?(TOPIC_HI[topic]||topic):(topic||"News");
      return (
        <div className={`relative overflow-hidden ${t.soft} ${className||""}`} style={{aspectRatio:(eager&&!real)?"8 / 1":(ratio||"16 / 9")}}>
          {real
            ? <img src={src} alt={title||""} loading={eager?"eager":"lazy"} fetchpriority={eager?"high":undefined} decoding="async" referrerPolicy="no-referrer" onError={()=>setErr(true)} className="absolute inset-0 h-full w-full object-cover" />
            : <div className="absolute inset-0 flex items-center justify-center">
                <span className={`mono text-[11px] font-semibold uppercase tracking-[0.16em] ${t.tf} ${lang==="hi"?"deva":""}`}>{tp}</span>
              </div>}
        </div>
      );
    }
    // Initials, not favicons: the icons were fetched from google.com, which told Google which story a reader
    // had open and contradicted the privacy page.
    function OutletAvatar({ o, side, size }) {
      const s=size||26; const ring=(BIAS[side]&&BIAS[side].ink)||"#6B6557";
      return <span aria-hidden="true" className="grid shrink-0 place-items-center mono font-semibold text-white" style={{width:s,height:s,fontSize:s*0.42,backgroundColor:ring}}>{(o.source||"?")[0]}</span>;
    }

    /* ---------------- bias bars ---------------- */
    // Paksh 7: BiasSegments/MiniBar (the textured hatch/rule instrument) and their sole
    // callers (SecondaryStory, AlsoLeadingItem, WidestAgreement, DenseRow, BriefItem) were
    // removed as confirmed dead code - traced every call site and found each one only ever
    // reachable from another component that is itself never mounted from any live route.
    // BiasPill (6.3B.6) — the homepage's one bias grammar: a single rounded pill, three flat
    // solid segments (no hatch, no gradient, no border between them) proportional to the real
    // L/C/R counts, then "L n C n R n" beneath - no "n =", no percentages, no "sources". Used
    // by every card in the product (LeadStory, SectionCard, FeedRow, BriefRow, GridCard) -
    // the textured BiasSegments/MiniBar instrument it replaced is gone (see above).
    // Paksh 7: reads BIAS[k].color directly - the formerly-separate PILL_COLOR triad is
    // retired now that BIAS itself carries the same values (see the BIAS definition above).
    function BiasPill({ counts, t, lang, h, className }) {
      const L=counts.left||0,C=counts.center||0,R=counts.right||0;
      const barH=h||8;
      // Broken/segmented pill: three independently-rounded bars with a small visible gap
      // between them, rather than one continuous track — the approved coverage-indicator
      // redesign. Purely visual: the flexGrow proportions (and the Phase 32D neutral-notch
      // behaviour for a genuinely absent side, so a 2-of-3 story never reads identically to
      // a 3-of-3 story) are unchanged from the original single-bar version.
      const any=L>0||C>0||R>0;
      const gap=Math.max(2,Math.round(barH/3));
      const r=Math.max(2,Math.round(barH/3));
      const notch=<div style={{flexGrow:0,flexShrink:0,width:barH,borderRadius:r,background:t.line}}/>;
      const summary=lang==="hi"?`वामपंथी ${L}, मध्यमार्गी ${C}, दक्षिणपंथी ${R}`:`Left ${L}, Centre ${C}, Right ${R}`;
      return (
        <div className={className||""} role="img" aria-label={summary}>
          <div aria-hidden="true" className="flex w-full" style={{height:barH,gap}}>
            {any && (L>0 ? <div style={{flexGrow:L,flexBasis:0,borderRadius:r,background:BIAS.left.color}}/> : notch)}
            {any && (C>0 ? <div style={{flexGrow:C,flexBasis:0,borderRadius:r,background:BIAS.center.color}}/> : notch)}
            {any && (R>0 ? <div style={{flexGrow:R,flexBasis:0,borderRadius:r,background:BIAS.right.color}}/> : notch)}
          </div>
        </div>
      );
    }
    // Paksh 7: BiasBar and GapColumns removed as confirmed dead code (§A of the Phase 7
    // blueprint corrected the prior research here - both were only ever reachable through
    // SecondaryStory/BlindspotCard, which are themselves never mounted from any live route;
    // the CSS's own retirement comment for BiasSegments/GapColumns was accurate, not stale).
    const LeanBadge=({ side, lang, t })=> side==="unrated"
      ? <span className={`shrink-0 rounded mono px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide ${t.chip} ${t.tf}`}>{lang==="hi"?"अनरेटेड":"Unrated"}</span>
      : <span className="shrink-0 rounded mono px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white" style={{backgroundColor:BIAS[side].ink}}>{lbl(side,lang)}</span>;
    function AutoTag({ lang, t }) { return <span className={`inline-flex items-center gap-1 rounded mono px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide ${t.chip} ${t.tf}`}>{STR[lang].autoTag}</span>; }
    // Blindspot / Coverage-Gap badge — bordered clay pill with a dot (design mobile card). `side`
    // is the UNDER-covered side; shown as "COVERAGE GAP · {SIDE}" when a side is known.
    function BlindspotBadge({ side, t, lang }) {
      const sideLab=side&&BIAS[side]?lbl(side,lang):"";
      return (
        <span className={`inline-flex items-center gap-1.5 mono text-[9px] font-bold uppercase tracking-[0.12em] ${t.blind} ${t.blindSoft} ${lang==="hi"?"deva":""}`} style={{padding:"2px 6px",border:"1px solid #E0CBB9"}}>
          <span style={{width:5,height:5,borderRadius:9,background:"#75442E",display:"inline-block"}}/>
          {STR[lang].navOS}{sideLab?` · ${sideLab}`:""}
        </span>
      );
    }
    function Eyebrow({ topic, created_at, blindspot, storyline, t, lang }) {
      const tp=lang==="hi"?(TOPIC_HI[topic]||topic):topic; const face=lang==="hi"?"deva":"mono";
      return (
        <div className={`flex flex-wrap items-center gap-x-2 gap-y-1.5 ${face} text-[11px] font-medium uppercase tracking-[0.1em]`}>
          {blindspot && <BlindspotBadge side={blindspot} t={t} lang={lang} />}
          {storyline && <DevelopingChip t={t} lang={lang} />}
          <span className={t.ts}>{tp||"News"}</span>
          {created_at && <><span className={t.tf}>·</span><span className={t.tf}>{timeAgo(created_at,lang)}</span></>}
        </div>
      );
    }
    function SectionTitle({ children, t, lang, right }) {
      return (
        <div className={`mb-4 flex items-baseline justify-between gap-3 border-b pb-2 ${t.border}`}>
          <h2 className={`headline text-[15px] font-bold uppercase tracking-[0.08em] ${t.tp} ${isHi(lang)}`}>{children}</h2>
          {right}
        </div>
      );
    }

    /* ---------------- feed pieces (newspaper hierarchy) ---------------- */
    // BREAKING TICKER — the dark "DEVELOPING" strip above the masthead (design mobile prototype):
    // a pulsing dot + "DEVELOPING" label, then the freshest headlines cycling. Pure display of
    // real, recent headlines; no new data, no ranking change.
    function BreakingTicker({ cards, t, lang, open }) {
      const items=(cards||[]).slice(0,12).filter(c=>c.headline);
      if(!items.length) return null;
      const seq=items.concat(items);   // duplicated so the -50% keyframe loops seamlessly
      return (
        <div style={{background:"#15140F"}} className="overflow-hidden">
          <div className="mx-auto flex max-w-[1280px] items-center gap-3 px-4 sm:px-10" style={{height:30}}>
            <span className="flex shrink-0 items-center gap-1.5" style={{zIndex:1}}>
              <span className="pk-pulse" style={{width:6,height:6,borderRadius:9,background:"#C0392B",display:"inline-block"}}/>
              <span className="mono" style={{fontSize:9.5,fontWeight:700,letterSpacing:".18em",color:"#C89170"}}>{lang==="hi"?"ताज़ा खबर":"DEVELOPING"}</span>
            </span>
            <div className="relative min-w-0 flex-1 overflow-hidden" style={{height:30}}>
              <div className="pk-marquee flex items-center whitespace-nowrap" style={{position:"absolute",top:0,height:30,willChange:"transform"}}>
                {seq.map((c,i)=>(
                  <a key={i} href={"/story/"+encodeURIComponent(c.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open&&open(c.id); }} className={`no-underline ${readCls(lang)}`} style={{color:"rgba(244,241,234,.9)",fontSize:12.5,marginRight:26,display:"inline-flex",alignItems:"center"}} aria-hidden={i>=items.length?"true":undefined} tabIndex={i>=items.length?-1:undefined}>
                    <span style={{color:"#C89170",marginRight:11}}>•</span>{c.headline}
                  </a>
                ))}
              </div>
            </div>
          </div>
        </div>
      );
    }
    // 6.3B.6: DateStrip retired - National/International + a short date now live inside
    // Header's single nav rail (home view only), and the story/outlet/gap tally it used to
    // print is gone entirely (masthead-area statistics, not journalism; the ink-band number
    // near Coverage Gaps already carries the one count worth making prominent).
    // LEAD — the most-covered story of the moment, given the largest type + full bias
    // instrument with the printed scale. Text-forward; a single 2:1 image if one exists.
    // LEAD — the single most-covered story, at 54px on desktop / 31px on mobile: the one
    // dominant moment that gives the eye somewhere to land (design 2a/2c). Text-forward,
    // no image. The bias block sits beside the lead paragraph on desktop, below on mobile;
    // every count/width is live (BiasSegments flex-grow = bias%, computed from L/C/R owners).
    function LeadStory({ story, t, lang, onOpen, label }) {
      const c=story.counts||{left:0,center:0,right:0};
      const tp=lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic;
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }} className="block no-underline group cursor-pointer">
          {/* the lead photo lives inside the lead-story composition itself, not as a
              standalone masthead-adjacent banner - same Thumb component every other
              card uses, editorial 16:9 crop, bounded by the main well's own column.
              No photo: no frame. A photo that fails to load shrinks to a thin band. */}
          {story.img && <Thumb src={story.img} topic={story.topic} title={story.headline} ratio="16 / 9" t={t} lang={lang} className="mb-5" eager />}
          <div className={`eyebrow accent-clay ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{label||tx(lang,"Lead story","मुख्य खबर")}{tp?` · ${tp}`:""}</div>
          <h2 className={`headline pk-rise mt-3 text-[36px] sm:text-[44px] lg:text-[54px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-4`} style={{lineHeight:lang==="hi"?1.12:1.04,letterSpacing:lang==="hi"?0:"-0.024em",textWrap:"balance"}}>{story.headline}</h2>
          <div className="mt-5 grid gap-6 lg:grid-cols-[1fr_250px] lg:gap-8">
            {story.lead && <p className={`text-[16px] lg:text-[17.5px] ${t.ts} ${readCls(lang)} lc-4`} style={{lineHeight:lang==="hi"?1.85:1.6,textWrap:"pretty"}}>{story.lead}</p>}
            <div>
              {/* one rounded BiasPill - the bar alone carries the distribution; the
                  legend below is what teaches a new reader what the colours mean, shown
                  once here rather than as a repeated caption on every card site-wide. */}
              {/* Phase 41: the legend named the colours but never said what the bar counts.
                  Desktop only (md+) - the mobile lead is deliberately left exactly as it was:
                  a one-line caption above the bar, and the per-lean counts beside each label. */}
              <div className={`hidden md:block mb-2 mono text-[9.5px] leading-[1.5] tracking-[0.02em] ${t.tf} ${lang==="hi"?"deva":""}`}>{STR[lang].barCaption}</div>
              <BiasPill counts={c} t={t} lang={lang} h={10} />
              <div className="mt-2.5 flex items-center gap-3.5">
                {["left","center","right"].map(k=>(
                  <span key={k} className={`inline-flex items-center gap-1.5 mono text-[9.5px] font-medium uppercase tracking-[0.06em] ${t.tf} ${lang==="hi"?"deva":""}`}>
                    <span aria-hidden="true" style={{width:7,height:7,borderRadius:1.5,background:BIAS[k].color,display:"inline-block"}}/>{lbl(k,lang)}<span className="hidden md:inline">{" "}{c[k]||0}</span>
                  </span>
                ))}
              </div>
              <div className={`mt-3 text-[11px] font-medium uppercase tracking-[0.06em] ${t.tp} ${lang==="hi"?"deva":""}`}><span style={{borderBottom:`1px solid ${t.ink}`,paddingBottom:2}}>{lang==="hi"?"सभी पक्ष पढ़ें":"Read all sides"} →</span></div>
            </div>
          </div>
        </a>
      );
    }
    // Paksh 7: SecondaryStory, DenseRow, and SpectrumRail removed as confirmed dead code -
    // none had a live call site (SecondaryStory/DenseRow) or any call site at all
    // (SpectrumRail) anywhere reachable from the routed app.
    function FeedRow({ story, t, lang, onOpen }) {
      // 6.3B.6: BiasPill instead of MiniBar (hatch-textured) + inline L/C/R text - covLine()
      // stays untouched since GridCard on StoryPage also uses it and isn't in scope yet.
      const c=story.counts||{left:0,center:0,right:0};
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }} className={`no-underline group flex cursor-pointer gap-4 border-b pb-6 ${t.border}`}>
          <div className="min-w-0 flex-1">
            <Eyebrow topic={story.topic} created_at={story.created_at} blindspot={story.blindspot} storyline={story.storyline_id} t={t} lang={lang} />
            <h3 className={`headline mt-1.5 text-lg sm:text-xl leading-[1.18] lc-3 ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`}>{story.headline}</h3>
            <div className="mt-2.5 w-28 sm:w-36"><BiasPill counts={c} t={t} lang={lang} h={8} /></div>
          </div>
          {story.img && <div className="shrink-0"><Thumb src={story.img} topic={story.topic} title={story.headline} ratio="1 / 1" t={t} lang={lang} className="w-24 sm:w-32 rounded-md" /></div>}
        </a>
      );
    }
    // Paksh 7: BriefItem and BlindspotCard removed as confirmed dead code - neither had a
    // live call site anywhere reachable from the routed app (see styles.css's own retirement
    // comment for BiasSegments/GapColumns, confirmed accurate). BriefRow (below, unrelated
    // despite the similar name) remains the live compact-row component; the stand-alone
    // blindspot treatment BlindspotCard offered is not currently replicated anywhere -
    // flagged as an open item in the Phase 7 report rather than guessed at here.
    // 6.3B.8: BiasPill instead of MiniBar (hatch) + covLine's "58% Centre · 9 sources" text -
    // same bias grammar as SectionCard/FeedRow/BriefRow, no legacy percentage anywhere on the
    // three surfaces that reuse this card (StoryPage related stories, TopicPage, SearchPage).
    function GridCard({ story, t, lang, onOpen }) {
      const c=story.counts||{left:0,center:0,right:0};
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }} className={`block no-underline group cursor-pointer overflow-hidden border ${t.surface} ${t.border}`}>
          {story.img && <Thumb src={story.img} topic={story.topic} title={story.headline} ratio="16 / 9" t={t} lang={lang} />}
          <div className="p-4">
            <Eyebrow topic={story.topic} created_at={story.created_at} blindspot={story.blindspot} storyline={story.storyline_id} t={t} lang={lang} />
            {/* Paksh 7: adopts pk-text-headline (18px/1.24) - was text-[17px] leading-[1.2],
                a 1px consolidation with SectionCard below, per the type scale's own
                documented intent ("card/grid headline (GridCard, SectionCard)"). */}
            <h3 className={`headline pk-text-headline mt-1.5 lc-3 ${t.tp} ${readCls(lang)}`}>{story.headline}</h3>
            <div className="mt-3 flex items-end justify-between gap-3">
              <BiasPill counts={c} t={t} lang={lang} h={8} className="flex-1" />
              <CardClip story={story} t={t} lang={lang} />
            </div>
          </div>
        </a>
      );
    }

    /* ---------------- shell ---------------- */
    // Paksh 7: RegionSelect removed as confirmed dead code - never mounted from any live
    // route. It was a redundant, unmounted duplicate of the National/International toggle
    // already live in Masthead (below) - its seven-state dropdown was permanently disabled
    // (no backing state-level data exists anywhere in the pipeline, see database.py's event
    // `region` field, which is strictly binary India/World). Do not revive this shell for a
    // future state-level selector; build one fresh once real state data exists.

    // UtilityStrip (dark-mode toggle rail) retired 6.3B.10 - already unreachable from any
    // live route since the toggle was pulled from Header back in 6.3B.4.
    // Language switch — the design's bordered EN/हिं toggle. Active side fills with ink,
    // inactive stays paper. 44px tap target on mobile. No caps on Devanagari.
    function LangToggle({ t, lang, setLang, dark }) {
      return (
        <span className="flex" style={{border:`1px solid ${t.ink}`}}>
          {["en","hi"].map(l=>{ const on=lang===l;
            return (
              <button key={l} onClick={()=>setLang(l)} lang={l} aria-pressed={on} aria-label={l==="en"?"English":"हिन्दी"}
                className={`flex items-center justify-center ${l==="hi"?"deva":""}`}
                style={{minWidth:40,minHeight:30,padding:"0 11px",
                  font:l==="en"?"500 11px/1 'IBM Plex Sans',sans-serif":"400 14px/1 'IBM Plex Sans Devanagari',sans-serif",
                  letterSpacing:l==="en"?".1em":0,
                  background:on?t.ink:"transparent", color:on?(dark?"#201F1C":"#F4F1EA"):t.ink}}>
                {l==="en"?"EN":"हिं"}
              </button>
            );
          })}
        </span>
      );
    }
    // Masthead (6.3B.6) — one compact editorial header, not a UI toolbar. Masthead row:
    // empty left (Support moved to a temporary floating control, see FloatingSupport) ·
    // CENTRED पक्ष wordmark (true optical centre - the grid's two flanking [1fr] columns
    // stay equal width regardless of what's in them, so the logo centres on the page even
    // with an empty left side) · language/help/account on the right. Below it, ONE compact
    // nav rail: the section links, then (home view only) National/International as an
    // editorial section switch + a short date, then the one search affordance - not four
    // separate stacked bands (nav / bias legend / date strip) like before 6.3B.6.
    // Masthead (6.3B.8) — ONE publication masthead for every route, replacing the old
    // Header/InteriorMasthead split. Never sticky (in normal document flow, so it scrolls
    // away with the page — the only sticky rule anywhere in this codebase was Header's own
    // `sticky top-0`, now gone). Background is the same paper-white token as the page body
    // (`t.bg`, not the old glass-blur `t.nav`), so there's no visible seam between masthead
    // and content.
    //
    // Three zones in the masthead row: context (left) · पक्ष wordmark (centre) · utility
    // (right, generously spaced — language / help / Lens / Saved / account are each their
    // own control, not one packed cluster).
    //
    // Below that row, AT MOST one further line: reading pages (story/blindspot) get NONE -
    // their context (back, topic, save/share) already lives in the row itself, so the
    // masthead is a single unit for them. Every other route gets one restrained contextual/
    // navigation line (the 5 section links, National/International + date on home only, a
    // quiet search icon) - this is the "masthead + one line" shape the design explicitly
    // approves, not the old 4-band identity/nav/scope/search architecture.
    function Masthead({ t, lang, setLang, go, view, auth, openHelp, savedCount, regionFilter, setRegionFilter, story, sectionLabel, openTopic, saved, onToggleSave, followingStory, onToggleFollowStory, query, setQuery }) {
      const isReading = view==="story" || view==="blindspot" || view==="storyline";
      const [copied,setCopied]=useState(false);
      const copy=()=>{ try{ navigator.clipboard.writeText(window.location.href); setCopied(true); setTimeout(()=>setCopied(false),1600);}catch(e){} };
      // Native share (mobile action row) - Web Share API where the browser has it, the same
      // clipboard-copy fallback otherwise. A cancelled native share sheet (AbortError) is a
      // normal outcome, not a failure: no fallback, no "copied" confirmation, no error shown.
      // Any OTHER failure (share unavailable mid-call, permission denied, etc.) falls back to
      // copy() exactly like a browser with no navigator.share at all.
      const share=()=>{
        const shareData={ title:(story&&story.headline)||"", text:(story&&story.headline)||"", url:window.location.href };
        if(navigator.share){
          navigator.share(shareData).catch(e=>{ if(e&&e.name==="AbortError") return; copy(); });
        } else {
          copy();
        }
      };
      const tp = story ? (lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic) : "";
      const region = story ? (lang==="hi"?(story.region==="World"?"विश्व":"भारत"):(story.region||"India")) : "";
      // Primary nav priority: National/International (home-only feed filters) · Coverage
      // Gaps · Sections · Search. Sources/Method demoted out of this row — still reachable
      // from the footer's own link list — and Top Stories dropped as a nav item since the
      // centered पक्ष wordmark already goes home.
      const NAV=[["blindspot",STR[lang].navOS,true],["topics",ui("sections",lang),false]];
      const navCell=`relative text-[11px] font-semibold uppercase ${lang==="hi"?"deva":""}`;
      const navCellStyle={padding:"11px 20px",borderRight:`1px solid ${t.line}`,letterSpacing:lang==="hi"?0:".04em"};
      const initials=(email)=>{ const s=(email||"").trim(); return s?s[0].toUpperCase():"?"; };
      // Desktop-only expandable search: collapsed to an icon by default, expands into an
      // inline field on click (never a full-width overlay), collapses again on Escape,
      // blur/outside-click, or a submitted search. Mobile search is untouched elsewhere.
      // Seeded open on a cold load straight into /search (view is already "search" at the
      // very first render in that case), and re-opened on any later arrival too - a direct
      // link, or Back/Forward restoring a search URL - so the masthead field, not just the
      // underlying query state, always shows what's actually active.
      const [searchOpen,setSearchOpen]=useState(()=>view==="search");
      const searchRef=useRef(null);
      const searchWrapRef=useRef(null);
      useEffect(()=>{ if(view==="search") setSearchOpen(true); },[view]);
      useEffect(()=>{ if(searchOpen && searchRef.current) searchRef.current.focus(); },[searchOpen]);
      useEffect(()=>{
        if(!searchOpen) return;
        const onDown=(e)=>{ if(searchWrapRef.current && !searchWrapRef.current.contains(e.target)) setSearchOpen(false); };
        document.addEventListener("mousedown",onDown);
        return ()=>document.removeEventListener("mousedown",onDown);
      },[searchOpen]);
      // Type-to-search: the moment a genuine keystroke leaves a real query in the field and
      // we aren't already on the search route, jump there ONCE (a real pushState, so Back
      // still returns to wherever the reader started). This lives in the change handler
      // itself, NOT a useEffect keyed on `query`/`view` - an effect re-runs for reasons that
      // have nothing to do with typing (most importantly Back/Forward changing `view`), and
      // would otherwise immediately re-navigate to /search the instant the reader tries to
      // leave it, since the field's stale text is still sitting in state. Tying the check to
      // the change EVENT means it only ever fires from an actual keystroke.
      // navigatingRef only guards the rapid-typing case: `view` is a prop and updates async,
      // so a second keystroke fired before React re-renders would otherwise see the same
      // stale "not on search yet" view and push a second history entry. It's re-armed once
      // `view` genuinely confirms arrival - not on every render, so Back doesn't re-trip it.
      const navigatingRef=useRef(false);
      useEffect(()=>{ if(view==="search") navigatingRef.current=false; },[view]);
      const onSearchChange=(v)=>{
        setQuery&&setQuery(v);
        const q=(v||"").trim();
        if(q && view!=="search" && !navigatingRef.current){ navigatingRef.current=true; go(`search?q=${encodeURIComponent(q)}`); }
      };
      const runSearch=()=>{ const q=(query||"").trim(); go(q?`search?q=${encodeURIComponent(q)}`:"search"); };
      const clearSearch=()=>setQuery&&setQuery("");
      return (
        <div className={t.bg} style={{borderBottom:`1px solid ${t.ink}`}}>
          <div className="mx-auto max-w-[1280px] px-4 sm:px-10">
            <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 py-4 sm:py-5">
              <div className="min-w-0">
                <div className="flex min-w-0 items-center gap-3 sm:gap-4">
                  {isReading && (
                    <>
                      <button onClick={()=>go("home")} className={`inline-flex shrink-0 items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp}`} style={{letterSpacing:lang==="hi"?0:".1em"}}><ArrowLeft size={14}/> <span className="hidden sm:inline">{STR[lang].back}</span></button>
                      {(story||sectionLabel) && <span className={`hidden sm:inline truncate eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{story?`${tp} · ${region}`:sectionLabel}</span>}
                    </>
                  )}
                  <LangToggle t={t} lang={lang} setLang={setLang} dark={false} />
                </div>
              </div>
              <button onClick={()=>go("home")} className="flex items-baseline justify-center" aria-label="Paksh home">
                <span className={`brand-hi leading-none ${t.tp}`} style={{fontSize:26}}>पक्ष</span>
              </button>
              <div className="flex items-center justify-end gap-4 sm:gap-6">
                {isReading && story && (
                  <div className="hidden shrink-0 items-center gap-3 sm:flex">
                    {authOn() && onToggleSave && <SaveButton story={story} saved={saved||new Set()} onToggle={onToggleSave} t={t} lang={lang} />}
                    {authOn() && onToggleFollowStory && <FollowButton on={!!followingStory} onToggle={()=>onToggleFollowStory(story)}
                      labelOn={lang==="hi"?"फ़ॉलो हो रहा है":"Following"} labelOff={lang==="hi"?"+ फ़ॉलो":"+ Follow"} t={t} lang={lang} />}
                    <button onClick={copy} className={`inline-flex items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp}`} style={{letterSpacing:lang==="hi"?0:".1em"}}>{copied?<><Check size={13}/> {lang==="hi"?"कॉपी":"Copied"}</>:<><LinkIcon size={13}/> {lang==="hi"?"शेयर":"Share"}</>}</button>
                  </div>
                )}
                {openHelp && <a href="/about" onClick={e=>{ e.preventDefault(); openHelp(); }} className={`hidden sm:inline ${t.tf} hover:${t.tp}`} aria-label={lang==="hi"?"पक्ष कैसे पढ़ें":"How Paksh works"}><Help size={15}/></a>}
                {!isReading && authOn() && auth && <button onClick={()=>go("lens")} className={`hidden lg:inline text-[11px] font-medium ${view==="lens"?t.tp:`${t.ts} hover:${t.tp}`} ${lang==="hi"?"deva":""}`}>{lang==="hi"?"मेरा रीडिंग लेंस":"My Reading Lens"}</button>}
                {/* My Paksh nav entry point intentionally removed — current product decision,
                    independent of this rollback; the my-paksh view/page below is otherwise
                    untouched but no longer reachable from the UI. */}
                {!isReading && authOn() && auth && <button onClick={()=>go("saved")} aria-label={lang==="hi"?"सहेजी खबरें":"Saved"} className={`inline-flex items-center gap-1 mono text-[12px] ${view==="saved"?t.tp:`${t.tf} hover:${t.tp}`}`}><span aria-hidden="true">✂</span>{savedCount||0}</button>}
                {authOn() && (auth
                  ? <button onClick={()=>go("account")} aria-label={lang==="hi"?"मेरा खाता":"My account"} title={(auth.user&&auth.user.email)||""} className={`grid place-items-center text-[13px] font-semibold ${t.tp} ${t.soft}`} style={{width:34,height:34,border:`1px solid ${t.ink}`,fontFamily:"'Source Serif 4',Georgia,serif"}}>{initials(auth.user&&auth.user.email)}</button>
                  : <button onClick={()=>go("login")} className={`text-[10px] font-semibold uppercase ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{border:`1px solid ${t.ink}`,padding:"9px 13px",letterSpacing:lang==="hi"?0:".05em"}}>{lang==="hi"?"साइन इन":"Sign in"}</button>)}
              </div>
            </div>
            {/* Phase 34 (PD-2): Save/Follow live in the desktop action row above (`sm:flex`,
                untouched), which stays display:none below `sm` because it has no room next to
                the frozen wordmark/language-toggle bar at phone widths. Rather than cram both
                pill buttons into that same cramped row (real overflow risk at ~375px), the same
                two existing buttons - same components, same labels, same active/inactive
                styling - get one extra mobile-only line here. Nothing above this line changes
                for any viewport.
                Post-launch mobile-share fix: a third action, Share, joins this row - the one
                mobile parity gap the P1 pass above deliberately deferred. No auth gate (sharing
                needs no login, unlike Save/Follow); same border-button visual language, native
                Web Share where supported, the same clipboard-copy fallback/confirmation the
                desktop action already uses otherwise. The desktop action above is untouched. */}
            {isReading && story && (
              <div className="flex items-center gap-3 pb-3 sm:hidden">
                {authOn() && onToggleSave && <SaveButton story={story} saved={saved||new Set()} onToggle={onToggleSave} t={t} lang={lang} />}
                {authOn() && onToggleFollowStory && <FollowButton on={!!followingStory} onToggle={()=>onToggleFollowStory(story)}
                  labelOn={lang==="hi"?"फ़ॉलो हो रहा है":"Following"} labelOff={lang==="hi"?"+ फ़ॉलो":"+ Follow"} t={t} lang={lang} />}
                <button type="button" onClick={share}
                  aria-label={copied?(lang==="hi"?"लिंक कॉपी हो गया":"Link copied"):(lang==="hi"?"यह खबर शेयर करें":"Share this story")}
                  className={`inline-flex items-center gap-1.5 border px-3 py-1.5 text-[12px] font-semibold ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`}>
                  {copied?<><Check size={14}/> {lang==="hi"?"लिंक कॉपी हुआ":"Link copied"}</>:<><ShareIcon size={14}/> {lang==="hi"?"शेयर":"Share"}</>}
                </button>
              </div>
            )}
            {!isReading && (
              <nav className="hidden items-stretch md:flex" style={{borderTop:`1px solid ${t.ink}`}}>
                {/* National/International are feed filters, but they're primary Paksh nav
                    destinations regardless of which page you're currently reading - they used
                    to disappear on every non-home view (including Search), which read as
                    broken navigation. Clicking either now also returns you to the (filtered)
                    front page if you weren't already there. */}
                <button onClick={()=>{ setRegionFilter&&setRegionFilter("National"); if(view!=="home") go("home"); }} className={`${navCell} ${view==="home"&&regionFilter!=="International"?t.tp:t.ts} hover:${t.tp}`} style={navCellStyle}>
                  {ui("National",lang)}{view==="home"&&regionFilter!=="International" && <span style={{position:"absolute",left:0,right:0,bottom:-1,height:2,background:t.ink}}/>}
                </button>
                <button onClick={()=>{ setRegionFilter&&setRegionFilter("International"); if(view!=="home") go("home"); }} className={`${navCell} ${view==="home"&&regionFilter==="International"?t.tp:t.ts} hover:${t.tp}`} style={navCellStyle}>
                  {ui("International",lang)}{view==="home"&&regionFilter==="International" && <span style={{position:"absolute",left:0,right:0,bottom:-1,height:2,background:t.ink}}/>}
                </button>
                {/* Phase 40B: real <a href> - these are public destinations (Coverage Gaps,
                    Sections), unlike National/International above (feed filters, no URL of
                    their own). Phase 40A found these onClick-only, invisible to a crawler. */}
                {NAV.map(([k,label,clay])=>(
                  <a key={k} href={"/"+k} onClick={e=>{ e.preventDefault(); go(k); }} className={`${navCell} hover:${t.tp} ${view===k?t.tp:(clay?t.blind:t.ts)}`} style={navCellStyle}>
                    {label}{view===k && <span style={{position:"absolute",left:0,right:0,bottom:-1,height:2,background:t.ink}}/>}
                  </a>
                ))}
                {/* desktop expandable search — collapsed icon by default; click expands an
                    inline field around it rather than navigating away or opening an overlay.
                    Open state grows into whatever nav-row space the fixed pills (National ·
                    International · Coverage Gaps · Sections) leave behind - flex-1/min-w-0 on
                    the outer wrapper claims that space, the inner box is right-anchored
                    (ml-auto) inside it and capped so it stays editorial, not a full-bleed
                    SaaS bar, at very wide viewports. */}
                <div ref={searchWrapRef} className={`flex items-center ${searchOpen?"flex-1 min-w-0":"shrink-0 ml-auto"}`}>
                  {searchOpen ? (
                    <div className="ml-auto flex w-full items-center gap-2 px-3" style={{maxWidth:520}}>
                      <Search size={13} className={`shrink-0 ${t.tf}`}/>
                      <input ref={searchRef} value={query||""} onChange={e=>onSearchChange(e.target.value)}
                        onKeyDown={e=>{ if(e.key==="Enter") runSearch(); else if(e.key==="Escape") setSearchOpen(false); }}
                        aria-label={STR[lang].search} placeholder={STR[lang].search} className={`min-w-0 flex-1 bg-transparent outline-none text-[13px] ${t.tp} ${readCls(lang)}`}
                        style={{borderBottom:`1px solid ${t.ink}`,paddingBottom:2}} />
                      {query && <button onClick={clearSearch} aria-label={lang==="hi"?"खोज साफ़ करें":"Clear search"} className={`shrink-0 ${t.tf} hover:${t.tp}`}><X size={13}/></button>}
                    </div>
                  ) : (
                    <button onClick={()=>setSearchOpen(true)} className={`flex items-center ${t.tf} hover:${t.tp}`} style={{padding:"0 18px",borderLeft:`1px solid ${t.line}`}} aria-label={STR[lang].search}><Search size={14}/></button>
                  )}
                </div>
              </nav>
            )}
          </div>
        </div>
      );
    }
    function BottomNav({ t, lang, view, go, auth }) {
      // Front · Gaps · Search · Sections — same drawer whether signed in or not. My Paksh tab
      // intentionally removed (current product decision, independent of this rollback); the
      // my-paksh view/page is otherwise untouched but no longer reachable from the UI.
      // Login lives ONLY in the top-right; Saved sits behind the account button there.
      const items=[["home",lang==="hi"?"मुख":"Front",Home],["blindspot",lang==="hi"?"अंतर":"Gaps",Eye],["search",ui("searchTab",lang),Search],
        ["topics", ui("sections",lang), Grid]];
      const active=(k)=>view===k;
      return (
        <nav className={`fixed inset-x-0 bottom-0 z-40 border-t md:hidden ${t.border} ${t.nav}`}>
          <div className="flex">
            {items.map(([k,label,Ic])=>(<button key={k} onClick={()=>go(k)} aria-current={active(k)?"page":undefined} className={`flex flex-1 flex-col items-center gap-0.5 py-2 ${active(k)?t.tp:t.tf}`}><Ic size={19}/><span className={`text-[9.5px] font-semibold ${lang==="hi"?"deva":""}`}>{label}</span></button>))}
          </div>
        </nav>
      );
    }
    function Footer({ t, lang, go }) {
      return (
        <footer className={`mt-12 border-t ${t.border} ${t.surface}`}>
          <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-9">
            <div className="flex flex-wrap items-end justify-between gap-6">
              <div className="max-w-md">
                <div className="flex items-baseline gap-1.5"><span className={`brand-hi text-xl ${t.tp}`}>पक्ष</span><span className={`text-[15px] font-semibold uppercase tracking-[0.24em] ${t.tp}`}>Paksh</span></div>
                <p className={`mt-2 text-[12.5px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{STR[lang].footIndependence}</p>
                {/* Support lives once in the masthead (♥ Support) + the footer link row below;
                    the big footer CTA was a duplicate and has been removed. */}
              </div>
              <div className="flex flex-wrap gap-x-6 gap-y-2">
                {/* Phase 40B: public destinations are real <a href> so crawlers can reach them
                    without running JS (Phase 40A: every one of these was onClick-only, invisible
                    to link-extraction). "settings" stays a button - it's a private/account
                    destination (noindex,nofollow), not public editorial content. */}
                {[["about",STR[lang].navMethod],["sources",STR[lang].navSrc],["blindspot",STR[lang].navOS],["topics",ui("sections",lang)],["support",lang==="hi"?"सहयोग":"Support"],["contact",lang==="hi"?"संपर्क":"Contact"],["privacy",lang==="hi"?"गोपनीयता":"Privacy"]].map(([k,l])=>(
                  <a key={k} href={"/"+k} onClick={e=>{ e.preventDefault(); go(k); }} className={`text-[13px] font-medium ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{l}</a>
                ))}
                <a href="/contact" onClick={e=>{ e.preventDefault(); _adIntent=true; go("contact"); }} className={`text-[13px] font-medium ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{tx(lang,"Advertise","विज्ञापन दें")}</a>
                <button onClick={()=>go("settings")} className={`text-[13px] font-medium ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{lang==="hi"?"सेटिंग्स":"Settings"}</button>
              </div>
            </div>
            {/* Sponsor credit - renders nothing until a sponsor is configured in SPONSOR */}
            <SponsorSlot t={t} lang={lang} className="mt-7" />
            {/* Corporate attribution, folded into the existing legal line rather than a new
                block - only the company name itself is a link (opens Redstocks' own site in a
                new tab; noopener+noreferrer since it's an external destination). */}
            <div className={`mt-7 border-t pt-5 ${t.border} mono text-[10.5px] uppercase tracking-wide ${t.tf}`}>
              {lang==="hi"
                ? <>© 2026 पक्ष · <a href="https://www.redstockstechnology.com/" target="_blank" rel="noopener noreferrer" className={`hover:${t.tp} hover:underline`}>Redstocks Technology</a> द्वारा निर्मित</>
                : <>© 2026 Paksh · Built by <a href="https://www.redstockstechnology.com/" target="_blank" rel="noopener noreferrer" className={`hover:${t.tp} hover:underline`}>Redstocks Technology</a></>
              }
            </div>
          </div>
        </footer>
      );
    }

    /* ---------------- HOME ---------------- */
    // Ad slot. With a live ADSENSE_CLIENT this is a responsive AdSense unit. With AdSense OFF
    // (the default) it renders the print-CLASSIFIEDS placeholder from the design: a 2px ink
    // frame + "Advertisement · Classifieds" label bar, DELIBERATELY walled off from editorial
    // so an ad can never be mistaken for a story (FLAG 1). No script, no cookie, no tracking.
    // The placeholder copy is an honest "space available" invitation, never a fabricated listing.
    function AdSlot({ t, lang, slot, format, h }) {
      React.useEffect(()=>{ if(ADSENSE_CLIENT){ try{ (window.adsbygoogle=window.adsbygoogle||[]).push({}); }catch(e){} } },[]);
      if(ADSENSE_CLIENT) return (
        <div className={`relative flex items-center justify-center overflow-hidden border ${t.border} ${t.soft}`} style={{minHeight:h||250}}>
          <ins className="adsbygoogle" style={{display:"block",position:"absolute",inset:0,width:"100%",height:"100%"}} data-ad-client={ADSENSE_CLIENT} data-ad-slot={slot||""} data-ad-format={format||"auto"} data-full-width-responsive="true"/>
        </div>
      );
      return null;   // nothing sold, nothing shown: an empty frame only pushed the news down
    }
    function GridGrid({ items, render, t, lang, cols, gap }) {
      return <div className={`grid ${gap||"gap-5"} ${cols||"sm:grid-cols-2 lg:grid-cols-3"}`}>{items.map((it,i)=>render(it,i))}</div>;
    }
    // Paksh 7: AlsoLeadingItem removed as confirmed dead code - no live call site, and its
    // BiasSegments (textured hatch) instrument was already superseded sitewide by BiasPill.
    // SECTION tier — 4-up band: kicker + 19px headline + 10px bar + mono counts.
    function SectionCard({ story, t, lang, onOpen }) {
      const c=story.counts||{left:0,center:0,right:0};
      const tp=lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic;
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }} className="block no-underline group cursor-pointer">
          {story.img && <div className="mb-3 overflow-hidden"><Thumb src={story.img} topic={story.topic} title={story.headline} ratio="16 / 9" t={t} lang={lang} /></div>}
          <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{tp||"News"}</div>
          {/* Paksh 7: adopts pk-text-headline (18px/1.24) - was text-[18px] sm:text-[19px]
              with a 1.28 line-height; consolidates with GridCard's identical headline tier. */}
          <h3 className={`headline pk-text-headline mt-2 ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{textWrap:"pretty"}}>{story.headline}</h3>
          {/* 6.3B.6: one rounded BiasPill + "L n C n R n" - same grammar as LeadStory. */}
          <div className="mt-3 flex items-end justify-between gap-3">
            <BiasPill counts={c} t={t} lang={lang} h={8} className="flex-1" />
            <CardClip story={story} t={t} lang={lang} />
          </div>
        </a>
      );
    }
    // MAJOR — Paksh 7 blueprint §C: a fourth register between Lead and the 2x2 Standard
    // grid. Importance is expressed by BREAKING the surrounding grid to run full-width
    // (image beside the headline, not above it, plus a one-line dek) rather than by any
    // new colour or background field - per the brief's own "importance should have a
    // visual language... but do not overuse emphasis" instruction, and the blueprint's
    // explicit rule that the grid interruption itself is the signal, not a tint.
    //
    // Paksh 7A: mounted in HomeView as the #2-ranked story (next in `cards`' own existing
    // rank order after Lead takes #1) - the SAME arithmetic ranking (distinct-outlet
    // breadth, recency-decayed) that already assigns Lead/Section/Brief/Strip, just
    // extended one more tier. No new selection rule invented: HomeView's own comment
    // already states "the rest fall into the tier ladder in ranked order," so Major is
    // that ladder's next rung, not a guessed editorial pick.
    function MajorStory({ story, t, lang, onOpen }) {
      const c=story.counts||{left:0,center:0,right:0};
      const tp=lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic;
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }}
           className="block no-underline group cursor-pointer" style={{borderTop:`2px solid ${t.ink}`,paddingTop:20,marginTop:28,marginBottom:28}}>
          <div className="flex flex-col sm:flex-row sm:items-start gap-5 sm:gap-7">
            {story.img && <div className="sm:w-[42%] shrink-0"><Thumb src={story.img} topic={story.topic} title={story.headline} ratio="7 / 4" t={t} lang={lang} /></div>}
            <div className="min-w-0 flex-1">
              <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{tp||"News"}{story.created_at?` · ${timeAgo(story.created_at,lang)}`:""}</div>
              <h3 className={`headline pk-text-headline mt-2 ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{fontSize:"22px",lineHeight:1.22,textWrap:"balance"}}>{story.headline}</h3>
              {story.lead && <p className={`mt-2 text-[14.5px] lc-2 ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.55,textWrap:"pretty"}}>{story.lead}</p>}
              <div className="mt-3.5 flex items-end justify-between gap-3">
                <BiasPill counts={c} t={t} lang={lang} h={8} className="w-40" />
                <CardClip story={story} t={t} lang={lang} />
              </div>
            </div>
          </div>
        </a>
      );
    }
    // Paksh 7: BriefBar removed as confirmed dead code - BriefRow's own comment below
    // already documented that it replaced BriefBar with BiasPill; no call site remained.
    // BRIEF tier row — 15px, no summary; a 64px mini-bar to the left with the printed count.
    function BriefRow({ story, t, lang, onOpen, first }) {
      // 6.3B.6: BiasPill at compact scale instead of BriefBar (hatch) + bare "4·8·2" counts -
      // same grammar as every other homepage article, just small enough for a dense list.
      const c=story.counts||{left:0,center:0,right:0};
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); }}
           className={`flex items-baseline gap-3 no-underline group cursor-pointer ${first?"":"border-t pt-2.5 mt-2.5"} ${t.border}`} style={{breakInside:"avoid",WebkitColumnBreakInside:"avoid"}}>
          <div className="shrink-0" style={{width:64}}><BiasPill counts={c} t={t} lang={lang} h={5} /></div>
          {/* Paksh 7: adopts pk-text-subhead (15px) - already this exact size; the class's own
              line-height is overridden by the language-dependent inline value below either
              way, so this is a pure, zero-visual-change consolidation. */}
          <h3 className={`pk-text-subhead ${t.ts} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:lang==="hi"?1.6:1.42,textWrap:"pretty"}}>{story.headline}</h3>
        </a>
      );
    }
    // COVERAGE GAPS BAND — dark ink treatment on mobile only (so a reader's thumb recognises
    // the module while scrolling); a plain paper rail on desktop, same as the rest of the
    // front page. No count, no "X today" tally, no per-story "Missing: X · N of M" text —
    // the headline and that story's own coverage pill (present sides bright, the absent side
    // a neutral notch) carry the meaning. A visually-hidden label keeps the missing side
    // explicit for screen readers without printing it for sighted readers.
    function InkGapBand({ items, t, lang, go, open, pad }) {
      if(!items.length) return null;
      return (
        <div className={`${pad||"px-4 sm:px-10"} py-5 sm:py-6 bg-[#15140F] lg:bg-transparent`}>
          <div className="flex items-baseline justify-between gap-3 pb-3 border-b border-[rgba(244,241,234,.28)] lg:border-[#DAD5C9]">
            <span className={`eyebrow text-[#F4F1EA] lg:text-[#15140F] ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{STR[lang].osTitle}</span>
            <button onClick={()=>go("blindspot")} className="mono text-[10.5px] shrink-0 text-[rgba(244,241,234,.6)] lg:text-[#6B6557]">{lang==="hi"?"सभी अंतर":"All gaps"} →</button>
          </div>
          <div className="grid gap-y-5 sm:grid-cols-2 lg:grid-cols-3 pt-4">
            {items.map((it,i)=>(
              <a key={it.story.id} href={"/story/"+encodeURIComponent(it.story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(it.story.id); }}
                 className={`block no-underline group cursor-pointer ${i>0?"sm:border-l sm:pl-8 border-[rgba(244,241,234,.28)] lg:border-[#DAD5C9]":""}`}>
                <span className="sr-only">{gapSentence(it.story,it.missingSide,lang)}</span>
                <div className={`headline text-[17px] sm:text-[18px] ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2 text-[#F4F1EA] lg:text-[#15140F]`} style={{lineHeight:1.3,textWrap:"pretty"}}>{it.story.headline}</div>
                <div className="mt-2.5 max-w-[220px]"><BiasPill counts={it.story.counts||{}} t={t} lang={lang} h={5} /></div>
              </a>
            ))}
          </div>
        </div>
      );
    }
    // Paksh 7: WidestAgreement removed as confirmed dead code - no call site anywhere in
    // the routed app, and its BiasSegments instrument was already superseded by BiasPill.
    // Right-rail auth-aware card (Direction B, transparent personalization). Member: a "Because
    // you read {topic}" pointer to a story on the topic they read most. Guest: a "New to Paksh?"
    // explainer with a How-it-works link. Never reorders the feed; ranking stays arithmetic.
    function RailPersonalize({ auth, lens, cards, t, lang, go, open, openHelp }) {
      if(auth && lens && lens.total>0 && lens.topics.length){
        const topic=lens.topics[0];
        const pick=(cards||[]).find(c=>c.topic===topic)||(cards||[])[0];
        const tp=lang==="hi"?(TOPIC_HI[topic]||topic):topic;
        return (
          <div className={`border p-4 ${t.surface} ${t.border}`}>
            <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?`क्योंकि आपने ${tp} पढ़ा`:`Because you read ${tp}`}</div>
            {pick && (
              <a href={"/story/"+encodeURIComponent(pick.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(pick.id); }} className="block no-underline group cursor-pointer mt-2">
                <div className={`headline text-[15px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.3}}>{pick.headline}</div>
                <div className="mt-2 w-32"><BiasPill counts={pick.counts||{left:0,center:0,right:0}} t={t} lang={lang} h={8} /></div>
              </a>
            )}
            <button onClick={()=>go("lens")} className={`mt-3 eyebrow ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{lang==="hi"?"मेरा रीडिंग लेंस →":"My Reading Lens →"}</button>
          </div>
        );
      }
      return (
        <div className={`border p-4 ${t.surface} ${t.border}`}>
          <div className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?"पक्ष में नए?":"New to Paksh?"}</div>
          <p className={`mt-2 text-[13px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.7:1.55}}>{lang==="hi"?"पहले खबर को समझें। फिर देखें कि अलग-अलग आउटलेट उसे कैसे कवर कर रहे हैं, और खुद जाँचने के लिए मूल रिपोर्ट खोलें।":"Understand the story first. Then see how different outlets are covering it, and open the original reports to check for yourself."}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {openHelp && <a href="/about" onClick={e=>{ e.preventDefault(); openHelp(); }} className={`inline-block border px-3 py-1.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{lang==="hi"?"यह कैसे काम करता है":"How it works"}</a>}
            {authOn() && !auth && <button onClick={()=>go("login")} className={`px-3 py-1.5 eyebrow ${t.cta} ${t.ctaT} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{lang==="hi"?"साइन इन":"Sign in"}</button>}
          </div>
        </div>
      );
    }
    // Right-rail "Developing storylines" — the freshest sagas (multi-event threads). Each links
    // to the full storyline page. Pure chronology of coverage; no bias re-computation.
    // The rail is a compact TEASER by design (narrow column, like the Coverage-Gaps rail below
    // it) — it is not where "all developing stories" are supposed to live. When more qualify
    // than fit the teaser, a visible link goes to the full Storylines hub (goStorylines) rather
    // than silently dropping them.
    const DEVELOPING_RAIL_N = 4;
    const threadsLabel=(list,lang)=>(list||[]).some(s=>hoursOld(s.updated_at||s.end)<=DEVELOPING_HOURS)?ui("developingStories",lang):tx(lang,"Followed over several days","कई दिनों तक चली खबरें");
    function DevelopingRail({ storylines, t, lang, goStoryline, goStorylines }) {
      // n_updates (2026-09-25 developing-stories hardening) counts only entries that carried
      // genuinely new information; n_events (older field, still present) counts every linked
      // report including collapsed re-reports. Prefer n_updates, fall back for any stale cache.
      const all=(storylines||[]).filter(s=>(s.n_updates??s.n_events)>=2);
      const items=all.slice(0,DEVELOPING_RAIL_N);
      if(!items.length) return null;
      return (
        <div>
          {/* 6.3B.3: the one new indigo accent, applied only here — "developing/ongoing" is
              its single job, distinct from the clay accent's gap/warning meaning. */}
          <div className={`eyebrow pb-2 ${t.dev} ${lang==="hi"?"deva":""}`} style={{borderBottom:`1px solid ${t.ink}`,letterSpacing:lang==="hi"?0:".14em"}}>{threadsLabel(items,lang)}</div>
          {items.map((s,i)=>{ const title=(lang==="hi"&&s.title_hi)?s.title_hi:s.title;
            return (
              <a key={s.id} href={"/storyline/"+encodeURIComponent(s.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); goStoryline&&goStoryline(s.id); }} className={`block no-underline group cursor-pointer py-3 ${i<items.length-1||all.length>items.length?"border-b":""} ${t.border}`}>
                <div className={`headline text-[14px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.3,textWrap:"pretty"}}>{title}</div>
                <div className={`mt-1 mono text-[10px] ${t.tf} ${lang==="hi"?"deva":""}`}><span aria-hidden="true" className={t.dev}>◇</span> {s.n_updates??s.n_events} {lang==="hi"?"अपडेट":"updates"}</div>
              </a>
            );
          })}
          {all.length>items.length && (
            <button onClick={()=>goStorylines&&goStorylines()} className={`mt-2.5 mono text-[10.5px] ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{ui("viewAllDeveloping",lang)} ({all.length}) →</button>
          )}
        </div>
      );
    }
    // 6.3B.8 — the developing-storylines index as an editorial dossier list, not a repeated
    // card grid: the most recently updated saga leads with real weight (topic, date span,
    // update count), the rest read as a plain dated list. No ticker, no live/pulse language -
    // "updated" is the only temporal claim, stated once per row, not animated.
    function StorylinesHub({ storylines, t, lang, goStoryline }) {
      const items=(storylines||[]).filter(s=>(s.n_updates??s.n_events)>=2).sort((a,b)=>String(b.updated_at||"").localeCompare(String(a.updated_at||"")));
      const [visible,setVisible]=useState(30);
      const PAGE=30;
      const lead=items[0], rest=items.slice(1,visible);
      const row=(s,big)=>{ const title=(lang==="hi"&&s.title_hi)?s.title_hi:s.title;
        const tp=lang==="hi"?(TOPIC_HI[s.topic]||s.topic):s.topic;
        return (
          <a key={s.id} href={"/storyline/"+encodeURIComponent(s.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); goStoryline&&goStoryline(s.id); }} className={`block no-underline group cursor-pointer`}>
            <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".12em"}}>{tp}{s.updated_at?` · ${timeAgo(s.updated_at,lang)}`:""}</div>
            <div className={`headline mt-1.5 ${big?"text-[26px] sm:text-[32px]":"text-[16px]"} ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:big?1.18:1.32,textWrap:"pretty"}}>{title}</div>
            <div className={`mt-1.5 mono text-[10.5px] ${t.tf} ${lang==="hi"?"deva":""}`}>{s.n_updates??s.n_events} {lang==="hi"?"अपडेट":"updates"}</div>
          </a>
        );
      };
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{ui("developingStories",lang)}</h1>
          {items.length ? (
            <>
              <div className="mt-8 max-w-[720px] pb-8" style={{borderBottom:`1px solid ${t.ink}`}}>{row(lead,true)}</div>
              <div className="mt-8 grid gap-x-10 gap-y-7 sm:grid-cols-2">
                {rest.map(s=>row(s,false))}
              </div>
              {items.length-1>rest.length && (
                <div className="mt-8 flex justify-center">
                  <button onClick={()=>setVisible(v=>v+PAGE)} className={`border px-5 py-2.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{ui("showMore",lang)} ({items.length-1-rest.length})</button>
                </div>
              )}
            </>
          ) : <div className={`py-24 text-center ${t.tf} ${isHi(lang)}`}>{STR[lang].noStories}</div>}
        </div>
      );
    }
    function HomeView({ cards, gapLeft, gapRight, topics, counts, stats, t, lang, open, goTopic, go, auth, lens, interests, interestSectionIds, openHelp, storylines, goStoryline, goStorylines, freshness, welcome }) {
      // de-dup partition: every story appears in exactly ONE place. Ranking (importance:
      // breadth of distinct outlets across L/C/R, decayed by recency) is UNTOUCHED — the
      // top-ranked story leads, the rest fall into the tier ladder in ranked order.
      const used=new Set();
      const take=(arr,n)=>{ const out=[]; for(const c of arr){ if(out.length>=n) break; if(!used.has(c.id)){ out.push(c); used.add(c.id);} } return out; };
      const lead=cards[0]; if(lead) used.add(lead.id);
      const major=take(cards,1)[0];          // Paksh 7A: MAJOR tier - next-ranked story after Lead
      const section=take(cards,4);          // the 2×2 secondary grid in the main well
      // FOR YOU (additive) — up to 4 stories on the topics you read most, or, absent that,
      // the sections you told onboarding you care about. Purely additive: the shared arithmetic
      // feed is untouched, nothing is hidden or reordered — it just surfaces more of what you
      // already open (or said you would). Computed before "In brief" so it gets first pick.
      // Phase 34 (PD-1): reading history (observed behaviour, sign-in only - Reading Lens has no
      // guest equivalent) still wins the moment it exists. Onboarding interests seed the same
      // slot otherwise, for GUESTS too (first-visit personalization, G-onboarding) - `interests`
      // is already guest-safe local state (readInterests()), so this needed no new plumbing, only
      // dropping the `auth &&` this fallback used to require. The label below switches with the
      // source so a fresh reader is never told "because you read X" for a topic they've only
      // declared interest in, never opened.
      const _fromHistory = !!(auth && lens && lens.total>0 && lens.topics && lens.topics.length);
      const _topTopics = _fromHistory ? lens.topics.slice(0,4)
        : (interests && interests.length) ? interests.slice(0,4) : [];
      // interests may be curated section keys (matched via interestSectionIds, each section's
      // own server-ranked id list) or, for picks made before the 2026-09-25 onboarding change,
      // raw topic strings (matched via card.topic as before) - both are honoured together.
      const _interestIds = (!_fromHistory && interestSectionIds && interestSectionIds.size) ? interestSectionIds : null;
      const forYou = _topTopics.length ? take(cards.filter(c=>_topTopics.includes(c.topic) || (_interestIds && _interestIds.has(String(c.id)))),4) : [];
      const brief=take(cards,15);           // "In brief" tier
      const notUsed=arr=>(arr||[]).filter(c=>!used.has(c.id));
      // Coverage-gap band items: right-heavier stories are missing Left, left-heavier are
      // missing Right. Only the side key travels now — InkGapBand shows the story through
      // its headline and coverage pill, not a printed "Missing: X · N of M" count.
      const gapItems=[];
      notUsed(gapRight).slice(0,2).forEach(s=>{ gapItems.push({story:s, missingSide:"left"}); });
      notUsed(gapLeft).slice(0,1).forEach(s=>{ gapItems.push({story:s, missingSide:"right"}); });
      gapItems.slice(0,3).forEach(g=>used.add(g.story.id));
      // HORIZONTAL STORY BREAK (6.3B.3) — one deliberate compositional beat between the
      // primary grid and the Coverage Gaps ink-reversal below. Same de-dup rule as every
      // other tier: next unused top-ranked card, marked used, appears nowhere else.
      const strip=take(cards,1)[0];

      const pad="px-4 sm:px-10";
      const newest=cards.reduce((mx,c)=>((c.created_at||"")>mx?c.created_at:mx),"");
      const stale=hoursOld(newest)>STALE_HOURS;
      const browse=(
        <div className="mt-9 flex justify-center">
          <a href="/topics" onClick={e=>{ e.preventDefault(); go("topics"); }} className={`inline-block border px-5 py-2.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{lang==="hi"?"सभी सेक्शन देखें":"Browse all sections"} →</a>
        </div>
      );

      return (
        <div className="mx-auto max-w-[1280px]">
          {/* 6.3B.6: the page-level aggregate bias legend (three big pills, plus the old
              National/International/date DateStrip band above it) is gone - both were
              masthead-area statistics, not journalism, and now live nowhere on the homepage.
              National/International moved into Header's single nav rail (home view only,
              see Header). The per-article bias instrument (BiasPill) below is what a reader
              actually needs, on every story, not one extra aggregate at the top. */}
          {/* What Paksh is, in one line, with the two things to do here. Text only and compact on purpose. */}
          <div className={pad}>
            <div className="flex flex-col gap-x-8 gap-y-1.5 py-3 md:flex-row md:items-baseline md:justify-between" style={{borderBottom:`1px solid ${t.line}`}}>
              <div className="min-w-0 md:flex md:items-baseline md:gap-4">
                <h1 className={`headline shrink-0 text-[19px] ${t.tp} ${readCls(lang)}`}>{lang==="hi"?"एक खबर। हर पक्ष।":<>One story. Every <span lang="hi" className="brand-hi">पक्ष</span>.</>}</h1>
                <p className={`mt-0.5 text-[12.5px] leading-snug md:mt-0 ${t.ts} ${isHi(lang)}`}>{tx(lang,"See how India's news outlets cover the same story, what they emphasise, and what others miss.","देखें कि भारत के समाचार माध्यम एक ही खबर को कैसे कवर करते हैं, किस बात पर ज़ोर देते हैं और दूसरों से क्या छूट जाता है।")}</p>
              </div>
              <div className={`flex shrink-0 gap-5 text-[12px] font-semibold ${t.tp} ${isHi(lang)}`}>
                <a href="#top-stories" className="underline underline-offset-4">{stale?tx(lang,"Compare coverage","कवरेज की तुलना करें"):tx(lang,"Compare today's coverage","आज की कवरेज की तुलना करें")}</a>
                <a href="/blindspot" onClick={e=>{ e.preventDefault(); go("blindspot"); }} className="underline underline-offset-4">{tx(lang,"Explore coverage gaps","कवरेज का अंतर देखें")}</a>
              </div>
            </div>
          </div>
          {welcome}

          {/* FRONT PAGE — prototype 2.1fr / 1fr: a main well (Top Stories header + hero + a 2×2
              secondary grid) beside a rail (personalization / onboarding · Coverage Gaps · ad). */}
          <div className={pad}>
            <div className="grid lg:grid-cols-[2.1fr_1fr]">
              {/* main well */}
              <div className="min-w-0 py-4 lg:py-6 lg:border-r lg:pr-7" style={{borderColor:t.line}}>
                <div id="top-stories" className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 pb-2" style={{borderBottom:`2px solid ${t.ink}`}}>
                  <h2 className={`text-[13px] font-bold uppercase ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{stale?tx(lang,"Latest available coverage","नवीनतम उपलब्ध खबरें"):STR[lang].topNews}</h2>
                  {newest && <span className={`text-[11.5px] ${stale?t.blind:t.tf} ${isHi(lang)}`}>{tx(lang,"Last updated: ","आख़िरी अपडेट: ")}{absDate(newest,lang)}</span>}
                </div>
                {stale && <p role="status" className={`border-b py-2.5 text-[12.5px] leading-relaxed ${t.ts} ${t.border} ${isHi(lang)}`}>{tx(lang,`Updates are paused or delayed. The newest report here is ${timeAgo(newest,"en")}. Everything below is real coverage from that time, not today's news.`,`अपडेट रुके हुए हैं या देर से आ रहे हैं। यहाँ की सबसे नई रिपोर्ट ${timeAgo(newest,"hi")} की है। नीचे की कवरेज उसी समय की है, आज की नहीं।`)}</p>}
                {lead && <div className="py-5" style={{borderBottom:`1px solid ${t.line}`}}><LeadStory story={lead} t={t} lang={lang} onOpen={open} label={leadLabel(lead,cards,lang)} /></div>}
                {major && <MajorStory story={major} t={t} lang={lang} onOpen={open} />}
                <div className="grid sm:grid-cols-2">
                  {section.map((s,i)=>(
                    <div key={s.id} className={`py-5 ${i<section.length-1?"border-b":""} ${i%2===1?"sm:border-l sm:pl-5":"sm:pr-5"} ${i>=2?"sm:border-b-0":""}`} style={{borderColor:t.line}}>
                      <SectionCard story={s} t={t} lang={lang} onOpen={open} />
                    </div>
                  ))}
                </div>
              </div>
              {/* right rail */}
              <div className="min-w-0 py-4 lg:py-6 lg:pl-7 space-y-7">
                {/* the strip above already greets a first-time reader; do not greet twice */}
                {(auth||!welcome) && <RailPersonalize auth={auth} lens={lens} cards={cards} t={t} lang={lang} go={go} open={open} openHelp={openHelp} />}
                {/* Coverage Gaps' rail teaser moved (6.3B.3) - it's now the full-width
                    InkGapBand reversal below, not a narrow rail item. */}
                <DevelopingRail storylines={storylines} t={t} lang={lang} goStoryline={goStoryline} goStorylines={goStorylines} />
                <AdSlot t={t} lang={lang} />
              </div>
            </div>
          </div>

          {/* HORIZONTAL STORY BREAK (6.3B.3) — one compositional beat between the primary grid
              and the ink-reversal below: a wide row instead of another card, using the existing
              FeedRow shape (previously built, never used) rather than a new visual system. */}
          {strip && (
            <div className={pad}>
              <div className="py-6" style={{borderTop:`1px solid ${t.line}`}}>
                <FeedRow story={strip} t={t} lang={lang} onOpen={open} />
              </div>
            </div>
          )}

          {/* COVERAGE GAPS — dark on mobile only (the one place Paksh intentionally leaves the
              paper canvas, so a reader's thumb recognises it while scrolling); a plain
              editorial rail on desktop, same rules/margins as the rest of the page. No count,
              no explanatory copy — the headline and each story's coverage pill do the work. */}
          {gapItems.length>0 && <InkGapBand items={gapItems} t={t} lang={lang} go={go} open={open} pad={pad} />}

          {/* FOR YOU — additive personalization for signed-in readers; the arithmetic feed above
              is untouched (honours "we never hide stories"). Each card says why it's here. */}
          {forYou.length>0 && (
            <div className={pad}>
              <div className="py-7" style={{borderBottom:`1px solid ${t.ink}`}}>
                <SectionTitle t={t} lang={lang} right={
                  <button onClick={()=>go("lens")} className={`mono text-[10.5px] ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{lang==="hi"?"मेरा लेंस →":"My Reading Lens →"}</button>
                }>{lang==="hi"?"आपके लिए":"For you"}</SectionTitle>
                <div className="grid gap-x-6 gap-y-7 sm:grid-cols-2 lg:grid-cols-4">
                  {forYou.map((s,i)=>{ const tp=lang==="hi"?(TOPIC_HI[s.topic]||s.topic):s.topic;
                    return (
                      <div key={s.id} className={i>0?"lg:border-l lg:pl-6":""} style={i>0?{borderColor:t.line}:{}}>
                        <div className={`eyebrow mb-1.5 ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".1em"}}>{_fromHistory
                          ? (lang==="hi"?`क्योंकि आपने ${tp} पढ़ा`:`Because you read ${tp}`)
                          : (lang==="hi"?`चूँकि आपने ${tp} में रुचि चुनी`:`Because you're interested in ${tp}`)}</div>
                        <SectionCard story={s} t={t} lang={lang} onOpen={open} />
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* AD — a single in-feed leaderboard at a natural break (calm, not cluttered). Skipped
              when For You is absent (guests, most visitors): with no For You block between them,
              this would otherwise land directly under the rail's own AdSlot - two identical ad
              placeholders back to back reads as a mistake, not restraint. */}
          {forYou.length>0 && (
            <div className={pad}><div className="py-2"><AdSlot t={t} lang={lang} h={90} format="horizontal" /></div></div>
          )}

          {/* IN BRIEF — everything else tracked today, in flowing columns */}
          {brief.length>0 && (
            <div className={pad}>
              <div className="py-7">
                {/* 2px rule, matching Top Stories - both are top-level section headers, unlike
                    the rail's sub-modules which now carry the lighter 1px rule */}
                <div className="mb-3.5 flex items-baseline justify-between pb-2" style={{borderBottom:`2px solid ${t.ink}`}}>
                  <h2 className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{tx(lang,"In brief · more stories","संक्षेप में · और खबरें")}</h2>
                </div>
                <div style={{columnGap:"2.25rem",columnRule:`1px solid ${t.line}`}} className="[column-count:1] sm:[column-count:2] lg:[column-count:3]">
                  {brief.map((s,i)=><BriefRow key={s.id} story={s} t={t} lang={lang} onOpen={open} first={i===0} />)}
                </div>
                {browse}
              </div>
            </div>
          )}
        </div>
      );
    }
    /* ---------------- counting, in words ---------------- */
    // Three different numbers describe a story, and mixing them up is the easiest way to mislead: REPORTS
    // (articles), PUBLICATIONS (distinct names) and VOTES (rated publications, one per owner - the bar).
    const storyNumbers=(story)=>{
      const o=story.outlets||[]; const uniq=(f)=>new Set(o.filter(f).map(x=>x.source)).size;
      const rated=["left","center","right"].reduce((n,k)=>n+((((story.coverage||{})[k]||{}).sources)||[]).length,0);
      return { reports:o.length, pubs:uniq(()=>true), rated, votes:ratedVotes(story), intl:uniq(x=>x.lean==="international"), unrated:uniq(x=>x.lean==="unrated") };
    };
    const pl=(n,one,many)=>`${n} ${n===1?one:many}`;
    // Set by word rules at export (editorial.py), never by AI. They point the reader to the reports; they judge nothing.
    const STORY_NOTES={
      allegations:{en:"This story includes allegations. An allegation is not a finding of guilt, and Paksh has not verified it. Read the original reports below.",
        hi:"इस खबर में आरोप शामिल हैं। आरोप का मतलब दोष सिद्ध होना नहीं है, और पक्ष ने इनकी पुष्टि नहीं की है। नीचे मूल रिपोर्टें पढ़ें।"},
      casualties:{en:"The reports give different casualty figures. They may have changed over time, so check the newest reports below.",
        hi:"रिपोर्टों में हताहतों की संख्या अलग-अलग है। यह समय के साथ बदली हो सकती है, इसलिए नीचे सबसे नई रिपोर्टें देखें।"} };
    // The interface and Paksh's own text are in Hindi; the reports stay in the language they were published in.
    const hindiNote=(story)=>{ const o=story.outlets||[], hi=o.filter(x=>x.language==="hi").length, rest=o.length-hi;
      const langs=[hi?`${hi} हिंदी में`:null, rest?`${rest} अंग्रेज़ी या अन्य भाषा में`:null].filter(Boolean).join(", ");
      return (story.noHiSummary?"इस खबर का हिंदी सारांश उपलब्ध नहीं है, इसलिए सारांश अंग्रेज़ी में है। ":"शीर्षक और सारांश हिंदी में हैं। ")+(langs?`मूल रिपोर्टें: ${langs}।`:""); };
    const numbersText=(n,lang)=> lang==="hi"
      ? `${n.pubs} प्रकाशनों की ${n.reports} रिपोर्ट। इनमें से ${n.rated} की रेटिंग है`+(n.votes<n.rated?`, जो बार में ${n.votes} वोट गिने जाते हैं, क्योंकि एक ही स्वामी के प्रकाशनों का एक वोट होता है।`:"। बार में हर एक का एक वोट है।")+(n.intl||n.unrated?` ${n.intl+n.unrated} अंतरराष्ट्रीय या बिना रेटिंग वाले प्रकाशन सूची में हैं, पर गिने नहीं जाते।`:"")
      : `${pl(n.reports,"report","reports")} from ${pl(n.pubs,"publication","publications")}. ${n.rated} ${n.rated===1?"is":"are"} rated`+(n.votes<n.rated?`, counted as ${pl(n.votes,"vote","votes")} in the bar because publications with the same owner share one vote.`:", each with one vote in the bar.")+(n.intl||n.unrated?` ${n.intl+n.unrated} international or unrated ${n.intl+n.unrated===1?"publication is":"publications are"} listed but not counted.`:"");

    /* ---------------- coverage gaps, stated carefully ---------------- */
    // "Not detected" is what Paksh can know. It can never know that a publication ignored a story.
    const gapState=(story,side)=>{ const c=story.counts||{}; if(ratedVotes(story)<3) return "insufficient"; return (c[side]||0)===0?"zero":"low"; };
    const GAP_STATE={ zero:["Zero detected coverage","कोई कवरेज नहीं मिली"], low:["Low detected coverage","कम कवरेज मिली"],
      insufficient:["Insufficient evidence","पर्याप्त प्रमाण नहीं"], incomplete:["Incomplete monitoring","अधूरी निगरानी"], unavailable:["Data unavailable","डेटा उपलब्ध नहीं"] };
    const gapSentence=(story,side,lang)=>{ const n=((story.counts||{})[side])||0; const L=lbl(side,lang);
      const st=gapState(story,side);
      if(st==="insufficient") return tx(lang,`Fewer than three rated publications found, so no conclusion about ${L} coverage.`,`तीन से कम रेटेड प्रकाशन मिले, इसलिए ${L} कवरेज पर कोई निष्कर्ष नहीं।`);
      return n===0 ? tx(lang,`No coverage detected among monitored ${L}-rated publications.`,`निगरानी वाले ${L} रेटेड प्रकाशनों में कोई कवरेज नहीं मिली।`)
        : tx(lang,`${pl(n,"publication","publications")} rated ${L} detected.`,`${L} रेटिंग वाले ${n} प्रकाशन मिले।`); };
    // How complete was Paksh's own monitoring? From freshness.json: rated publications heard from in the last active day.
    const monitoring=(fr)=>{ const of=fr&&fr.rated_publications, n=fr&&fr.rated_publications_active;
      if(!of||typeof n!=="number") return {state:"unavailable"};
      return {state:n/of<0.6?"incomplete":"ok", n, of, at:fr.last_checked_at}; };
    // Two events about one story sometimes both reach this list. Show the first and fold the rest under it;
    // nothing is merged in the data.
    const _words=(x)=>new Set(String(x||"").toLowerCase().split(/[^\p{L}\p{M}\p{N}]+/u).filter(w=>w.length>2));
    const foldSimilar=(cards)=>{ const kept=[];
      cards.forEach(c=>{ const w=_words(c.story.headline);
        const twin=kept.find(k=>{ if(!w.size||!k.w.size) return false; let n=0; w.forEach(x=>{ if(k.w.has(x)) n++; }); return n/(w.size+k.w.size-n)>=0.6; });
        if(twin) twin.card.similar=(twin.card.similar||[]).concat([c.story]); else kept.push({w,card:{...c,similar:[]}}); });
      return kept.map(k=>k.card); };

    /* ---------------- search ---------------- */
    // Same letters typed two ways must match: case, accents, nukta and joiners are ignored.
    const searchNorm=(x)=>String(x||"").normalize("NFKD").replace(/[\u0300-\u036f\u093c\u200c\u200d]/g,"").toLowerCase();
    // Punctuation is ignored, except inside a number (5.25). Every word must appear (title or summary, either language). Order: exact phrase in the title, then words that
    // start a title word, then words only found in the summary. Newer first among equals.
    const rankSearch=(events,q)=>{
      const phrase=searchNorm(q).trim(); const words=phrase.match(/\p{N}+(?:[.,]\p{N}+)+|[\p{L}\p{M}\p{N}]+/gu)||[]; if(!words.length) return [];
      // A single letter ("U.S.") counts only as a word of its own, never inside other words.
      const find=(t,w)=>{ let i=t.indexOf(w); if(w.length>1) return i; const L=/[\p{L}\p{M}\p{N}]/u;
        while(i>=0 && ((i>0&&L.test(t[i-1]))||L.test(t[i+1]||" "))) i=t.indexOf(w,i+1); return i; };
      const out=[];
      events.forEach(e=>{
        const title=searchNorm(e.title)+" \n "+searchNorm(e.title_hi);
        let score=0, body=null;
        for(const w of words){
          const at=find(title,w);
          if(at>=0) score+=(at===0||/[^\p{L}\p{M}\p{N}]/u.test(title[at-1]))?3:2;
          else { if(body===null) body=searchNorm(e.summary)+" \n "+searchNorm(e.summary_hi); if(find(body,w)<0) return; score+=1; }
        }
        if(words.length>1 && title.includes(phrase)) score+=4;
        out.push([score/words.length,String(e.published_at||""),e]);
      });
      return out.sort((a,b)=>b[0]-a[0]||(a[1]<b[1]?1:a[1]>b[1]?-1:0)).map(x=>x[2]);
    };

    /* ---------------- dialogs ---------------- */
    // A real link, so a story can be opened in a new tab from the personal pages too.
    const StoryLink=({id,open,className,children})=><a href={"/story/"+encodeURIComponent(id)} className={(className||"")+" no-underline"} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(id); }}>{children}</a>;
    // Focus moves in, Tab stays in, Escape closes, focus goes back to where it was.
    function useDialog(ref,onClose){
      useEffect(()=>{ const before=document.activeElement; const el=ref.current; if(!el) return;
        const all=()=>Array.from(el.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,[tabindex="0"]'));
        (all()[0]||el).focus();
        const key=(e)=>{ if(e.key==="Escape"){ e.stopPropagation(); onClose(); return; }
          if(e.key!=="Tab") return; const f=all(); if(!f.length) return;
          // Safari does not focus a clicked button and skips buttons on Tab, so move the focus ourselves every time.
          e.preventDefault(); const i=f.indexOf(document.activeElement);
          f[i<0?(e.shiftKey?f.length-1:0):(i+(e.shiftKey?-1:1)+f.length)%f.length].focus(); };
        document.addEventListener("keydown",key);
        return ()=>{ document.removeEventListener("keydown",key); if(before&&before.focus) before.focus(); };
      },[]);
    }
    const Select=({label,value,onChange,options,t,lang})=>(
      <label className={`flex min-w-0 flex-col gap-1 text-[11px] font-medium ${t.tf} ${isHi(lang)}`}>{label}
        <select value={value} onChange={e=>onChange(e.target.value)} className={`w-full min-w-0 border px-2 py-2 text-[13px] ${t.surface} ${t.border} ${t.tp} ${isHi(lang)}`} style={{minHeight:40,borderRadius:0}}>
          {options.map(([v,l])=><option key={v} value={v}>{l}</option>)}
        </select>
      </label>);

    /* ---------------- sharing ---------------- */
    // Reader-initiated only. The link carries ?lang=hi when the page is being read in Hindi.
    const shareUrl=(path,lang)=>window.location.origin+path+(lang==="hi"?"?lang=hi":"");
    const CARD_SIZES=[["1200x630",1200,630,"Link preview","लिंक प्रीव्यू"],["1080x1080",1080,1080,"Square","चौकोर"],["1080x1350",1080,1350,"Portrait","पोर्ट्रेट"],["1080x1920",1080,1920,"Story","स्टोरी"]];
    // Break text to a width. Returns null when it cannot fit in maxLines, so the caller can use a smaller size.
    const wrapText=(measure,text,width,maxLines)=>{ const lines=[]; let cur="";
      for(const w of String(text||"").split(/\s+/).filter(Boolean)){ const nxt=cur?cur+" "+w:w;
        if(measure(nxt)<=width){ cur=nxt; continue; }
        if(!cur||measure(w)>width) return null;
        lines.push(cur); cur=w; if(lines.length>=maxLines) return null; }
      if(cur) lines.push(cur); return lines.length<=maxLines?lines:null; };
    async function drawShareCard(canvas,{headline,counts,note,date,lang,w,h}){
      const serif=lang==="hi"?"'Tiro Devanagari Hindi','Source Serif 4',serif":"'Source Serif 4','Tiro Devanagari Hindi',Georgia,serif";
      const sans=lang==="hi"?"'IBM Plex Sans Devanagari','IBM Plex Sans',sans-serif":"'IBM Plex Sans','IBM Plex Sans Devanagari',sans-serif";
      try{ await Promise.all([document.fonts.load(`600 60px ${serif}`,headline+"पक्ष"),document.fonts.load(`500 24px ${sans}`,headline)]); }catch(e){}
      canvas.width=w; canvas.height=h; const x=canvas.getContext("2d"); const wide=w/h>1.3; const m=wide?64:76; const W=w-2*m;
      x.fillStyle="#F8F7F2"; x.fillRect(0,0,w,h); x.fillStyle="#15140F"; x.textBaseline="alphabetic";
      const top=h>1700?250:m;          // phone story screens cover the top and bottom edges
      const foot=h>1700?h-300:h-m;
      x.font=`400 ${wide?44:54}px 'Tiro Devanagari Hindi',serif`; x.fillText("पक्ष",m,top+36);
      x.font=`500 ${wide?21:25}px ${sans}`; x.textAlign="right"; x.fillStyle="#5C5850"; x.fillText(date||"",w-m,top+32); x.textAlign="left";
      x.fillStyle="#15140F"; x.fillRect(m,top+60,W,3);
      // bar and numbers sit at the bottom; the headline takes whatever is left, shrinking until it fits
      const small=wide?22:29; const barY=foot-(wide?150:235); const barH=wide?26:40;
      const hx=top+60+(wide?26:60); const room=barY-hx-(wide?64:110);
      let size=wide?60:84, lines=null;
      for(;size>=26;size-=2){ x.font=`600 ${size}px ${serif}`; const lh=size*(lang==="hi"?1.38:1.16); lines=wrapText(v=>x.measureText(v).width,headline,W,Math.floor(room/lh)); if(lines) break; }
      if(!lines){ size=26; x.font=`600 26px ${serif}`; lines=[]; let cut=String(headline); while(cut.length>10&&!(lines=wrapText(v=>x.measureText(v).width,cut+"…",W,Math.max(1,Math.floor(room/36)))||[]).length) cut=cut.slice(0,-8); }
      x.fillStyle="#15140F"; lines.forEach((l,i)=>x.fillText(l,m,hx+size+i*size*(lang==="hi"?1.38:1.16)));
      x.font=`500 ${small}px ${sans}`; x.fillStyle="#5C5850"; x.fillText(tx(lang,"Rated publications covering this story","इस खबर को कवर करने वाले रेटेड प्रकाशन"),m,barY-(wide?16:24));
      const ks=["left","center","right"], tot=ks.reduce((n,k)=>n+(counts[k]||0),0)||1; const gap=8; const none=ks.filter(k=>!counts[k]).length; let bx=m; const bw=W-gap*2-none*barH;
      ks.forEach(k=>{ const ww=counts[k]?bw*counts[k]/tot:barH; x.fillStyle=counts[k]?BIAS[k].color:"#D8D3C6"; x.fillRect(bx,barY,ww,barH); bx+=ww+gap; });
      x.font=`600 ${small+3}px ${sans}`; let lx=m; ks.forEach(k=>{ const lab=`${lbl(k,lang)} ${counts[k]||0}`; x.fillStyle=BIAS[k].ink; x.fillText(lab,lx,barY+barH+small+14); lx+=x.measureText(lab).width+(wide?34:44); });
      x.font=`400 ${small-3}px ${sans}`; x.fillStyle="#5C5850";
      const noteLines=wrapText(v=>x.measureText(v).width,note,wide?W-190:W,2)||[]; noteLines.forEach((l,i)=>x.fillText(l,m,barY+barH+small*2+24+i*(small+6)));
      x.font=`600 ${small}px ${sans}`; x.fillStyle="#15140F"; x.textAlign="right"; x.fillText("paksh.news",w-m,wide?barY+barH+small*2+24:foot); x.textAlign="left";
      return {lines:lines.length,size};
    }
    function ShareCardDialog({ story, t, lang, onClose }) {
      const box=useRef(null), cv=useRef(null); const [size,setSize]=useState("1080x1080"); const [failed,setFailed]=useState(false);
      useDialog(box,onClose);
      const spec=CARD_SIZES.find(s=>s[0]===size);
      useEffect(()=>{ setFailed(false); drawShareCard(cv.current,{headline:story.headline,counts:story.counts||{},date:absDate(story.created_at,lang),lang,w:spec[1],h:spec[2],
        note:tx(lang,"One vote per publisher. Ratings describe publications, not articles.","हर प्रकाशक का एक वोट। रेटिंग प्रकाशन की होती है, लेख की नहीं।")}).catch(()=>setFailed(true)); },[size,lang]);
      const save=()=>{ try{ cv.current.toBlob(b=>{ if(!b){ setFailed(true); return; } const a=document.createElement("a"); a.href=URL.createObjectURL(b); a.download=`paksh-${story.id}-${size}-${lang}.png`; document.body.appendChild(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(a.href),4000); },"image/png"); }catch(e){ setFailed(true); } };
      return (
        <div className="fixed inset-0 z-[70] flex items-center justify-center p-4" style={{background:"rgba(21,20,15,0.55)"}} onClick={e=>{ if(e.target===e.currentTarget) onClose(); }}>
          <div ref={box} role="dialog" aria-modal="true" aria-label={tx(lang,"Comparison card","तुलना कार्ड")} tabIndex={-1} className={`w-full max-w-[440px] border p-5 ${t.surface} ${t.border}`} style={{maxHeight:"92vh",overflowY:"auto"}}>
            <div className="flex items-center justify-between gap-3"><h2 className={`headline text-[19px] ${t.tp} ${readCls(lang)}`}>{tx(lang,"Comparison card","तुलना कार्ड")}</h2>
              <button onClick={onClose} aria-label={tx(lang,"Close","बंद करें")} className={`grid place-items-center ${t.ts}`} style={{width:44,height:44}}><X size={18}/></button></div>
            <div className="mt-2 grid grid-cols-2 gap-2">{CARD_SIZES.map(s=><button key={s[0]} aria-pressed={size===s[0]} onClick={()=>setSize(s[0])} className={`border px-2 py-2 text-[12.5px] font-semibold ${size===s[0]?`${t.cta} ${t.ctaT} border-transparent`:`${t.border} ${t.ts}`} ${isHi(lang)}`}>{tx(lang,s[3],s[4])} <span className="mono text-[10px] font-normal">{s[1]}×{s[2]}</span></button>)}</div>
            <div className={`mt-4 flex justify-center ${t.soft} p-3`}><canvas ref={cv} role="img" aria-label={`${story.headline}. ${tx(lang,"Left","वामपंथी")} ${(story.counts||{}).left||0}, ${tx(lang,"Centre","मध्यमार्गी")} ${(story.counts||{}).center||0}, ${tx(lang,"Right","दक्षिण")} ${(story.counts||{}).right||0}`} style={{maxWidth:"100%",maxHeight:"46vh"}} /></div>
            {failed && <p role="alert" className={`mt-3 text-[13px] ${t.blind} ${isHi(lang)}`}>{tx(lang,"The card could not be made in this browser. You can still copy the link.","इस ब्राउज़र में कार्ड नहीं बन सका। आप लिंक कॉपी कर सकते हैं।")}</p>}
            <button onClick={save} className={`mt-4 w-full px-4 py-3 text-[14px] font-semibold ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{tx(lang,"Download image","तस्वीर डाउनलोड करें")}</button>
          </div>
        </div>
      );
    }
    function ShareRow({ path, title, t, lang, story }) {
      const [state,setState]=useState(""); const [card,setCard]=useState(false); const url=shareUrl(path,lang);
      const copyLink=()=>{ const ok=()=>{ setState("ok"); setTimeout(()=>setState(""),2000); }; try{ navigator.clipboard.writeText(url).then(ok,()=>setState("fail")); }catch(e){ setState("fail"); } };
      const cls=`inline-flex items-center gap-1.5 text-[12.5px] font-semibold underline-offset-4 hover:underline ${t.ts} ${isHi(lang)}`; const st={minHeight:32};
      return (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
          <button onClick={copyLink} className={cls} style={st}><LinkIcon size={14}/>{state==="ok"?tx(lang,"Link copied","लिंक कॉपी हुआ"):tx(lang,"Copy link","लिंक कॉपी करें")}</button>
          <a href={`https://wa.me/?text=${encodeURIComponent(title+"\n"+url)}`} target="_blank" rel="noopener noreferrer" className={cls} style={st}><ShareIcon size={14}/>WhatsApp</a>
          {typeof navigator!=="undefined"&&navigator.share&&<button onClick={()=>navigator.share({title,url}).catch(()=>{})} className={cls} style={st}><ArrowUpRight size={14}/>{tx(lang,"More options","और विकल्प")}</button>}
          {story&&<button onClick={()=>setCard(true)} className={cls} style={st}><Grid size={14}/>{tx(lang,"Comparison card","तुलना कार्ड")}</button>}
          <span role="status" className="sr-only">{state==="ok"?tx(lang,"Link copied","लिंक कॉपी हुआ"):""}</span>
          {state==="fail"&&<span className={`w-full break-all text-[12px] ${t.ts}`}>{tx(lang,"Copy this link: ","यह लिंक कॉपी करें: ")}{url}</span>}
          {card&&<ShareCardDialog story={story} t={t} lang={lang} onClose={()=>setCard(false)} />}
        </div>
      );
    }

    /* ---------------- the reports behind a story ---------------- */
    const REPORTS_PAGE=12;
    function ReportList({ outlets, side, setSide, t, lang, ownerNote, onTouchStart, onTouchEnd }) {
      const [language,setLanguage]=useState("all"), [day,setDay]=useState("all"), [q,setQ]=useState(""), [sort,setSort]=useState("listed"), [shown,setShown]=useState(REPORTS_PAGE), [more,setMore]=useState(false);
      useEffect(()=>setShown(REPORTS_PAGE),[side,language,day,q,sort]);
      const sideName=(k)=>k==="all"?tx(lang,"All","सभी"):k==="unrated"?tx(lang,"Unrated","बिना रेटिंग"):lbl(k,lang);
      const n=(k)=>k==="all"?outlets.length:outlets.filter(o=>o.lean===k).length;
      const days=Array.from(new Set(outlets.map(o=>o.published?istDay(_ts(o.published.length===10?o.published+"T06:00":o.published)):"").filter(Boolean))).sort().reverse();
      const langs=Array.from(new Set(outlets.map(o=>o.language||"en")));
      const needle=searchNorm(q).trim();
      let list=outlets.filter(o=>(side==="all"||o.lean===side)&&(language==="all"||(o.language||"en")===language)&&(day==="all"||(o.published&&istDay(_ts(o.published.length===10?o.published+"T06:00":o.published))===day))&&(!needle||searchNorm(o.source+" "+(o.headline||"")).includes(needle)));
      if(sort==="new") list=list.slice().sort((a,b)=>String(b.published||"").localeCompare(String(a.published||"")));
      if(sort==="name") list=list.slice().sort((a,b)=>a.source.localeCompare(b.source));
      const filtered=language!=="all"||day!=="all"||needle;
      const clear=()=>{ setSide("all"); setLanguage("all"); setDay("all"); setQ(""); };
      const page=list.slice(0,shown);
      return (
        <div className="mx-auto mt-10 max-w-[840px]" id="arts" onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
          <h2 className={`headline text-[20px] ${t.tp} ${readCls(lang)}`}>{tx(lang,"Who covered it","किसने कवर किया")}</h2>
          <p className={`mt-1.5 text-[12.5px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{ownerNote} {tx(lang,"The numbers on the tabs count reports, so a publication with several reports appears more than once.","टैब पर लिखी संख्या रिपोर्ट गिनती है, इसलिए कई रिपोर्ट वाला प्रकाशन एक से ज़्यादा बार दिखता है।")}</p>
          <div role="group" aria-label={tx(lang,"Filter by rating","रेटिंग से छाँटें")} className={`mt-3 flex flex-wrap gap-x-5 border-b ${t.border}`}>
            {["all","left","center","right","international","unrated"].filter(k=>k==="all"||n(k)>0).map(k=>{ const on=side===k;
              return <button key={k} aria-pressed={on} onClick={()=>setSide(k)} className={`flex items-center gap-1.5 whitespace-nowrap border-b-2 px-1 text-[13.5px] font-semibold ${on?t.tp:t.tf} ${isHi(lang)}`} style={{minHeight:40,borderColor:on?((BIAS[k]&&BIAS[k].ink)||t.ink):"transparent"}}>{sideName(k)}<span className="text-[11.5px]">{n(k)}</span></button>; })}
          </div>
          {outlets.length>5 && <div className="mt-3">
            <button aria-expanded={more} onClick={()=>setMore(!more)} className={`text-[12.5px] font-semibold underline underline-offset-4 ${t.ts} ${isHi(lang)}`} style={{minHeight:32}}>{more?tx(lang,"Hide filters","फ़िल्टर छिपाएँ"):tx(lang,"Filter by publication, language or date","प्रकाशन, भाषा या तारीख़ से छाँटें")}</button>
            {more && <div className="mt-2 grid grid-cols-2 gap-3 md:grid-cols-4">
              <label className={`flex flex-col gap-1 text-[11px] font-medium ${t.tf} ${isHi(lang)}`}>{tx(lang,"Publication or word","प्रकाशन या शब्द")}<input value={q} onChange={e=>setQ(e.target.value)} className={`w-full border px-2 text-[13px] ${t.surface} ${t.border} ${t.tp}`} style={{minHeight:40}} /></label>
              <Select t={t} lang={lang} label={tx(lang,"Language","भाषा")} value={language} onChange={setLanguage} options={[["all",tx(lang,"All","सभी")]].concat(langs.map(l=>[l,l==="hi"?tx(lang,"Hindi","हिंदी"):l==="en"?tx(lang,"English","अंग्रेज़ी"):l.toUpperCase()]))} />
              <Select t={t} lang={lang} label={tx(lang,"Published","प्रकाशित")} value={day} onChange={setDay} options={[["all",tx(lang,"Any day","कोई भी दिन")]].concat(days.map(d=>[d,new Date(d+"T06:30:00Z").toLocaleDateString(lang==="hi"?"hi-IN":"en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"Asia/Kolkata"})]))} />
              <Select t={t} lang={lang} label={tx(lang,"Order","क्रम")} value={sort} onChange={setSort} options={[["listed",tx(lang,"As listed","सूची के अनुसार")],["new",tx(lang,"Newest first","नई पहले")],["name",tx(lang,"Publication A to Z","प्रकाशन के नाम से")]]} />
            </div>}
          </div>}
          <p role="status" className={`mt-3 text-[12px] ${t.tf} ${isHi(lang)}`}>{tx(lang,`Showing ${page.length} of ${pl(list.length,"report","reports")}`,`${list.length} में से ${page.length} रिपोर्ट`)}{filtered?<> · <button onClick={clear} className="underline underline-offset-2">{tx(lang,"Clear filters","फ़िल्टर हटाएँ")}</button></>:null}</p>
          <ul className="mt-2">
            {page.map((o,i)=>{ const ts=_ts(o.published); const wrapped=o.url_kind==="google_news_wrapper";
              const href=/^https?:\/\//i.test(o.publisher_url||"")?o.publisher_url:(/^https?:\/\//i.test(o.url||"")?o.url:null);
              const inner=<><OutletAvatar o={o} side={o.lean} size={28} />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-x-2 gap-y-1"><span className={`text-[13px] font-bold ${t.tp}`}>{o.source}</span><LeanBadge side={o.lean} lang={lang} t={t} />
                    <span className={`text-[11px] ${t.tf} ${isHi(lang)}`}>{o.language==="hi"?tx(lang,"Hindi","हिंदी"):tx(lang,"English","अंग्रेज़ी")}{!isNaN(ts)?` · ${new Date(ts).toLocaleDateString(lang==="hi"?"hi-IN":"en-IN",{day:"numeric",month:"short",timeZone:"Asia/Kolkata"})}`:""}</span></span>
                  {o.headline && <span lang={o.language||"en"} className={`mt-1 block text-[14.5px] leading-snug ${t.ts} ${o.language==="hi"?"read-hi":"serif"}`}>{o.headline}</span>}
                  {wrapped && <span className={`mt-1 block text-[11px] ${t.tf} ${isHi(lang)}`}>{lang==="hi"?"Google News लिंक के ज़रिए":"Opens via Google News"}</span>}
                </span></>;
              return <li key={(o.url||o.source)+i} className={`border-b ${t.border}`}>{href
                ? <a href={href} target="_blank" rel="nofollow noopener noreferrer" onClick={()=>track("source_open",{side:o.lean})} className={`flex items-start gap-3 py-3.5 hover:${t.soft}`}>{inner}<ArrowUpRight size={15} className={`mt-0.5 shrink-0 ${t.tf}`} /><span className="sr-only">{tx(lang,"opens in a new tab","नए टैब में खुलता है")}</span></a>
                : <span className="flex items-start gap-3 py-3.5">{inner}</span>}</li>; })}
          </ul>
          {!list.length && <p className={`py-10 text-center text-[14px] ${t.ts} ${isHi(lang)}`}>{tx(lang,"No reports match these filters.","इन फ़िल्टर से कोई रिपोर्ट नहीं मिली।")}</p>}
          {list.length>shown && <button onClick={()=>setShown(shown+REPORTS_PAGE*2)} className={`mt-4 border px-5 py-2.5 text-[13px] font-semibold ${t.border} ${t.ts} hover:${t.tp} ${isHi(lang)}`}>{tx(lang,`Show ${Math.min(REPORTS_PAGE*2,list.length-shown)} more reports`,`${Math.min(REPORTS_PAGE*2,list.length-shown)} और रिपोर्ट दिखाएँ`)}</button>}
        </div>
      );
    }
    // The reports a framing column was written from, one click away.
    function SupportingReports({ side, outlets, t, lang, showAll }) {
      const mine=outlets.filter(o=>o.lean===side&&o.headline); if(!mine.length) return null;
      return (
        <details className="mt-4">
          <summary className={`cursor-pointer text-[12px] font-semibold ${t.ts} ${isHi(lang)}`} style={{minHeight:28}}>{tx(lang,"View supporting reports","आधार रिपोर्ट देखें")}</summary>
          <ul className="mt-2 space-y-2">{mine.slice(0,4).map((o,i)=><li key={i} className={`text-[12.5px] leading-snug ${t.ts}`}><span className="font-semibold">{o.source}:</span> <span lang={o.language||"en"} className={o.language==="hi"?"read-hi":"serif"}>{o.headline}</span></li>)}</ul>
          <button onClick={showAll} className={`mt-2 text-[12px] font-semibold underline underline-offset-4 ${t.ts} ${isHi(lang)}`} style={{minHeight:28}}>{tx(lang,`All ${lbl(side,lang)} reports`,`${lbl(side,lang)} पक्ष की सभी रिपोर्टें`)}</button>
        </details>
      );
    }

    /* ---------------- one publication ---------------- */
    function OutletPage({ id, t, lang, go, open }) {
      const [d,setD]=useState(null), [err,setErr]=useState(false);
      useEffect(()=>{ let live=true; setD(null); setErr(false); if(!/^[a-z0-9_-]{1,64}$/i.test(id||"")){ setErr(true); return; }
        apiGet("outlets/"+id).then(x=>{ if(live){ setD(x); try{ document.title=`${x.source.name} | Paksh`; }catch(e){} } }).catch(()=>live&&setErr(true)); return ()=>{ live=false; }; },[id]);
      const back=<a href="/sources" onClick={e=>{ e.preventDefault(); go("sources"); }} className={`inline-flex items-center gap-1.5 text-[12.5px] font-semibold ${t.ts} ${isHi(lang)}`} style={{minHeight:32}}><ArrowLeft size={14}/> {tx(lang,"All publications","सभी प्रकाशन")}</a>;
      if(err) return <div className="mx-auto max-w-[840px] px-4 sm:px-8 py-10">{back}<p role="alert" className={`mt-8 text-[17px] ${t.ts} ${readCls(lang)}`}>{tx(lang,"This publication could not be found or loaded.","यह प्रकाशन नहीं मिला या लोड नहीं हो सका।")}</p></div>;
      if(!d) return <PageSkeleton t={t} />;
      const s=d.source||{}; const side=BIAS[s.lean]?s.lean:null;
      return (
        <div className="mx-auto max-w-[840px] px-4 sm:px-8 py-8">
          {back}
          <h1 className={`headline mt-3 text-[30px] sm:text-[38px] ${t.tp} serif`}>{s.name}</h1>
          <p className={`mt-2 text-[14px] ${t.ts} ${isHi(lang)}`}>{side&&<strong style={{color:BIAS[side].ink}}>{tx(lang,"Rated ","रेटिंग: ")}{s.region==="International"?tx(lang,"International (listed, not counted)","अंतरराष्ट्रीय (सूची में, गिनती में नहीं)"):lbl(side,lang)}</strong>}{s.confidence?` · ${tx(lang,"confidence","भरोसा")}: ${confName(s.confidence,lang)}`:""} · {tx(lang,`appears in ${pl(d.n_stories,"story","stories")}`,`${d.n_stories} खबरों में`)}</p>
          <p className={`mt-3 max-w-[66ch] text-[13px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{tx(lang,"A rating describes the publication, not any single article. Paksh's editors assign it with a published rubric. AI never sets it.","रेटिंग प्रकाशन का वर्णन करती है, किसी एक लेख का नहीं। इसे पक्ष के संपादक प्रकाशित रूब्रिक से तय करते हैं, एआई कभी नहीं।")}</p>
          <SourceRow s={s} t={t} lang={lang} />
          <p className="mt-4 flex flex-wrap gap-x-6"><TextLink t={t} lang={lang} href="/contact" onClick={e=>{ e.preventDefault(); go("contact"); }}>{tx(lang,"Challenge this rating","इस रेटिंग पर आपत्ति करें")}</TextLink><TextLink t={t} lang={lang} href="/about" onClick={e=>{ e.preventDefault(); go("about"); }}>{tx(lang,"How ratings work","रेटिंग कैसे होती है")}</TextLink></p>
          {(d.events||[]).length>0 && <div className="mt-9"><SectionTitle t={t} lang={lang}>{tx(lang,"Recent stories it appears in","हाल की खबरें जिनमें यह शामिल है")}</SectionTitle>
            <div className="space-y-5">{d.events.slice(0,20).map(e=><FeedRow key={e.id} story={toCard(e,lang)} t={t} lang={lang} onOpen={open} />)}</div></div>}
        </div>
      );
    }
    function LoadFailed({ t, lang }) {
      return <div className="mx-auto max-w-[640px] px-4 py-24 text-center"><h1 className={`headline text-[24px] ${t.tp} ${readCls(lang)}`}>{tx(lang,"The stories could not be loaded","खबरें लोड नहीं हो सकीं")}</h1>
        <p role="alert" className={`mt-3 text-[14.5px] ${t.ts} ${isHi(lang)}`}>{tx(lang,"Check your connection and try again. Nothing you saved is lost.","अपना कनेक्शन देखें और फिर कोशिश करें। आपकी सहेजी चीज़ें सुरक्षित हैं।")}</p>
        <button onClick={()=>window.location.reload()} className={`mt-6 px-5 py-3 text-[14px] font-semibold ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{tx(lang,"Try again","फिर कोशिश करें")}</button></div>;
    }
    // A first visit gets a line it can ignore, not a wall it must get through. Setup opens only when asked for.
    function WelcomeStrip({ t, lang, onSetup, onDismiss }) {
      return (
        <div className="px-4 sm:px-10"><section aria-label={tx(lang,"Welcome","स्वागत")} className={`flex flex-wrap items-center gap-x-5 gap-y-1 border-b py-2 text-[12.5px] ${t.border} ${t.ts} ${isHi(lang)}`}>
          <p className="min-w-0 flex-1" style={{flexBasis:240}}>{tx(lang,"New here? The bar counts publications, one vote per publisher.","पहली बार आए हैं? बार प्रकाशन गिनती है, हर प्रकाशक का एक वोट।")}</p>
          <button onClick={onSetup} className="font-semibold underline underline-offset-4" style={{minHeight:32}}>{tx(lang,"Choose language and sections","भाषा और सेक्शन चुनें")}</button>
          <button onClick={onDismiss} className={`${t.tf} underline underline-offset-4`} style={{minHeight:32}}>{tx(lang,"Dismiss","हटाएँ")}</button>
        </section></div>
      );
    }
    /* ---------------- STORY (tabbed) ---------------- */
    function StoryPage({ story, t, lang, go, openTopic, related=[], open, a11y, auth, goStoryline }) {
      const fr=story.framing||{};
      const outlets=story.outlets||[];
      const counts={ left:outlets.filter(o=>o.lean==="left").length, center:outlets.filter(o=>o.lean==="center").length, right:outlets.filter(o=>o.lean==="right").length, international:outlets.filter(o=>o.lean==="international").length, unrated:outlets.filter(o=>o.lean==="unrated").length };
      // ONE VOTE PER OWNER: the bias bar counts distinct OWNERS, so co-owned mastheads
      // (Times of India + Navbharat Times) count once. voteRow() reads the authoritative
      // server coverage (count=owner votes, sources=distinct mastheads) and groups the
      // mastheads by owner so the reader can see WHY a side shows "N votes, M outlets".
      const ownerOf={}; outlets.forEach(o=>{ if(o.source) ownerOf[o.source]=o.owner||o.source; });
      const voteRow=(k)=>{ const b=(story.coverage&&story.coverage[k])||{}; const names=b.sources||[]; const votes=(typeof b.count==="number")?b.count:(counts[k]||0); const gm=new Map(); names.forEach(n=>{ const ow=ownerOf[n]||n; if(!gm.has(ow))gm.set(ow,[]); gm.get(ow).push(n); }); return {votes, outlets:names.length, groups:[...gm.entries()]}; };
      // The bias bar's widths come from the distinct-OWNER votes (vc); percentages are
      // derived from those, so the printed scale matches the segments exactly.
      const vc={left:voteRow("left").votes,center:voteRow("center").votes,right:voteRow("right").votes};
      const [atab,setAtab]=useState("all");
      const nums=storyNumbers(story);
      const total=nums.pubs;
      const showReports=(k)=>{ setAtab(k); const el=document.getElementById("arts"); if(el) el.scrollIntoView({behavior:"smooth",block:"start"}); };
      // Story-page maturity P1: a coverage-DEPTH signal (not a factual-confidence one - see
      // UI.thinCoverage's own comment), reusing the SAME `total` outlet count already
      // printed in metaLine below - not a second, possibly-inconsistent number.
      const isThinCoverage = total <= 3;
      // SWIPE L/C/R coverage (design mobile prototype): a horizontal swipe over the coverage
      // list cycles the side filter through the present sides. Keyboard/tab clicks still work.
      const _swipe=React.useRef({x:0,y:0});
      const _tabsOrder=()=>["all"].concat(["left","center","right","international","unrated"].filter(k=>counts[k]>0));
      const onTouchStart=(e)=>{ const p=e.touches&&e.touches[0]; if(p) _swipe.current={x:p.clientX,y:p.clientY}; };
      const onTouchEnd=(e)=>{ const p=e.changedTouches&&e.changedTouches[0]; if(!p) return; const dx=p.clientX-_swipe.current.x, dy=p.clientY-_swipe.current.y;
        if(Math.abs(dx)>48 && Math.abs(dx)>Math.abs(dy)*1.4){ const ord=_tabsOrder(); let i=ord.indexOf(atab); if(i<0)i=0; i=(i+(dx<0?1:-1)+ord.length)%ord.length; setAtab(ord[i]);
          const el=document.getElementById("arts"); if(el) el.scrollIntoView({behavior:"smooth",block:"start"}); } };
      const tp=lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic;
      const region=lang==="hi"?(story.region==="World"?"विश्व":"भारत"):(story.region||"India");
      // Just the total + time here — the left/centre/right breakdown now lives once, visually,
      // in the BiasPill just below. Repeating it as text here would be the same fact twice.
      const metaLine=[pl(nums.reports,tx(lang,"report","रिपोर्ट"),tx(lang,"reports","रिपोर्ट")),pl(nums.pubs,tx(lang,"publication","प्रकाशन"),tx(lang,"publications","प्रकाशन"))].join(" · ");
      const frLen=(v)=>Array.isArray(v)?v.length:(typeof v==="string"&&v.trim()?1:0);
      const sides=["left","center","right"].filter(k=> frLen(fr[k])>0 || counts[k]>0);
      // Distinguish "this story isn't analysed yet" (all sides blank -> pending) from a side
      // that simply lacks enough unique coverage (some side has a summary, this one doesn't).
      const anyFraming=sides.some(k=>frLen(fr[k])>0);
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-6">
          {/* headline block — left-aligned: kicker · region · time, 40px headline, 18px lead (prototype) */}
          <div className="mx-auto max-w-[840px]">
            {/* Phase 40B: the topic label is a real link (Phase 40A: openTopic was passed
                into StoryPage but never invoked - the topic was plain text). Tailwind
                preflight resets <a> color/decoration to inherit, so this is visually
                identical to the plain text it replaces. */}
            <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{story.topic ? <a href={"/topic/"+encodeURIComponent(story.topic)} onClick={e=>{ e.preventDefault(); openTopic&&openTopic(story.topic); }}>{tp}</a> : tp} · {region}{story.created_at?` · ${timeAgo(story.created_at,lang)}`:""}</div>
            {/* Paksh 7: adopts the pk-text-display scale (styles.css) - already matched this
                page's own 30/40px values exactly, so this is a pure consolidation, not a
                size change. Hindi's line-height/letter-spacing overrides stay inline (more
                specific than the class, so they still win). */}
            <h1 className={`headline pk-text-display mt-3 ${t.tp} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.16:1.08,letterSpacing:lang==="hi"?0:"-0.022em",textWrap:"balance"}}>{story.headline}</h1>
            {story.lead && <p className={`mt-4 text-[17px] sm:text-[18px] ${t.tp} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.85:1.62,maxWidth:"62ch",textWrap:"pretty"}}>{story.lead}</p>}
            <div className={`mt-4 text-[12px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{metaLine}{story.auto && <> · {STR[lang].autoTag}</>}{isThinCoverage && <> · {ui("thinCoverage",lang)}</>}
              <span className="block">{story.first_report_at&&<>{tx(lang,"First report: ","पहली रिपोर्ट: ")}{absDate(story.first_report_at,lang)} · </>}{story.created_at?<>{tx(lang,"Latest report: ","नवीनतम रिपोर्ट: ")}{absDate(story.created_at,lang)}</>:tx(lang,"The reports on this story carry no date.","इस खबर की रिपोर्टों पर तारीख दर्ज नहीं है।")}</span>
              {lang==="hi" && <span className="block">{hindiNote(story)}</span>}</div>
            {(story.notes||[]).map(k=><p key={k} role="note" className={`mt-3 border-l-2 pl-3 text-[13px] ${t.ts} ${readCls(lang)}`} style={{borderColor:t.line,lineHeight:lang==="hi"?1.7:1.5,maxWidth:"62ch"}}>{STORY_NOTES[k]?STORY_NOTES[k][lang]:null}</p>)}
          </div>

          {/* bias at a glance — the same solid-pill language as the homepage, no percentages,
              no printed scale. Detailed per-owner arithmetic lives below, in Coverage Breakdown. */}
          <div className="mx-auto mt-6 max-w-[840px]">
            <BiasPill counts={vc} t={t} lang={lang} h={14} />
            {/* Coverage at a glance: the per-lean numbers (an absent lean reads as 0, matching the
                bar's neutral notch), the story's existing Coverage Gap flag if it carries one
                (display only - the formula is untouched), and the one jump to the original reports. */}
            <div className={`mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 mono text-[10.5px] ${t.tf} ${lang==="hi"?"deva":""}`}>
              {["left","center","right"].map(k=>(
                <span key={k} className="inline-flex items-center gap-1.5 uppercase tracking-[0.06em]">
                  <span aria-hidden="true" style={{width:7,height:7,borderRadius:1.5,background:vc[k]>0?BIAS[k].color:t.line,display:"inline-block"}}/>{lbl(k,lang)} {vc[k]||0}
                </span>
              ))}
              {story.blindspot && <BlindspotBadge side={story.blindspot} t={t} lang={lang} />}
              <a href="#arts" onClick={e=>{ e.preventDefault(); const el=document.getElementById("arts"); if(el) el.scrollIntoView({behavior:"smooth",block:"start"}); }} className={`md:ml-auto ${t.ts} hover:${t.tp} underline underline-offset-2`}>{STR[lang].originalReports} ↓</a>
            </div>
            {/* Story-page maturity P1: the Blindspot badge above names the concept but never
                explained it - this is the SAME plain-language sentence already used on the
                Coverage Gaps page (UI.blindspotNote, copied verbatim), so a reader understands
                it without leaving this page. Visually subordinate (smaller, muted, no border/
                card), never a new section or modal. Renders nothing when there is no blindspot. */}
            {story.blindspot && <p className={`mt-1.5 text-[12px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{gapSentence(story,story.blindspot,lang)} {ui("blindspotNote",lang)}</p>}
            <p className={`mt-2 text-[12px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{numbersText(nums,lang)} <a href="/about" onClick={e=>{ e.preventDefault(); go("about"); }} className={`underline underline-offset-2 ${t.ts}`}>{tx(lang,"How this is counted","यह गिनती कैसे होती है")}</a></p>
            <div className="mt-3 border-t pt-2" style={{borderColor:t.line}}><ShareRow path={"/story/"+encodeURIComponent(story.id)} title={story.headline} story={story} t={t} lang={lang} /></div>
          </div>

          {/* hero image — contained in the reading column, restrained crop. No image, no
              placeholder banner: Thumb's own fallback only fires when it's actually rendered,
              so a story with no image simply skips this block entirely. */}
          {story.img && (
            <div className="mx-auto mt-6 max-w-[840px]">
              <Thumb src={story.img} topic={story.topic} title={story.headline} ratio="16 / 9" t={t} lang={lang} optional />
            </div>
          )}

          {/* Reading Lens margin-mark (member) / sign-in nudge (guest). Private; never affects the bar. */}
          {authOn() && (
            <div className="mx-auto mt-3 max-w-[840px]">
              {auth
                ? <div className={`flex items-center gap-1.5 mono text-[10.5px] ${t.tf} ${isHi(lang)}`}><Check size={12}/> {lang==="hi"?"आपके रीडिंग लेंस में दर्ज · सिर्फ़ आपको दिखता है":"Recorded to your Reading Lens · visible only to you"}</div>
                : <button onClick={()=>go("login")} className={`mono text-[10.5px] ${t.tf} hover:${t.tp} ${isHi(lang)}`}>{lang==="hi"?"अपना रीडिंग लेंस बनाने के लिए साइन इन करें — आपके पढ़े का निजी रिकॉर्ड →":"Sign in to build your Reading Lens — a private record of what you read →"}</button>}
            </div>
          )}

          {/* STORYLINE — how this saga developed across days. Gated on the SAME visible-entry
              count StorylineTimeline itself computes (genuine updates, plus the current story
              even if it was the one collapsed) - collapse safety: this story's own page is never
              affected by collapsing, only whether OTHER entries are worth cross-linking here. */}
          {story.storyline && (()=>{ const _visible=(story.storyline.events||[]).filter(ev=>ev.is_update!==false || String(ev.id)===String(story.id));
            return _visible.length>1 && (
            <div className="mx-auto mt-10 max-w-[840px]">
              <div className="mb-1 flex items-baseline justify-between gap-3 pb-2" style={{borderBottom:`1px solid ${t.ink}`}}>
                <h2 className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?"यह खबर कैसे विकसित हुई":"How this developed"}</h2>
                <button onClick={()=>goStoryline&&goStoryline(story.storyline.id)} className={`mono text-[10.5px] ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{_visible.length} {lang==="hi"?"अपडेट · पूरी कड़ी →":"updates · full storyline →"}</button>
              </div>
              <StorylineTimeline storyline={story.storyline} currentId={story.id} t={t} lang={lang} open={open} />
            </div>
            ); })()}

          {/* STORY CONTEXT — a Stage-2-VERIFIED connection to one specific earlier event,
              with a frozen historical snapshot (Phase 21G). Distinct from Storyline above:
              Storyline is broad similarity-based grouping (a saga of many linked events);
              this is one confirmed relationship, converted server-side into a restrained
              editorial label, plus what changed if that has been established. Renders
              nothing when story.story_context is absent - no LLM call, no graph traversal
              happens in the browser; this is already-validated build-time data. */}
          {story.story_context && story.story_context.historical_event && (
            <div className="mx-auto mt-10 max-w-[840px]">
              <div className="pb-2" style={{borderBottom:`1px solid ${t.ink}`}}>
                <h2 className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?"पृष्ठभूमि":"Context"}</h2>
              </div>
              <div className="mt-3">
                <div className={`mono text-[10.5px] uppercase tracking-[0.08em] ${t.tf} ${lang==="hi"?"deva":""}`}>
                  {(story.story_context.relationship_label && story.story_context.relationship_label[lang]) || story.story_context.relationship_label?.en}
                </div>
                <a href={"/story/"+encodeURIComponent(story.story_context.historical_event.id)}
                   onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open&&open(story.story_context.historical_event.id); }}
                   className={`block no-underline group cursor-pointer mt-1.5 headline text-[16px] ${t.ts} serif group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.35}}>
                  {story.story_context.historical_event.title}
                </a>
                {story.story_context.historical_event.date && (
                  <div className={`mono text-[10px] mt-1 ${t.tf}`}>{absDate(story.story_context.historical_event.date,lang)||timeAgo(story.story_context.historical_event.date,lang)}</div>
                )}
                {story.story_context.delta_text && (
                  <p className={`mt-3 text-[14.5px] ${t.ts} serif`} style={{lineHeight:1.6,maxWidth:"62ch"}}>{story.story_context.delta_text}</p>
                )}
              </div>
            </div>
          )}

          {/* how each side framed it — 3-up bordered table (desktop) / stacked cards (mobile) */}
          {sides.length>0 && (
          <div className="mt-10">
            <div className="mb-4 flex items-baseline justify-between gap-3">
              {/* Phase 40D-B: exactly one lean covered -> "how sources are covering it"
                  (synthesis), not "how each side is framing it" (a comparison this
                  story structurally can't show, since there's only one side present).
                  2/3-lean stories are completely unchanged. */}
              <h2 className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{sides.length===1 ? STR[lang].framingTitleSingle : STR[lang].framingTitle}</h2>
              <span className={`mono text-[10.5px] hidden sm:inline ${t.tf} ${lang==="hi"?"deva":""}`}>{lang==="hi"?"बराबर कॉलम · क्रम बार जैसा":"equal columns · order matches the bar"}</span>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3 md:gap-0 md:border" style={{borderColor:t.ink}}>
              {sides.map(k=>(
                <div key={k} className="flex flex-col border md:border-0 md:border-r last:md:border-r-0" style={{borderColor:t.ink}}>
                  <div className={`flex items-center justify-between ${t.soft}`} style={{padding:"8px 12px",borderBottom:`1px solid ${t.line}`}}>
                    <span className={`text-[10.5px] font-bold uppercase tracking-[0.06em] ${lang==="hi"?"deva":""}`} style={{color:BIAS[k].ink}}>{lbl(k,lang)} · {pl(vc[k],tx(lang,"publisher","प्रकाशक"),tx(lang,"publishers","प्रकाशक"))}</span>
                    <span style={{width:10,height:10,background:BIAS[k].color,border:`1px solid ${t.ink}`}}/>
                  </div>
                  <div className={`flex flex-1 flex-col p-4 ${t.surface}`}>
                    {/* Deterministic guardrail, independent of what the model wrote: a single
                        rated owner must never read as that side's consensus. Based on the real
                        vote count (vc[k]), not the model's wording. */}
                    {vc[k]===1 && Array.isArray(fr[k]) && fr[k].length>0 && (
                      <p className={`mt-3.5 mono text-[10px] uppercase tracking-[0.08em] ${t.tf} ${lang==="hi"?"deva":""}`}>{ui("soleOutlet",lang)}</p>
                    )}
                    {vc[k]===2 && frLen(fr[k])>0 && <p className={`mt-3.5 text-[11.5px] ${t.tf} ${isHi(lang)}`}>{tx(lang,"Limited evidence: two publishers","सीमित प्रमाण: दो प्रकाशक")}</p>}
                    {Array.isArray(fr[k]) && fr[k].length
                      ? <ul className="mt-3.5 space-y-2">{fr[k].map((p,i)=>(
                          <li key={i} className={`flex gap-2 text-[14px] md:text-[14.5px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.7:1.55}}>
                            <span className="mt-[8px] h-1.5 w-1.5 shrink-0 rounded-full" style={{background:BIAS[k].color}}/>{p}</li>))}</ul>
                      : (typeof fr[k]==="string" && fr[k].trim())
                        ? <p className={`mt-3.5 text-[14.5px] md:text-[15px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.62}}>{fr[k]}</p>
                        : <p className={`mt-3.5 text-[13px] italic ${t.tf} ${readCls(lang)}`}>{lang==="hi"&&story.noHiFraming?"पक्षों की यह तुलना अभी सिर्फ़ अंग्रेज़ी में उपलब्ध है।":anyFraming?STR[lang].framingThin:STR[lang].framingPending}</p>}
                    <SupportingReports side={k} outlets={outlets} t={t} lang={lang} showAll={()=>showReports(k)} />
                  </div>
                </div>
              ))}
            </div>
            <p className={`mt-3 text-[12px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{tx(lang,"Written by AI from the headlines and extracts Paksh collected, and it can be wrong. Reports from the same publisher are not independent of each other. Open the original reports to check.","यह पक्ष द्वारा जुटाई गई सुर्खियों और अंशों से एआई ने लिखा है, और इसमें ग़लती हो सकती है। एक ही प्रकाशक की रिपोर्ट एक-दूसरे से स्वतंत्र नहीं होतीं। जाँचने के लिए मूल रिपोर्ट खोलें।")}</p>
          </div>
          )}

          {/* Report an issue — quiet, secondary, no auth gate (guests and accounts both get
              it). Placed right after the main story content/summary (headline, lead, bias-at-
              a-glance, storyline/context, per-side framing) and before the sourced-article
              list below - the boundary between "the story itself" and "who covered it", not
              tucked in beside the outlet list. Label is deliberately bare ("Report an issue"
              only, no supporting sentence) per the 2026-09-29 placement fix. Reuses TextLink,
              the same primitive already used for the back link and share/copy actions - no new
              visual pattern. Carries only article_id + the already-rendered headline (both
              already public on this very page) through the query string; ContactPage treats
              article_id as the only trusted value and re-derives the canonical story URL from
              it rather than trusting anything in the URL as a URL. Functionality (query
              params, /contact report mode, Formspree submission, issue types, auth behavior)
              is completely unchanged from before - this is a placement/label-only move. */}
          <div className="mx-auto mt-6 max-w-[840px]">
            <TextLink t={t} lang={lang}
              href={`/contact?report=1&article_id=${encodeURIComponent(story.id)}&article_title=${encodeURIComponent(story.headline||"")}`}
              onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); go(`contact?report=1&article_id=${encodeURIComponent(story.id)}&article_title=${encodeURIComponent(story.headline||"")}`); }}>
              {lang==="hi"?"समस्या रिपोर्ट करें":"Report an issue"}
            </TextLink>
          </div>

          {/* Coverage Breakdown (Total sources / per-side vote counts / international /
              unrated) removed — user-facing presentation only. voteRow() is unchanged and
              still powers the outlet list ("Who covered it") below via its owner grouping. */}

          {/* articles */}
          <ReportList outlets={outlets} side={atab} setSide={setAtab} t={t} lang={lang} ownerNote={nums.intl||nums.unrated?STR[lang].nonVoting:""} onTouchStart={onTouchStart} onTouchEnd={onTouchEnd} />

          {/* More on this topic — keep the reader moving instead of dead-ending here */}
          {related && related.length>0 && open && (
            <div className="mx-auto mt-12 max-w-[1000px]">
              <div className="mb-4 pb-2" style={{borderBottom:`1px solid ${t.ink}`}}>
                <h2 className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?`${tp} पर और खबरें`:`More on ${tp}`}</h2>
              </div>
              <div className="grid gap-x-7 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
                {related.map(s=><GridCard key={s.id} story={s} t={t} lang={lang} onOpen={open} />)}
              </div>
            </div>
          )}
        </div>
      );
    }

    /* ---------------- other pages ---------------- */
    function PageWrap({ children }) { return <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-8">{children}</div>; }

    /* ================================================================================
       PHASE 6.2 — DESIGN FOUNDATION PRIMITIVES
       ================================================================================
       Purely additive: not one existing page/route below references these yet, and
       nothing above this block was changed. They exist so the NEXT phases (homepage,
       StoryPage, Search, Login redesigns) have a shared Divider/TextLink/Button/Input
       to build with instead of re-hand-styling each one per component, the way the
       ~70 existing components above still do (left untouched, per that phase's scope).
       `PageWrap` above and `SectionTitle` (defined earlier) already serve as this
       app's Layout/Container and Section-header primitives — no new code needed for
       either. All four below take the same `t` (theme tokens) / `lang` props every
       other component already takes, so they drop into either theme with no extra
       wiring, and follow static/styles.css's Phase 6.2 token block where useful. */

    // Divider — one hairline rule. "Structure carried by hairlines + space, never by
    // radii" (styles.css's own words) — this is that rule, extracted. `strong` gives
    // the heavier 2px weight used under section headers / the bias bar.
    function Divider({ t, strong, className }) {
      return <div className={className||""} style={{borderTop:`${strong?2:1}px solid ${t.line}`}} />;
    }

    // TextLink — the eyebrow-styled interactive-text pattern already repeated for back
    // links, share/copy actions and "see all →" CTAs across Header/StoryPage/LoginPage.
    // Renders an <a> when `href` is given, a <button> otherwise; both look identical.
    function TextLink({ children, onClick, href, t, lang, icon:Icon, className }) {
      const cls = `inline-flex items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""} ${className||""}`;
      const style = { letterSpacing: lang==="hi"?0:".1em" };
      return href
        ? <a href={href} onClick={onClick} className={cls} style={style}>{Icon && <Icon size={14}/>} {children}</a>
        : <button type="button" onClick={onClick} className={cls} style={style}>{Icon && <Icon size={14}/>} {children}</button>;
    }

    // Button — primary (ink-filled, matches LoginPage's submit button) / outline (matches
    // AccountPage's sign-out button) variants. Two variants only, deliberately — this app
    // has never needed a third.
    function Button({ children, onClick, type="button", variant="primary", disabled, t, lang, className }) {
      const base = `inline-flex items-center justify-center gap-1.5 px-5 py-2.5 text-[14px] font-semibold disabled:opacity-60 ${lang==="hi"?"deva":""}`;
      const variants = {
        primary: `rounded-full ${t.cta} ${t.ctaT}`,
        outline: `border ${t.border} ${t.ts} hover:${t.tp}`,
      };
      return <button type={type} onClick={onClick} disabled={disabled} className={`${base} ${variants[variant]||variants.primary} ${className||""}`}>{children}</button>;
    }

    // Input — matches the text-input styling already hand-duplicated across LoginPage,
    // SearchPage and ContactPage. Spreads `...props` so it's a drop-in for a plain
    // <input> (value/onChange/type/placeholder/etc.) with the theme wired through `t`.
    function Input({ t, lang, className, ...props }) {
      return <input {...props} className={`w-full border px-3.5 py-2.5 text-[15px] outline-none ${t.surface} ${t.border} ${t.tp} focus:border-current ${lang==="hi"?"deva":""} ${className||""}`} />;
    }
    // Paksh 7: GapRateColumns removed as confirmed dead code - no call site anywhere in the
    // file. The live blindspot treatment is GapCard below: BiasPill (the same grammar as
    // every other card) plus a clay-coloured plain-language sentence ("— no Left coverage
    // yet."), not a hatch/column visualization.
    // A single coverage-gap card: which side missed it (eyebrow, clay), the headline, a
    // Gap card (6.3B.7) — no hatch, no bar chart, no bordered-card chrome. `lead` (the starkest
    // story in a column, already sorted first) gets an optional image and larger type, resting
    // on typography/whitespace, not a container; every other story is a compact typographic row
    // with a hairline above it. Both share the same BiasPill grammar as the rest of the site and
    // the same plain-language "covered / not yet covered" sentence, unchanged from before.
    function GapCard({ story, gapSide, t, lang, onOpen, lead }) {
      const c=story.counts||{left:0,center:0,right:0};
      const gapN=c[gapSide]||0;
      const said=gapSentence(story,gapSide,lang); const st=GAP_STATE[gapState(story,gapSide)][lang==="hi"?1:0];
      const seen=ratedVotes(story)-gapN;
      const others=tx(lang,`Detected in ${pl(seen,"other rated publisher","other rated publishers")}: ${["left","center","right"].filter(k=>k!==gapSide&&c[k]).map(k=>`${lbl(k,lang)} ${c[k]}`).join(", ")}.`,`${seen} अन्य रेटेड प्रकाशकों में मिली: ${["left","center","right"].filter(k=>k!==gapSide&&c[k]).map(k=>`${lbl(k,lang)} ${c[k]}`).join(", ")}।`);
      const kick=lang==="hi"?(TOPIC_HI[story.topic]||story.topic):story.topic;
      const onClick=e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); onOpen(story.id); };
      if (lead) {
        return (
          <a href={"/story/"+encodeURIComponent(story.id)} onClick={onClick} className="block no-underline group cursor-pointer">
            {story.img && <div className="mb-4"><Thumb src={story.img} topic={story.topic} title={story.headline} ratio="16 / 9" t={t} lang={lang} /></div>}
            <span className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".1em"}}>{kick}{story.created_at?` · ${timeAgo(story.created_at,lang)}`:""}</span>
            <h3 className={`headline mt-2 text-[22px] sm:text-[25px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.2,textWrap:"balance"}}>{story.headline}</h3>
            <div className="mt-3 w-36"><BiasPill counts={c} t={t} lang={lang} h={10} /></div>
            <div className={`mt-2.5 text-[13px] ${t.blind} ${readCls(lang)}`} style={{lineHeight:1.5}}><strong>{st}.</strong> {said} <span className={t.ts}>{others}</span></div>
          </a>
        );
      }
      return (
        <a href={"/story/"+encodeURIComponent(story.id)} onClick={onClick} className={`flex items-start gap-3.5 border-t pt-3.5 no-underline group cursor-pointer`} style={{borderColor:t.line}}>
          <div className="mt-0.5 w-16 shrink-0"><BiasPill counts={c} t={t} lang={lang} h={5} /></div>
          <div className="min-w-0 flex-1">
            <h4 className={`text-[14.5px] ${t.ts} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.35,textWrap:"pretty"}}>{story.headline}</h4>
            <div className={`mt-1 text-[11.5px] ${t.blind} ${isHi(lang)}`} style={{lineHeight:1.5}}>{said} <span className={t.ts}>{others}</span></div>
          </div>
        </a>
      );
    }
    function BlindspotPage({ left, right, roster, agg, stats, t, lang, open, go, auth, lens, freshness }) {
      // left = left_heavier (RIGHT is the under-covered side); right = right_heavier (LEFT is).
      const cards=[];
      (right||[]).forEach(s=>cards.push({story:s, gapSide:"left"}));
      (left||[]).forEach(s=>cards.push({story:s, gapSide:"right"}));
      // Pre-launch presentation fix (2026-09-29): India gaps must lead, International/World
      // gaps follow - a primary sort key added ahead of the existing starkest-first order,
      // which stays the secondary/tie-breaking sort exactly as before (so ordering WITHIN
      // each region is unchanged). Region is a strict two-value field ("India"/"World" - see
      // toCard()'s region:e.region||"India"); anything unexpected falls to World's priority,
      // never India's. No change to the gap formula, qualification threshold, or which
      // stories qualify - only the render order of the same two columns.
      const gapRegionPriority=s=>s.region==="India"?0:1;
      // 2026-10-15: the old secondary key (raw missing-side count, ascending) discarded the
      // export's recency decay (gap score * 0.5^(age/72h)), so months-old "0 Right" stories sat
      // above fresh "1 Right" ones. Array.sort is stable: with region as the ONLY key, each
      // column keeps the export's recency-weighted order within a region.
      cards.sort((a,b)=>gapRegionPriority(a.story)-gapRegionPriority(b.story));
      // 6.3B.7 — the two facing columns ARE the Left/Right split now, so no separate filter
      // control is needed. Centre is still deliberately never a column: a Centre-only story is
      // "thinly covered", not a blindspot, in the current editorial model.
      const [topic,setTopic]=useState("all"), [region,setRegion]=useState("all"), [span,setSpan]=useState("all"), [kind,setKind]=useState("all"), [min,setMin]=useState("0");
      const newestGap=cards.reduce((mx,c)=>((c.story.created_at||"")>mx?c.story.created_at:mx),"");
      const inSpan=(c)=>span==="all"||hoursOld(c.story.created_at)<=Number(span);
      const shownCards=foldSimilar(cards.filter(c=>(topic==="all"||c.story.topic===topic)&&(region==="all"||c.story.region===region)&&inSpan(c)&&(kind==="all"||gapState(c.story,c.gapSide)===kind)&&ratedVotes(c.story)>=Number(min)));
      const filtered=topic!=="all"||region!=="all"||span!=="all"||kind!=="all"||min!=="0";
      const topics=Array.from(new Set(cards.map(c=>c.story.topic).filter(Boolean))).sort();
      const mon=monitoring(freshness);
      const leftMissing = shownCards.filter(c=>c.gapSide==="left");
      const rightMissing = shownCards.filter(c=>c.gapSide==="right");
      // Progressive reveal per column instead of a hard cutoff — the lead item always shows;
      // `visible` counts additional (non-lead) rows.
      const PAGE=10;
      const [visLeft,setVisLeft]=useState(PAGE);
      const [visRight,setVisRight]=useState(PAGE);
      const pad="px-4 sm:px-10";
      // "Tuned to your reading" (member): the side you read LEAST is the side you most miss, so
      // surface up to 3 gaps where that side is the under-covered one, preferring topics you read.
      const sides=(lens&&lens.sides)||{};
      const leastSide=["left","center","right"].reduce((a,b)=>((sides[b]||0)<(sides[a]||0)?b:a),"left");
      const tuned=(auth&&lens&&lens.total>0)
        ? cards.filter(c=>c.gapSide===leastSide).sort((a,b)=>{ const at=lens.topics.indexOf(a.story.topic), bt=lens.topics.indexOf(b.story.topic); return (at<0?99:at)-(bt<0?99:bt); }).slice(0,3)
        : [];
      const methodNote = lang==="hi"
        ? "किसी खबर को कवरेज का अंतर उसी अंकगणित से चिह्नित किया जाता है जैसे बार: प्रति झुकाव अलग कवर करने वाले आउटलेट, एक स्वामी एक वोट। कोई लेख आँका नहीं जाता, केवल गिना जाता है।"
        : "A story is flagged a Coverage Gap by the same arithmetic as the bar: distinct covering outlets per lean, one vote per owner. No article is judged, only counted.";
      // The fuller "why this isn't necessarily bias" explanation — same STR.m_gap template the
      // About page already fills from the same agg fields, surfaced here where the claim is
      // actually made, not only on a separate Method page.
      const gapText = agg.total!=null ? (STR[lang].m_gap||"")
        .replace("{total}",agg.total).replace("{rh}",agg.right_heavier).replace("{lh}",agg.left_heavier)
        .replace("{lo}",agg.left_outlets).replace("{ro}",agg.right_outlets) : "";
      // One column, either side: lead item gets image + larger type and no card chrome; the
      // rest are compact typographic rows; an empty column states its absence in prose, not 0/—.
      // Folded near-duplicates, and the way to tell Paksh it missed something.
      const GapActions=({g})=>{ const q=`contact?report=1&issue=missing&article_id=${encodeURIComponent(g.story.id)}&article_title=${encodeURIComponent(g.story.headline||"")}`;
        return <div className={`mt-1 text-[12px] ${t.tf} ${isHi(lang)}`}>
          <a href={"/"+q} onClick={e=>{ e.preventDefault(); go(q); }} className="underline underline-offset-2">{tx(lang,"Seen coverage we missed? Tell us","हमसे छूटी कवरेज देखी? बताएँ")}</a>
          {(g.similar||[]).length>0 && <span className="block mt-1">{tx(lang,"Similar story also listed: ","मिलती-जुलती खबर: ")}{g.similar.map(x=><a key={x.id} href={"/story/"+encodeURIComponent(x.id)} onClick={e=>{ e.preventDefault(); open(x.id); }} className={`underline underline-offset-2 ${readCls(lang)}`}>{x.headline}</a>)}</span>}
        </div>; };
      const Column=({side,items,visible,setVisible,label})=>{
        const rest=items.slice(1,1+visible);
        const more=items.length-(1+visible);
        return (
          <div>
            <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}><h2>{label} ({items.length})</h2></div>
            {items.length===0
              ? <p className={`headline mt-5 text-[20px] sm:text-[22px] ${t.blind} ${readCls(lang)}`} style={{lineHeight:1.3}}>{filtered?tx(lang,"No gaps match these filters.","इन फ़िल्टर से कोई अंतर नहीं मिला।"):tx(lang,"No gaps detected on this side.","इस तरफ़ कोई अंतर नहीं मिला।")}</p>
              : <>
                  <div className="mt-5"><GapCard story={items[0].story} gapSide={items[0].gapSide} t={t} lang={lang} onOpen={open} lead /><GapActions g={items[0]} /></div>
                  {rest.length>0 && <div className="mt-7 space-y-3.5">{rest.map(g=><div key={g.story.id}><GapCard story={g.story} gapSide={g.gapSide} t={t} lang={lang} onOpen={open} /><GapActions g={g} /></div>)}</div>}
                  {more>0 && (
                    <button onClick={()=>setVisible(v=>v+PAGE)} className={`mt-6 border px-5 py-2.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{ui("showMore",lang)} ({more})</button>
                  )}
                </>}
          </div>
        );
      };
      return (
        <div className="mx-auto max-w-[1280px]">
          {/* restrained editorial heading — no statistic, no explanatory prose; the concept
              is communicated by the story cards and their side-indicator bars below. */}
          <div className={pad}>
            <h1 className={`headline mt-8 ${t.tp} ${readCls(lang)}`} style={{fontSize:"clamp(26px,4vw,40px)",letterSpacing:lang==="hi"?0:"-0.018em"}}>{STR[lang].osTitle}</h1>
            <p className={`mt-2 max-w-[72ch] text-[15px] leading-relaxed ${t.ts} ${readCls(lang)}`}>{tx(lang,"Stories that Paksh detected mostly in publications rated on one side. A gap is a limit of what we detected. It is not proof that anyone ignored a story: a report can be missed, sit behind a paywall or appear later.","वे खबरें जो पक्ष को ज़्यादातर एक तरफ़ की रेटिंग वाले प्रकाशनों में मिलीं। अंतर का मतलब सिर्फ़ इतना है कि हमें क्या मिला। यह इस बात का सबूत नहीं कि किसी ने खबर को नज़रअंदाज़ किया: रिपोर्ट छूट सकती है, पेवॉल के पीछे हो सकती है या बाद में आ सकती है।")}</p>
            <dl className={`mt-4 grid gap-x-8 gap-y-2 border-y py-3 text-[12.5px] sm:grid-cols-3 ${t.border} ${t.ts} ${isHi(lang)}`}>
              <div><dt className={t.tf}>{tx(lang,"Publications counted","गिने गए प्रकाशन")}</dt><dd>{["left","center","right"].map(k=>`${lbl(k,lang)} ${roster[k]||0}`).join(" · ")}</dd></div>
              <div><dt className={t.tf}>{tx(lang,"Last checked","आख़िरी जाँच")}</dt><dd>{mon.at?absDate(mon.at,lang):GAP_STATE.unavailable[lang==="hi"?1:0]}</dd></div>
              <div><dt className={t.tf}>{tx(lang,"Monitoring in the last active day","पिछले सक्रिय दिन की निगरानी")}</dt><dd>{mon.state==="unavailable"?GAP_STATE.unavailable[lang==="hi"?1:0]:<>{tx(lang,`${mon.n} of ${mon.of} rated publications delivered reports`,`${mon.of} में से ${mon.n} रेटेड प्रकाशनों से रिपोर्ट मिली`)}{mon.state==="incomplete"&&<strong className={t.blind}> · {GAP_STATE.incomplete[lang==="hi"?1:0]}</strong>}</>}</dd></div>
            </dl>
            {hoursOld(newestGap)>STALE_HOURS && newestGap && <p role="status" className={`mt-3 text-[12.5px] ${t.blind} ${isHi(lang)}`}>{tx(lang,`Updates are paused or delayed. The newest story here is from ${absDate(newestGap,"en")}.`,`अपडेट रुके हुए हैं या देर से आ रहे हैं। यहाँ की सबसे नई खबर ${absDate(newestGap,"hi")} की है।`)}</p>}
            <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-5">
              <Select t={t} lang={lang} label={tx(lang,"Topic","विषय")} value={topic} onChange={setTopic} options={[["all",tx(lang,"All topics","सभी विषय")]].concat(topics.map(x=>[x,lang==="hi"?(TOPIC_HI[x]||x):x]))} />
              <Select t={t} lang={lang} label={tx(lang,"Region","क्षेत्र")} value={region} onChange={setRegion} options={[["all",tx(lang,"India and world","भारत और विश्व")],["India",tx(lang,"India","भारत")],["World",tx(lang,"World","विश्व")]]} />
              <Select t={t} lang={lang} label={tx(lang,"Latest report","नवीनतम रिपोर्ट")} value={span} onChange={setSpan} options={[["all",tx(lang,"Any time","कभी भी")],["24",tx(lang,"Last 24 hours","पिछले 24 घंटे")],["72",tx(lang,"Last 3 days","पिछले 3 दिन")],["168",tx(lang,"Last 7 days","पिछले 7 दिन")]]} />
              <Select t={t} lang={lang} label={tx(lang,"Detected coverage","मिली कवरेज")} value={kind} onChange={setKind} options={[["all",tx(lang,"Zero or low","शून्य या कम")],["zero",GAP_STATE.zero[lang==="hi"?1:0]],["low",GAP_STATE.low[lang==="hi"?1:0]]]} />
              <Select t={t} lang={lang} label={tx(lang,"Rated publishers","रेटेड प्रकाशक")} value={min} onChange={setMin} options={[["0",tx(lang,"Any number","कोई भी संख्या")],["5",tx(lang,"5 or more","5 या ज़्यादा")],["10",tx(lang,"10 or more","10 या ज़्यादा")]]} />
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2"><ShareRow path="/blindspot" title={tx(lang,"Coverage gaps on Paksh","पक्ष पर कवरेज का अंतर")} t={t} lang={lang} />
              <a href="/about" onClick={e=>{ e.preventDefault(); go("about"); }} className={`text-[12.5px] font-semibold underline underline-offset-4 ${t.ts} ${isHi(lang)}`}>{tx(lang,"How gaps are measured","अंतर कैसे मापे जाते हैं")}</a></div>
          </div>

          {/* facing columns — absence gets the same room as presence: a full editorial sentence,
              not a smaller/greyed box, when a side has nothing to show. */}
          <div className={`${pad} py-8 sm:py-10`}>
            <div className="grid gap-10 lg:grid-cols-2 lg:gap-x-14">
              <div className="lg:border-r lg:pr-14" style={{borderColor:t.line}}>
                <Column side="left" items={leftMissing} visible={visLeft} setVisible={setVisLeft} label={tx(lang,"Little or none detected: Left","कम या शून्य कवरेज मिली: वाम")} />
              </div>
              <div>
                <Column side="right" items={rightMissing} visible={visRight} setVisible={setVisRight} label={tx(lang,"Little or none detected: Right","कम या शून्य कवरेज मिली: दक्षिण")} />
              </div>
            </div>
          </div>

          {/* closing register — quieter: tuned-to-your-reading, the full methodology paragraph,
              one ad. */}
          <div className={`${pad} pb-14`}>
            <div className="max-w-[840px] space-y-8">
              {tuned.length>0 && (
                <div style={{borderLeft:`2px solid ${BIAS.left.color}`}} className={`${t.soft} p-4`}>
                  <div className="flex items-baseline justify-between gap-3">
                    <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".1em"}}>{lang==="hi"?"आपके पढ़ने के हिसाब से":"Tuned to your reading"}</div>
                    <button onClick={()=>go("lens")} className={`mono text-[10px] ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{lang==="hi"?"लेंस →":"Lens →"}</button>
                  </div>
                  <p className={`mt-2 text-[13px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.7:1.5}}>{lang==="hi"?`आप ${lbl(leastSide,lang)} पक्ष की कवरेज सबसे कम पढ़ते हैं, ये उस पक्ष पर कम कवर हुई खबरें हैं।`:`You read ${lbl(leastSide,lang)} coverage the least, so these are gaps where little was detected from that side.`}</p>
                  <div className="mt-3 space-y-2.5">
                    {tuned.map(g=>(
                      <a key={g.story.id} href={"/story/"+encodeURIComponent(g.story.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(g.story.id); }} className={`block no-underline group cursor-pointer headline text-[14px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.3}}>{g.story.headline}</a>
                    ))}
                  </div>
                </div>
              )}
              <div className={`border-t pt-6 ${t.border}`}>
                <h2 className={`headline text-[20px] ${t.tp} ${readCls(lang)} mb-2`}>{STR[lang].m_gapH}</h2>
                <p className={`text-[15px] leading-[1.62] ${t.ts} ${readCls(lang)}`}>{gapText||methodNote}</p>
                <div className={`mt-3 mono text-[11px] ${t.tf}`}>{stats.stories} {lang==="hi"?"खबरें ट्रैक":"stories tracked"}</div>
              </div>
              <AdSlot t={t} lang={lang} />
            </div>
          </div>
        </div>
      );
    }
    // 6.3B.8 — Discovery family: a newspaper contents page, not a grid of topic cards.
    // `topics` is already ordered by story count (most active first, see topicsOrdered in
    // PakshApp), so the top 4 lead with real weight (a representative recent headline pulled
    // from `cards`); the rest read as a quiet multi-column index — name + count, no boxes.
    function TopicsHub({ topics, counts, t, lang, goTopic, cards }) {
      const LEAD_N=4;
      const lead=topics.slice(0,LEAD_N), rest=topics.slice(LEAD_N);
      const recentFor=(tp)=>(cards||[]).find(c=>c.topic===tp);
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{lang==="hi"?"सभी विषय":"All Topics"}</h1>
          <div className="mt-8 grid gap-x-10 gap-y-8 sm:grid-cols-2" style={{borderBottom:`1px solid ${t.ink}`,paddingBottom:32}}>
            {lead.map(tp=>{ const rc=recentFor(tp); const label=lang==="hi"?(TOPIC_HI[tp]||tp):tp;
              return (
                <a key={tp} href={"/topic/"+encodeURIComponent(tp)} onClick={e=>{ e.preventDefault(); goTopic(tp); }} className="block text-left">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className={`headline text-[24px] sm:text-[28px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.014em"}}>{label}</span>
                    <span className={`mono text-[11px] shrink-0 ${t.tf}`}>{counts[tp]||0}</span>
                  </div>
                  {rc && <div className={`mt-1.5 text-[13.5px] leading-snug lc-2 ${t.ts} ${readCls(lang)}`}>{rc.headline}</div>}
                </a>
              );
            })}
          </div>
          {rest.length>0 && (
            <div className="mt-8 columns-2 lg:columns-3" style={{columnGap:"2.25rem"}}>
              {rest.map(tp=>(
                <a key={tp} href={"/topic/"+encodeURIComponent(tp)} onClick={e=>{ e.preventDefault(); goTopic(tp); }} className={`mb-0 flex w-full items-baseline justify-between gap-2 border-b py-2.5 text-left ${t.border}`} style={{breakInside:"avoid"}}>
                  <span className={`text-[14px] ${t.ts} hover:${t.tp} ${readCls(lang)}`}>{lang==="hi"?(TOPIC_HI[tp]||tp):tp}</span>
                  <span className={`mono text-[10.5px] shrink-0 ${t.tf}`}>{counts[tp]||0}</span>
                </a>
              ))}
            </div>
          )}
        </div>
      );
    }
    // 6.3B.8 — a section front, not a miniature homepage: one lead (typography + image, no
    // card chrome), a small secondary tier (SectionCard, already BiasPill-based), then the
    // rest as a dense BriefRow list with progressive reveal — the same tiering vocabulary
    // HomeView already established, reused rather than reinvented, without HomeView's own
    // masthead-style "Top Stories" header or right rail (this is a section, not the front page).
    function TopicPage({ topic, items, total, onMore, loadingMore, t, lang, open, go, auth, followingTopic, onToggleFollowTopic }) {
      const label=lang==="hi"?(TOPIC_HI[topic]||topic):topic;
      const [visible,setVisible]=useState(20);
      const PAGE=20;
      const lead=items[0], section=items.slice(1,5), rest=items.slice(5,5+visible);
      const all=Math.max(total||0,items.length), more=all-5-visible;
      return (
        <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-10">
          {/* Regression fix: /topics now lands on the new editorial-sections hub, not this
              raw-topic list, so this page's own parent hub is /all-topics (same TopicsHub
              component, still fully intact) - not /topics. */}
          <a href="/all-topics" onClick={e=>{ e.preventDefault(); go("all-topics"); }} className={`mb-4 inline-flex items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp} ${isHi(lang)}`} style={{letterSpacing:lang==="hi"?0:".1em"}}><ArrowLeft size={14}/> {lang==="hi"?"सभी विषय":"All Topics"}</a>
          <div className="flex items-center justify-between gap-3 pb-3" style={{borderBottom:`2px solid ${t.ink}`}}>
            <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{label}</h1>
            <div className="flex shrink-0 items-center gap-3">
              <span className={`mono text-[11px] ${t.tf}`}>{total===null?"":all}</span>
              {authOn() && onToggleFollowTopic && <FollowButton on={!!followingTopic} onToggle={()=>onToggleFollowTopic(topic)}
                labelOn={lang==="hi"?"फ़ॉलो हो रहा है":"Following"} labelOff={lang==="hi"?"+ फ़ॉलो टॉपिक":"+ Follow topic"} t={t} lang={lang} />}
            </div>
          </div>
          {!items.length ? (
            <div className={`py-24 text-center ${t.tf} ${isHi(lang)}`}>{STR[lang].noStories}</div>
          ) : (
            <>
              <div className="mt-6 grid gap-8 lg:grid-cols-[1.4fr_1fr]">
                <a href={"/story/"+encodeURIComponent(lead.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(lead.id); }} className="block no-underline group cursor-pointer">
                  {lead.img && <div className="mb-4"><Thumb src={lead.img} topic={lead.topic} title={lead.headline} eager ratio="16 / 9" t={t} lang={lang} /></div>}
                  <h2 className={`headline text-[26px] sm:text-[32px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:lang==="hi"?1.2:1.1,letterSpacing:lang==="hi"?0:"-0.016em",textWrap:"balance"}}>{lead.headline}</h2>
                  {lead.lead && <p className={`mt-3 text-[15px] ${t.ts} ${readCls(lang)} lc-3`} style={{lineHeight:lang==="hi"?1.8:1.6}}>{lead.lead}</p>}
                  <div className="mt-3 w-40"><BiasPill counts={lead.counts||{left:0,center:0,right:0}} t={t} lang={lang} h={9} /></div>
                </a>
                {section.length>0 && (
                  <div className="space-y-5 lg:border-l lg:pl-8" style={{borderColor:t.line}}>
                    {section.map((s,i)=>(
                      <div key={s.id} className={i<section.length-1?"pb-5 border-b":""} style={{borderColor:t.line}}><SectionCard story={s} t={t} lang={lang} onOpen={open} /></div>
                    ))}
                  </div>
                )}
              </div>
              {rest.length>0 && (
                <div className="mt-10 pt-6" style={{borderTop:`1px solid ${t.ink}`}}>
                  <div style={{columnGap:"2.25rem",columnRule:`1px solid ${t.line}`}} className="[column-count:1] sm:[column-count:2] lg:[column-count:3]">
                    {rest.map((s,i)=><BriefRow key={s.id} story={s} t={t} lang={lang} onOpen={open} first={i===0} />)}
                  </div>
                </div>
              )}
              {more>0 && (
                <div className="mt-7 flex justify-center">
                  <button disabled={loadingMore} onClick={()=>{ setVisible(v=>v+PAGE); onMore&&onMore(); }} className={`border px-5 py-2.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{loadingMore?tx(lang,"Loading…","लोड हो रहा है…"):<>{ui("showMore",lang)} ({more})</>}</button>
                </div>
              )}
            </>
          )}
          <div className="mt-10"><AdSlot t={t} lang={lang} h={90} format="horizontal" /></div>
        </div>
      );
    }
    // Editorial sections hub (the 13-section taxonomy from section_rank.py) - this is what the
    // "Sections" nav item now lands on, replacing the old raw-topic grid TopicsHub used to show
    // here. Same layout/visual language as TopicsHub (lead grid + dense list) on purpose - only
    // the data source and lead-story preview changed: the preview is the section's actual ranked
    // lead (from section_rank.py), not just "most recent story in this bucket". The raw /topic/
    // pages (TopicPage, above) are completely untouched and still reachable at their own URLs.
    function SectionsHub({ sections, cardById, t, lang, goSection, go }) {
      // All sections get the same treatment (previously the first 4 were large, the rest a
      // small text list that was easy to miss). Counts are intentionally not shown.
      const lead=sections, rest=[];
      // Regression fix: this hub replaced the raw-topic list as the "Sections" nav
      // destination, which quietly made /topic/<name> (and its Follow Topic button)
      // unreachable except from a story's own topic eyebrow link. Restored here as an
      // explicit, always-visible secondary link to /all-topics (the same TopicsHub
      // component, untouched, just no longer the primary nav destination) rather than
      // inventing a new follow affordance on the editorial sections themselves.
      const allTopicsLink = (
        <div className="mt-10 pt-6 text-center" style={{borderTop:`1px solid ${t.line}`}}>
          <a href="/all-topics" onClick={e=>{ e.preventDefault(); go&&go("all-topics"); }} className={`eyebrow ${t.ts} hover:${t.tp} ${isHi(lang)}`} style={{letterSpacing:lang==="hi"?0:".1em"}}>
            {lang==="hi"?"कच्चे विषय के अनुसार ब्राउज़ करें और फ़ॉलो करें →":"Browse & follow by raw topic →"}
          </a>
        </div>
      );
      if(!sections.length){
        // sections.json missing (older export, or API mode without it yet) - never a blank
        // page; the nav item and URL still work, just with nothing to list.
        return <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{ui("sections",lang)}</h1>
          <div className={`mt-10 py-16 text-center ${t.tf} ${isHi(lang)}`}>{STR[lang].noStories}</div>
          {allTopicsLink}
        </div>;
      }
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{ui("sections",lang)}</h1>
          <div className="mt-8 grid gap-x-10 gap-y-8 sm:grid-cols-2" style={{borderBottom:`1px solid ${t.ink}`,paddingBottom:32}}>
            {lead.map(s=>{ const lc=cardById[s.lead_id];
              return (
                <a key={s.key} href={"/section/"+s.slug} onClick={e=>{ e.preventDefault(); goSection(s.slug); }} className="block text-left">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className={`headline text-[24px] sm:text-[28px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.014em"}}>{lang==="hi"?(SECTION_HI[s.key]||s.label):s.label}</span>
                  </div>
                  {lc && <div className={`mt-1.5 text-[13.5px] leading-snug lc-2 ${t.ts} ${readCls(lang)}`}>{lc.headline}</div>}
                </a>
              );
            })}
          </div>
          {rest.length>0 && (
            <div className="mt-8 columns-2 lg:columns-3" style={{columnGap:"2.25rem"}}>
              {rest.map(s=>(
                <a key={s.key} href={"/section/"+s.slug} onClick={e=>{ e.preventDefault(); goSection(s.slug); }} className={`mb-0 flex w-full items-baseline justify-between gap-2 border-b py-2.5 text-left ${t.border}`} style={{breakInside:"avoid"}}>
                  <span className={`text-[14px] ${t.ts} hover:${t.tp} ${readCls(lang)}`}>{lang==="hi"?(SECTION_HI[s.key]||s.label):s.label}</span>
                </a>
              ))}
            </div>
          )}
          {allTopicsLink}
        </div>
      );
    }
    // Editorial section page (/section/<slug>) - same lead/secondary/brief tiering TopicPage
    // already uses (SectionCard, BriefRow, BiasPill). Two-layer model (regression fix): `ranked`
    // (section_rank.py's top-N, diversified, seniority-ordered list - never re-sorted client-
    // side) drives ONLY the lead + secondary editorial area, exactly as before; `library` is the
    // section's FULL classified pool (uncapped) and is what "Show more" actually paginates
    // through, same completeness TopicPage's own /topic/<name> pages already give readers. The
    // handful of stories already shown in the lead/secondary area are filtered out of the
    // library list so they aren't shown twice.
    function SectionPage({ slug, spec, ranked, library, t, lang, open, go, followingSection, onToggleFollowSection }) {
      const label = spec ? (lang==="hi"?(SECTION_HI[spec.key]||spec.label):spec.label) : slug;
      const [visible,setVisible]=useState(20);
      const PAGE=20;
      const lead=ranked[0], section=ranked.slice(1,5);
      const shownIds=new Set(ranked.slice(0,5).map(c=>c.id));
      const restAll=library.filter(c=>!shownIds.has(c.id));
      const rest=restAll.slice(0,visible);
      const more=restAll.length-visible;
      return (
        <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-10">
          <a href="/topics" onClick={e=>{ e.preventDefault(); go("topics"); }} className={`mb-4 inline-flex items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp}`} style={{letterSpacing:lang==="hi"?0:".1em"}}><ArrowLeft size={14}/> {ui("sections",lang)}</a>
          <div className="flex items-center justify-between gap-3 pb-3" style={{borderBottom:`2px solid ${t.ink}`}}>
            <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{label}</h1>
            <div className="flex shrink-0 items-center gap-3">
              {/* 2026-09-25 section IA: reuses the exact Follow mechanism TopicPage already has
                  (same follows_topic table via toggleFollowTopic) - see onToggleFollowSection at
                  its call site for the "section:" key prefix that keeps the two kinds apart. */}
              {authOn() && onToggleFollowSection && <FollowButton on={!!followingSection} onToggle={onToggleFollowSection}
                labelOn={lang==="hi"?"फ़ॉलो हो रहा है":"Following"} labelOff={lang==="hi"?"+ फ़ॉलो सेक्शन":"+ Follow section"} t={t} lang={lang} />}
            </div>
          </div>
          {!ranked.length ? (
            <div className={`py-24 text-center ${t.tf} ${isHi(lang)}`}>{STR[lang].noStories}</div>
          ) : (
            <>
              <div className="mt-6 grid gap-8 lg:grid-cols-[1.4fr_1fr]">
                <a href={"/story/"+encodeURIComponent(lead.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(lead.id); }} className="block no-underline group cursor-pointer">
                  {lead.img && <div className="mb-4"><Thumb src={lead.img} topic={lead.topic} title={lead.headline} ratio="16 / 9" t={t} lang={lang} /></div>}
                  <h2 className={`headline text-[26px] sm:text-[32px] ${t.tp} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:lang==="hi"?1.2:1.1,letterSpacing:lang==="hi"?0:"-0.016em",textWrap:"balance"}}>{lead.headline}</h2>
                  {lead.lead && <p className={`mt-3 text-[15px] ${t.ts} ${readCls(lang)} lc-3`} style={{lineHeight:lang==="hi"?1.8:1.6}}>{lead.lead}</p>}
                  <div className="mt-3 w-40"><BiasPill counts={lead.counts||{left:0,center:0,right:0}} t={t} lang={lang} h={9} /></div>
                </a>
                {section.length>0 && (
                  <div className="space-y-5 lg:border-l lg:pl-8" style={{borderColor:t.line}}>
                    {section.map((s,i)=>(
                      <div key={s.id} className={i<section.length-1?"pb-5 border-b":""} style={{borderColor:t.line}}><SectionCard story={s} t={t} lang={lang} onOpen={open} /></div>
                    ))}
                  </div>
                )}
              </div>
              {rest.length>0 && (
                <div className="mt-10 pt-6" style={{borderTop:`1px solid ${t.ink}`}}>
                  <div style={{columnGap:"2.25rem",columnRule:`1px solid ${t.line}`}} className="[column-count:1] sm:[column-count:2] lg:[column-count:3]">
                    {rest.map((s,i)=><BriefRow key={s.id} story={s} t={t} lang={lang} onOpen={open} first={i===0} />)}
                  </div>
                </div>
              )}
              {more>0 && (
                <div className="mt-7 flex justify-center">
                  <button onClick={()=>setVisible(v=>v+PAGE)} className={`border px-5 py-2.5 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{ui("showMore",lang)} ({more})</button>
                </div>
              )}
            </>
          )}
          <div className="mt-10"><AdSlot t={t} lang={lang} h={90} format="horizontal" /></div>
        </div>
      );
    }
    // 6.3B.9 — the 3 editorial tonality axes as a quiet annotation, not a slider/meter/gauge:
    // one hairline per axis with a single ink tick at the real position, poles labelled in
    // small mono type. No rounded track, no floating dot, no drop-shadow, no per-axis colour
    // fill - reads like a small printed scale attached to the entry, not a UI control. Purely
    // a display of the per-publisher `axes` set by editors; does not touch or feed the bias bar.
    function AxisAnnotation({ axes, t, lang }) {
      if(!axes) return null;
      const present=AXES.filter(ax=>axes[ax.key]!=null);
      if(!present.length) return null;
      return (
        <div className="mt-2 space-y-2">
          {present.map(ax=>{
            const v=Math.max(0,Math.min(100,axes[ax.key]));
            const L=ax[lang]||ax.en;
            return (
              <div key={ax.key}>
                <div className={`mono text-[9px] font-semibold uppercase ${t.ts} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".05em"}}>{L.name}</div>
                <div className="mt-1 flex items-center gap-2">
                  <span className={`w-16 shrink-0 text-right mono text-[9px] ${t.tf} ${lang==="hi"?"deva":""}`}>{L.lo}</span>
                  <span className="relative flex-1" style={{height:1,background:t.line}}>
                    <span className="absolute" style={{left:`${v}%`,top:-3,width:1,height:7,background:t.ink}} title={`${L.name}: ${v}/100`}/>
                  </span>
                  <span className={`w-16 shrink-0 mono text-[9px] ${t.tf} ${lang==="hi"?"deva":""}`}>{L.hi}</span>
                </div>
              </div>
            );
          })}
        </div>
      );
    }
    // 6.3B.9 — a registry entry, not a card: no border/box around the whole thing, just a
    // hairline below (added by the caller, which also groups entries by lean). Wide zone (name,
    // rationale, ownership, six-signal rubric) carries the weight; narrow zone (confidence,
    // contested, axes, region) stays quiet. The lean badge is dropped here on purpose - within
    // a lean-grouped section it would just repeat the section heading; it only reappears for a
    // source `side` couldn't resolve to left/centre/right, where it's the only place that fact
    // is stated at all.
    function SourceRow({ s, t, lang, go }) {
      const side=["left","center","right"].includes(s.lean)?s.lean:null;
      const conf = s.confidence ? confName(s.confidence,lang) : "";
      return (
        <div className="grid gap-x-6 gap-y-3 py-5 border-b sm:grid-cols-[1fr_240px]" style={{borderColor:t.line}}>
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-2">
              {go?<a href={"/source/"+encodeURIComponent(s.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); go("source/"+encodeURIComponent(s.id)); }} className={`text-[17px] font-bold underline-offset-4 hover:underline ${t.tp} serif`}>{s.name}</a>:<span className={`text-[17px] font-bold ${t.tp} serif`}>{s.name}</span>}
              <span className={`mono text-[9px] uppercase ${t.tf}`}>{(s.language||"en").toUpperCase()}</span>
              {s.region && <span className={`mono text-[9px] uppercase ${t.tf}`}>· {s.region}</span>}
              {!side && <span className={`mono text-[9px] font-bold uppercase ${t.chip} ${t.tf}`} style={{padding:"2px 6px"}}>{s.label||"-"}</span>}
              {s.website && <a href={s.website} target="_blank" rel="nofollow noopener noreferrer" className={`text-[11px] font-semibold ${t.blind} hover:underline`}>{(s.website||"").replace(/^https?:\/\//,"").replace(/\/$/,"")}</a>}
            </div>
            {(s.ownership||s.rationale) && (
              <div className={`mt-1.5 text-[13px] leading-[1.55] ${t.ts} ${readCls(lang)}`}>
                {s.rationale && <span>{s.rationale}</span>}
                {s.ownership && <span className={`block mt-1 text-[11.5px] ${t.tf} ${readCls(lang)}`}><span className={`font-semibold ${t.ts}`}>{STR[lang].ownership}:</span> {s.ownership}</span>}
              </div>
            )}
            <SignalChips subscores={s.subscores} t={t} lang={lang} />
          </div>
          <div className="space-y-1.5 sm:text-right">
            <div className="flex flex-wrap items-center gap-2 sm:justify-end">
              {conf && <span className={`text-[10px] font-medium ${t.tf} ${isHi(lang)}`}>{conf}</span>}
              {s.contested && <span className={`mono text-[9px] font-bold uppercase ${t.blind} ${t.blindSoft} ${lang==="hi"?"deva":""}`} style={{border:"1px solid #E0CBB9",padding:"2px 6px"}}>{STR[lang].contested}</span>}
            </div>
            <AxisAnnotation axes={s.axes} t={t} lang={lang} />
          </div>
        </div>
      );
    }
    // The six-signal rubric scores per outlet (-2..+2), shown as small chips. Only non-zero
    // signals are chipped (they're what pushed the lean); sign colours by side, magnitude by number.
    const SIG_LABELS={ editorial:{en:"Stance",hi:"रुख"}, framing:{en:"Framing",hi:"फ़्रेमिंग"}, selection:{en:"Selection",hi:"चयन"},
      sourcing:{en:"Sourcing",hi:"स्रोत"}, ownership:{en:"Ownership",hi:"स्वामित्व"}, panel:{en:"Panel",hi:"पैनल"} };
    function SignalChips({ subscores, t, lang }) {
      if(!subscores) return null;
      const order=["editorial","framing","selection","sourcing","ownership","panel"];
      const items=order.filter(k=>typeof subscores[k]==="number" && subscores[k]!==0);
      if(!items.length) return null;
      return (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <span className={`mono text-[9px] font-semibold uppercase ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:".04em"}}>{STR[lang].signals}</span>
          {items.map(k=>{ const v=subscores[k]; const bg=v<0?BIAS.left.soft:BIAS.right.soft; const fg=v<0?"#3A4B54":"#75442E"; const lab=(SIG_LABELS[k]||{})[lang]||(SIG_LABELS[k]||{}).en||k;
            return <span key={k} className="mono text-[10px] font-semibold" style={{backgroundColor:bg,color:fg,padding:"2px 6px"}}>{lab} {v>0?`+${v}`:v}</span>;
          })}
        </div>
      );
    }
    // 6.3B.9 — a reference desk, not a filtered card grid: grouped by lean (the same L/C/R
    // vocabulary as the bias pill and Coverage Gaps' columns, so the registry reads as the same
    // publication rather than a fourth grouping scheme), each source a hairline row via
    // SourceRow. The old "All/Left/Centre/Right" chip filter is replaced by a text jump line -
    // with 124 sources across 3 uneven groups (the Centre group alone runs to ~90), a reader
    // still needs a way in, but it's three underlined labels, not a button cluster. Every
    // group actually present in the data gets its own section; a lean with zero sources simply
    // doesn't render (there is no "unrated" bucket in this dataset - every real source here has
    // a resolved lean - so region is shown as inline metadata per entry instead of a 4th section).
    function SourcesPage({ t, lang, sources, go }) {
      const [q,setQ]=useState(""), [language,setLanguage]=useState("all");
      const list=(sources||[]).filter(s=>(language==="all"||(s.language||"en")===language)&&(!q.trim()||searchNorm(s.name+" "+(s.owner||"")+" "+(s.ownership||"")).includes(searchNorm(q).trim())));
      const groups=["left","center","right"].map(k=>({k, items:list.filter(s=>s.lean===k)})).filter(g=>g.items.length>0);
      const jump=(k)=>{ const el=document.getElementById("src-"+k); if(el) el.scrollIntoView({behavior:"smooth",block:"start"}); };
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <div className="pb-3.5" style={{borderBottom:`2px solid ${t.ink}`}}>
            <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{lang==="hi"?"रेटिंग रजिस्ट्री":"Ratings registry"}</div>
            <h1 className={`headline mt-2.5 text-[30px] sm:text-[34px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.02em"}}>{STR[lang].srcTitle}</h1>
          </div>
          <p className={`mt-3 max-w-[74ch] text-[13.5px] leading-[1.55] ${t.ts} ${readCls(lang)}`}>{STR[lang].srcDisclaimer}</p>
          {/* Phase 34 (PD-5): the smallest inline gloss for "Signals" and the per-source axis
              scales below, reusing Method's own wording rather than inventing new methodology.
              Text, not a legend widget - visually subordinate to the catalogue, same paragraph
              and link styling used elsewhere on this page. */}
          <p className={`mt-2 max-w-[74ch] text-[12.5px] leading-[1.55] ${t.tf} ${readCls(lang)}`}>{STR[lang].srcSignalsIntro} {go && <button onClick={()=>go("about")} className={`font-semibold underline underline-offset-2 ${t.ts} hover:${t.tp}`}>{STR[lang].navMethod}</button>}</p>
          <div className="mt-5 grid grid-cols-2 gap-3 sm:max-w-[520px]">
            <label className={`flex flex-col gap-1 text-[11px] font-medium ${t.tf} ${isHi(lang)}`}>{tx(lang,"Publication or owner","प्रकाशन या स्वामी")}<input value={q} onChange={e=>setQ(e.target.value)} className={`w-full border px-2 text-[14px] ${t.surface} ${t.border} ${t.tp}`} style={{minHeight:40}} /></label>
            <Select t={t} lang={lang} label={tx(lang,"Language","भाषा")} value={language} onChange={setLanguage} options={[["all",tx(lang,"All","सभी")],["en",tx(lang,"English","अंग्रेज़ी")],["hi",tx(lang,"Hindi","हिंदी")]]} />
          </div>
          {groups.length===0 ? (
            <div className={`py-24 text-center ${t.ts} ${isHi(lang)}`}>{ui("noOutlets",lang)}</div>
          ) : (
            <>
              {groups.length>1 && (
                <div className={`mt-5 flex flex-wrap gap-x-5 gap-y-1.5 mono text-[11px] uppercase ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>
                  {groups.map(g=>(
                    <button key={g.k} onClick={()=>jump(g.k)} className={`hover:underline`} style={{color:BIAS[g.k].ink}}>{lbl(g.k,lang)} <span className={t.tf}>({g.items.length})</span></button>
                  ))}
                </div>
              )}
              {groups.map(g=>(
                <div key={g.k} id={"src-"+g.k} className="mt-9">
                  <div className="flex items-baseline justify-between gap-3 pb-2" style={{borderBottom:`1px solid ${t.ink}`}}>
                    <h2 className={`headline text-[21px] sm:text-[23px] ${readCls(lang)}`} style={{color:BIAS[g.k].ink}}>{lbl(g.k,lang)}</h2>
                    <span className={`mono text-[11px] ${t.tf}`}>{g.items.length}</span>
                  </div>
                  <div>{g.items.map(s=><SourceRow key={s.id||s.name} s={s} t={t} lang={lang} go={go}/>)}</div>
                </div>
              ))}
              <p className={`mt-8 text-[11.5px] leading-relaxed ${t.tf} ${isHi(lang)}`}>{STR[lang].aiNote}</p>
            </>
          )}
          <div className="mt-8"><AdSlot t={t} lang={lang} h={90} format="horizontal" /></div>
        </div>
      );
    }
    function AboutPage({ t, lang, agg, go }) {
      const Row=({h,children})=>(<div className={`border-b py-6 ${t.border}`}><h2 className={`headline text-[20px] ${t.tp} ${readCls(lang)} mb-2`}>{h}</h2><div className={`text-[15px] leading-[1.62] ${t.ts} ${readCls(lang)}`}>{children}</div></div>);
      const a=agg||{};
      const gapText=(STR[lang].m_gap||"").replace("{total}",a.total).replace("{rh}",a.right_heavier).replace("{lh}",a.left_heavier).replace("{lo}",a.left_outlets).replace("{ro}",a.right_outlets);
      const heroH1=lang==="hi"?"समाचार, संदर्भ के साथ — और उसके पीछे का अंकगणित":"News, with context — and the arithmetic behind it";
      const bullets=M_READ[lang]||M_READ.en; const bulletColors=[BIAS.left.color,BIAS.center.color,BIAS.right.color];
      return (
        <PageWrap>
          <div className="mx-auto max-w-[1180px]">
            {/* header */}
            <div className="pb-3.5" style={{borderBottom:`2px solid ${t.ink}`}}>
              <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{STR[lang].methodTitle}</div>
              <h1 className={`headline mt-3 text-[30px] sm:text-[38px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.022em",maxWidth:"22ch",textWrap:"balance"}}>{heroH1}</h1>
            </div>
            {/* 1.7fr / 1fr */}
            <div className="mt-6 grid lg:grid-cols-[1.7fr_1fr]">
              <div className="lg:border-r lg:pr-8" style={{borderColor:t.line}}>
                <p className={`text-[17px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.62,maxWidth:"62ch"}}>{STR[lang].m_does}</p>
                <div className={`mt-6 ${t.surface} p-5`} style={{border:`1px solid ${t.line}`,borderLeft:`3px solid ${t.ink}`}}>
                  <div className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{STR[lang].m_ruleH}</div>
                  <p className={`mt-2.5 text-[15px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.6}}>{STR[lang].m_rule}</p>
                </div>
                <div className={`mt-7 eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{STR[lang].m_aiH}</div>
                <p className={`mt-2.5 text-[15px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.62,maxWidth:"62ch"}}>{STR[lang].m_ai}</p>
                <div className={`mt-7 eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{STR[lang].m_rateH}</div>
                <p className={`mt-2.5 mb-3 text-[14px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.55}}>{STR[lang].m_rateLede}</p>
                {/* 6.3B.9: a typographic methodology list, not a bordered stat-tile grid - these
                    are rubric weights (how much each signal counts toward a rating), not a
                    coverage/bias percentage, so the real numbers stay; only the dashboard-tile
                    presentation goes, replaced by a plain dot-leader list. */}
                <div>
                  {SIGNALS.map((sig,i)=>(
                    <div key={i} className="flex items-baseline gap-2 py-1.5">
                      <span className={`text-[13.5px] ${t.ts} ${readCls(lang)}`}>{sig[lang]||sig.en}</span>
                      <span className="flex-1" style={{borderBottom:`1px dotted ${t.line}`,marginBottom:4}}/>
                      <span className={`mono text-[12px] font-semibold ${t.blind}`}>{sig.w}%</span>
                    </div>
                  ))}
                </div>
                <p className={`mt-3 text-[12px] ${t.tf} ${isHi(lang)}`}>{STR[lang].m_rateFoot}</p>
              </div>
              {/* rail */}
              <div className="mt-6 lg:mt-0 lg:pl-8 space-y-6">
                <div>
                  <div className={`eyebrow mb-3 ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{STR[lang].m_readH}</div>
                  <ul className="space-y-3">{bullets.map((b,i)=>(
                    <li key={i} className={`relative pl-5 text-[13.5px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.55}}><span style={{position:"absolute",left:2,top:8,width:6,height:6,background:bulletColors[i]||t.ink}}/>{b}</li>
                  ))}</ul>
                </div>
                <div style={{border:`1px solid #E0CBB9`}} className={`${t.blindSoft} p-4`}>
                  <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{STR[lang].m_appealH}</div>
                  <p className={`mt-2 text-[13.5px] ${t.blind} ${readCls(lang)}`} style={{lineHeight:1.55}}>{STR[lang].m_appeal}</p>
                  <button onClick={()=>go&&go("contact")} className={`mt-3 text-[10px] font-semibold uppercase ${t.blind} ${lang==="hi"?"deva":""}`} style={{border:"1px solid currentColor",padding:"8px 13px",letterSpacing:lang==="hi"?0:".05em"}}>{lang==="hi"?"सुधार भेजें":"File a correction"}</button>
                </div>
                <p className={`text-[11.5px] ${t.tf} ${isHi(lang)}`} style={{lineHeight:1.5}}>{STR[lang].footIndependence}</p>
              </div>
            </div>
            {/* deeper method rows (kept for completeness) */}
            <div className="mt-8 max-w-3xl">
              <Row h={STR[lang].m_orderH}>{STR[lang].m_order}</Row>
              <Row h={STR[lang].m_freshH}>{STR[lang].m_fresh}</Row>
              {a.total!=null && <Row h={STR[lang].m_gapH}>{gapText}</Row>}
              <Row h={STR[lang].m_axisH}>{STR[lang].m_axis}</Row>
              <Row h={STR[lang].m_partiesH}>{STR[lang].m_parties}</Row>
              <Row h={STR[lang].m_provH}>{STR[lang].m_prov}</Row>
            </div>
          </div>
        </PageWrap>
      );
    }
    // Article "Report an issue" -> /contact?report=1&article_id=<id>&article_title=<headline>
    // (StoryPage's report link, below). article_id is the ONLY value ever trusted for
    // anything beyond inert display: article_url is ALWAYS self-constructed from it
    // (window.location.origin + "/story/" + encodeURIComponent(id)), never read from the
    // URL/user input, so a report link can never submit an arbitrary external URL as
    // article_url. article_title is decoded (URLSearchParams already handles malformed
    // percent-encoding without throwing) and rendered through ordinary JSX text
    // interpolation only, which React escapes regardless of content - it is never used
    // to build a URL, never used as HTML. A missing/invalid article_id degrades this
    // straight back to the exact, unmodified normal contact form - report=1 alone is
    // never sufficient to enter report mode.
    function _parseReportIntent(qs) {
      const id = (qs.get("article_id") || "").trim();
      if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) return null;
      let title = (qs.get("article_title") || "").trim();
      if (title.length > 300) title = title.slice(0, 300);
      return { id, title, url: window.location.origin + "/story/" + encodeURIComponent(id) };
    }

    const ISSUE_TYPES = ["factual", "missing", "wrong_entity", "headline", "source", "translation", "other"];

    function ContactPage({ t, lang, contacts }) {
      // Native Formspree POST (see onSubmit()'s comment below for why): a real browser
      // navigation away and back, via Formspree's own "_next" redirect, so "sent=1"
      // showing up here on load IS the success signal - read it once, then scrub it from
      // the URL (same history.replaceState idiom authSessionFromUrl already uses above)
      // so a later refresh of /contact doesn't keep re-showing the thank-you state.
      const _qs0 = new URLSearchParams(window.location.search || "");
      const [status,setStatus]=useState(()=>(_qs0.get("sent")==="1")?"ok":"idle");
      // report=1 survives the Formspree "_next" round-trip (added to it below) purely to
      // pick the right success message; article_id does NOT survive it (nor should it -
      // the report was already submitted), so reportArticle alone gates the FORM, while
      // reportFlow alone gates which success sentence is shown.
      const [reportFlow]=useState(()=>_qs0.get("report")==="1");
      const [reportArticle]=useState(()=>_parseReportIntent(_qs0));
      const isReportMode = reportFlow && !!reportArticle;
      const [issueType,setIssueType]=useState(()=>ISSUE_TYPES.includes(_qs0.get("issue"))?_qs0.get("issue"):ISSUE_TYPES[0]);
      useEffect(()=>{ if(window.location.search.indexOf("sent=1")>-1) history.replaceState(null,"",window.location.pathname); },[]);
      // Arriving from a clicked ad box pre-selects "Advertise"; the flag is one-shot.
      const [topic,setTopic]=useState(()=>{ if(_adIntent){ _adIntent=false; return "advertise"; } return "rating"; });
      const L = lang==="hi" ? {
        title:"संपर्क करें", lede:"सवाल, सुधार या शिकायत? हमें लिखें, हम हर संदेश पढ़ते हैं।",
        name:"आपका नाम (वैकल्पिक)", email:"ईमेल", topicL:"विषय",
        msg:"आपका संदेश", send:"डेस्क को भेजें", sending:"भेजा जा रहा है…",
        ok:"धन्यवाद, आपका संदेश मिल गया। हम जल्द जवाब देंगे।",
        err:"संदेश नहीं भेजा जा सका। कृपया दोबारा प्रयास करें।",
        chips:{rating:"रेटिंग सुधार", outlet:"नया आउटलेट सुझाएँ", advertise:"विज्ञापन दें", general:"सामान्य"},
        ph:{rating:"आउटलेट, जिस रेटिंग से असहमत हैं, और 2-3 उदाहरण हेडलाइन बताएँ…", outlet:"आउटलेट का नाम, वेबसाइट, भाषा और वह किस ओर झुका लगता है…", advertise:"आपकी कंपनी/उत्पाद, बजट का अंदाज़ा और आप किस तरह का विज्ञापन चाहते हैं…", general:"आपका संदेश…"},
        railH:"रेटिंग पर असहमति?", rail:"हमें आउटलेट, जिस रेटिंग से आप असहमत हैं, और 2-3 उदाहरण हेडलाइन/लेख बताएँ। हम उसे छह-संकेत रूब्रिक के विरुद्ध फिर से देखेंगे।",
        indep:"पक्ष एक स्वतंत्र परियोजना है और किसी दिखाए गए आउटलेट से संबद्ध नहीं है।",
        reportEyebrow:"समस्या रिपोर्ट", reportTitle:"समस्या की सूचना दें", reportArticleL:"लेख",
        reportTypeL:"आपको किस तरह की समस्या मिली?", reportDescL:"समस्या का विवरण दें",
        reportDescPh:"समस्या क्या है, और आपने इसे कहाँ देखा…", reportEmailL:"आपका ईमेल (वैकल्पिक)",
        reportSend:"रिपोर्ट भेजें", reportOk:"धन्यवाद — आपकी रिपोर्ट सबमिट हो गई है।",
        issueTypes:{factual:"तथ्यात्मक त्रुटि", missing:"जानकारी छूट रही है", wrong_entity:"ग़लत व्यक्ति / संगठन",
          headline:"हेडलाइन की समस्या", source:"स्रोत की समस्या", translation:"अनुवाद की समस्या", other:"अन्य"},
      } : {
        title:"Contact", lede:"A question, a correction, or a complaint? Write to us, we read every message.",
        name:"Your name (optional)", email:"Email", topicL:"Topic",
        msg:"Your message", send:"Send to the desk", sending:"Sending…",
        ok:"Thank you, your message reached us. We'll reply soon.",
        err:"Could not send your message. Please try again.",
        chips:{rating:"Rating correction", outlet:"Suggest an outlet", advertise:"Advertise with Paksh", general:"General"},
        ph:{rating:"Name the outlet, the rating you dispute, and 2-3 example headlines…", outlet:"Outlet name, website, language, and where it seems to lean…", advertise:"Your company/product, rough budget, and the kind of placement you want…", general:"Your message…"},
        railH:"Disputing a rating?", rail:"Tell us the outlet, the rating you dispute, and 2-3 example headlines or articles. We'll re-review it against the six-signal rubric.",
        indep:"Paksh is an independent project and is not affiliated with any outlet shown.",
        reportEyebrow:"Issue report", reportTitle:"Report an issue", reportArticleL:"Article",
        reportTypeL:"What type of issue did you find?", reportDescL:"Describe the issue",
        reportDescPh:"What's wrong, and where did you see it…", reportEmailL:"Your email (optional)",
        reportSend:"Send report", reportOk:"Thanks — your report has been submitted.",
        issueTypes:{factual:"Factual error", missing:"Missing information", wrong_entity:"Wrong person / organisation",
          headline:"Headline problem", source:"Source problem", translation:"Translation problem", other:"Other"},
      };
      // Formspree's NATIVE HTML POST (real <form method="POST" action="..."> submission,
      // not fetch/AJAX): a plain browser navigation is not subject to CORS at all, so it
      // can never fail the way an AJAX POST can if Formspree's dashboard-side origin/
      // domain settings for this form ever go stale - one whole failure class removed by
      // construction, not handled after the fact. Formspree then redirects the browser
      // back to "_next" (below) on success; this component's own status/useEffect above
      // is what turns that redirect into the same inline "thank you" state this page
      // always showed, without any JS being on the critical path for delivery itself.
      // onSubmit does NOT preventDefault - the browser's own required/type=email
      // validation still runs first and blocks an invalid submission before this ever
      // fires, exactly as before; once it does fire the form is already about to be
      // sent, so disabling the button here can't itself cause a double-submit.
      function onSubmit(){ setStatus("sending"); }
      // 6.3B.10: underline inputs (border-b, no fill, no radius) instead of rounded bordered
      // boxes - correspondence stationery, not an admin console. The submit button drops the
      // rounded-full pill for the same plain bordered button used everywhere else on Paksh. The
      // rail keeps exactly one accent (the existing clay-left-border "disputing a rating"
      // callout, already an established Paksh pattern) but the page itself is no longer wrapped
      // in bordered panels - a hairline divides the form column from the rail instead.
      const inp=`w-full border-b bg-transparent px-0.5 py-2 text-[14.5px] outline-none transition-colors ${t.border} focus:border-[#15140F] ${t.tp} ${isHi(lang)}`;
      const lbl=`mb-1.5 block text-[12.5px] font-semibold ${t.ts} ${isHi(lang)}`;
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <div className="pb-3.5" style={{borderBottom:`2px solid ${t.ink}`}}>
            <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{isReportMode?L.reportEyebrow:(lang==="hi"?"संपर्क व सुधार":"Contact & corrections")}</div>
            <h1 className={`headline mt-2.5 text-[30px] sm:text-[34px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.02em"}}>{isReportMode?L.reportTitle:(lang==="hi"?"डेस्क को लिखें":"Write to the desk")}</h1>
          </div>
          <div className="mt-7 grid lg:grid-cols-[1.4fr_1fr]">
          <div className="lg:border-r lg:pr-8" style={{borderColor:t.line}}>
            {status==="ok" ? (
              <p className={`text-[15px] font-medium ${t.tp} ${isHi(lang)}`}>{reportFlow?L.reportOk:L.ok}</p>
            ) : (
              <form method="POST" action={FORMSPREE_ENDPOINT} onSubmit={onSubmit} className="space-y-5">
                <input type="text" name="_gotcha" style={{display:"none"}} tabIndex="-1" autoComplete="off" />
                <input type="hidden" name="_subject" value={isReportMode?"Paksh article issue report":"New Paksh contact message"} />
                <input type="hidden" name="_next" value={window.location.origin+"/contact?sent=1"+(isReportMode?"&report=1":"")} />
                {isReportMode ? (
                  <>
                    {/* article_id/article_url are never taken from anything the user can edit -
                        article_id came from _parseReportIntent's strict allowlist regex, and
                        article_url is built from it, not from the URL, above. article_title is
                        plain, React-escaped display text, submitted verbatim as a hidden field
                        purely for the desk's own reference (never re-parsed as a URL/markup). */}
                    <input type="hidden" name="article_id" value={reportArticle.id} />
                    <input type="hidden" name="article_title" value={reportArticle.title} />
                    <input type="hidden" name="article_url" value={reportArticle.url} />
                    <input type="hidden" name="issue_type" value={L.issueTypes[issueType]} />
                    <div>
                      <label className={lbl}>{L.reportArticleL}</label>
                      <p className={`text-[15px] font-medium ${t.tp} ${readCls(lang)}`} style={{lineHeight:1.4}}>
                        {reportArticle.title || (lang==="hi"?"(शीर्षक उपलब्ध नहीं)":"(title unavailable)")}
                      </p>
                    </div>
                    <div>
                      <label className={lbl}>{L.reportTypeL}</label>
                      <div className="flex flex-wrap gap-2">
                        {ISSUE_TYPES.map(k=>(
                          <button key={k} type="button" onClick={()=>setIssueType(k)} className={`border px-3.5 py-1.5 eyebrow ${issueType===k?`${t.cta} ${t.ctaT} border-transparent`:`${t.ts} ${t.border} hover:${t.tp}`} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.issueTypes[k]}</button>
                        ))}
                      </div>
                    </div>
                  </>
                ) : (
                  <>
                    <input type="hidden" name="topic" value={L.chips[topic]} />
                    <div className="grid gap-5 sm:grid-cols-2">
                      <div><label className={lbl}>{L.name}</label><input aria-label={L.name} name="name" type="text" className={inp} /></div>
                      <div><label className={lbl}>{L.email}</label><input aria-label={L.email} name="email" type="email" required className={inp} /></div>
                    </div>
                  </>
                )}
                {!isReportMode && (
                  <div><label className={lbl}>{lang==="hi"?"यह किस बारे में है?":"What's this about?"}</label>
                    <div className="flex flex-wrap gap-2">
                      {["rating","outlet","advertise","general"].map(k=>(
                        <button key={k} type="button" onClick={()=>setTopic(k)} className={`border px-3.5 py-1.5 eyebrow ${topic===k?`${t.cta} ${t.ctaT} border-transparent`:`${t.ts} ${t.border} hover:${t.tp}`} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.chips[k]}</button>
                      ))}
                    </div>
                  </div>
                )}
                <div><label className={lbl}>{isReportMode?L.reportDescL:L.msg}</label><textarea aria-label={isReportMode?L.reportDescL:L.msg} name="message" required rows="6" placeholder={isReportMode?L.reportDescPh:L.ph[topic]} className={inp} /></div>
                {isReportMode && (
                  <div><label className={lbl}>{L.reportEmailL}</label><input aria-label={L.reportEmailL} name="email" type="email" className={inp} /></div>
                )}
                <button type="submit" disabled={status==="sending"} className={`border px-5 py-2.5 text-[12px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} disabled:opacity-60 ${isHi(lang)}`}>{status==="sending"?L.sending:(isReportMode?L.reportSend:L.send)}</button>
                <div className={`text-[11px] ${t.tf} ${isHi(lang)}`}>{lang==="hi"?"Formspree द्वारा वितरित · हम असली इनबॉक्स से जवाब देते हैं।":"Delivered by Formspree · we reply from a real inbox, usually within a few days."}</div>
              </form>
            )}
          </div>
          <aside className="mt-7 lg:mt-0 lg:pl-8 space-y-6">
            <div className="pl-3" style={{borderLeft:"2px solid #75442E"}}>
              <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.railH}</div>
              <p className={`mt-2 text-[13.5px] leading-[1.6] ${t.ts} ${readCls(lang)}`}>{L.rail}</p>
            </div>
            {["corrections","general"].filter(k=>(contacts||{})[k]).map(k=><p key={k} className={`text-[13.5px] ${t.ts} ${isHi(lang)}`}>{k==="corrections"?tx(lang,"Corrections: ","सुधार के लिए: "):tx(lang,"General: ","सामान्य संपर्क: ")}<a href={"mailto:"+contacts[k]} className="underline underline-offset-4">{contacts[k]}</a></p>)}
            <p className={`text-[12px] leading-[1.6] ${t.tf} ${isHi(lang)}`}>{L.indep}</p>
          </aside>
          </div>
        </div>
      );
    }
    // Sponsor slot: renders NOTHING until SPONSOR.name is set (an empty "supported by" looks
    // broken). Drop <SponsorSlot .../> wherever you want the credit to appear once you sign one.
    function SponsorSlot({ t, lang, className }) {
      if (!SPONSOR.name) return null;
      const inner = (
        <span className={`inline-flex flex-wrap items-center justify-center gap-x-2 ${isHi(lang)}`}>
          <span className={`mono text-[10px] uppercase tracking-[0.16em] ${t.tf}`}>{lang==="hi"?"सहयोग":"Supported by"}</span>
          <span className={`text-[13px] font-semibold ${t.tp}`}>{SPONSOR.name}</span>
          {SPONSOR.line && <span className={`text-[12px] ${t.tf}`}>· {SPONSOR.line}</span>}
        </span>
      );
      return (
        <div className={`text-center ${className||""}`}>
          {SPONSOR.url
            ? <a href={SPONSOR.url} target="_blank" rel="nofollow noopener noreferrer" className="inline-block hover:opacity-80">{inner}</a>
            : inner}
        </div>
      );
    }
    function SupportPage({ t, lang, go }) {
      const [copied,setCopied]=useState(false);
      const copyUpi=()=>{ try{ navigator.clipboard.writeText(SUPPORT.upi); setCopied(true); setTimeout(()=>setCopied(false),1600); }catch(e){} };
      const L = lang==="hi" ? {
        title:"पक्ष का सहयोग करें",
        lede:"पक्ष एक स्वतंत्र परियोजना है, कोई पेवॉल नहीं, कोई ट्रैकिंग-आधारित विज्ञापन नहीं। हर खबर को हर पक्ष से दिखाना संसाधन माँगता है। यदि पक्ष आपके काम आता है, तो आपका छोटा-सा सहयोग इसे सबके लिए मुफ़्त और स्वतंत्र रखता है।",
        whyH:"आपका पैसा किसमें जाता है", why:"आउटलेट्स की कवरेज इकट्ठा करने, उन्हें एक ही खबर में समूहित करने, और तटस्थ सारांश तैयार करने की कंप्यूटिंग लागत में, ताकि पक्ष बिना विज्ञापनदाताओं या किसी पक्ष के दबाव के चलता रहे।",
        upiH:"UPI से सहयोग करें", upiPay:"UPI ऐप में खोलें", copy:"UPI ID कॉपी करें", copied:"कॉपी हो गया",
        linkBtn:"पक्ष का सहयोग करें", soonH:"सहयोग विकल्प जल्द ही",
        soon:"हम सुरक्षित भुगतान का तरीक़ा जोड़ रहे हैं। तब तक, हौसला-आफ़ज़ाई या साझेदारी के लिए हमें लिखें।",
        contact:"संपर्क करें →", noStrings:"कोई सदस्यता ज़रूरी नहीं · कोई कंटेंट पेवॉल के पीछे नहीं · जितना चाहें उतना दें।"
      } : {
        title:"Support Paksh",
        lede:"Paksh is an independent project, no paywall, no tracking-based advertising. Showing every story from every side takes real resources. If Paksh is useful to you, a small contribution keeps it free and independent for everyone.",
        whyH:"Where your money goes", why:"Into the computing cost of gathering outlets' coverage, grouping it into one story, and generating the neutral summaries, so Paksh can run without advertisers or any side leaning on it.",
        upiH:"Support via UPI", upiPay:"Open in a UPI app", copy:"Copy UPI ID", copied:"Copied",
        linkBtn:"Support Paksh", soonH:"Support options coming soon",
        soon:"We're setting up a secure way to contribute. Until then, please reach out to cheer us on or discuss a partnership.",
        contact:"Contact us →", noStrings:"No membership required · nothing hidden behind a paywall · give whatever you like."
      };
      // 6.3B.10: no boxed panel around the whole appeal, no rounded-pill CTAs - a hairline
      // separates each section (lede / UPI-or-coming-soon / why it matters), matching the same
      // document rhythm as Sources/About, so a reader's appeal page still reads as the same
      // publication instead of a donation-checkout panel.
      const btn=`inline-flex items-center justify-center border px-5 py-2.5 text-[12px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} ${isHi(lang)}`;
      const btn2=`inline-flex items-center justify-center border px-5 py-2.5 text-[12px] font-semibold uppercase ${t.border} ${t.ts} hover:${t.tp} ${isHi(lang)}`;
      return (
        <div className="mx-auto max-w-[720px] px-4 sm:px-8 py-10">
          <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{lang==="hi"?"सहयोग":"Support"}</div>
          <h1 className={`headline mt-2.5 text-[30px] sm:text-[40px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>
          <p className={`mt-4 text-[16px] leading-[1.62] ${t.ts} ${readCls(lang)}`}>{L.lede}</p>

          {supportReady() ? (
            <div className="mt-8 pt-6" style={{borderTop:`1px solid ${t.ink}`}}>
              {SUPPORT.upi && (
                <div className="mb-5">
                  <div className={`eyebrow mb-2 ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.upiH}</div>
                  <div className="mb-3 flex flex-wrap gap-2">
                    {[99,299,999].map(a=>(
                      <a key={a} href={upiLink(a)} className={`inline-flex items-center justify-center border px-4 py-2 text-[15px] font-semibold ${t.border} ${t.ts} hover:${t.cta} hover:${t.ctaT}`}>₹{a}</a>
                    ))}
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <a href={upiLink()} className={btn}>{L.upiPay}</a>
                    <button onClick={copyUpi} className={btn2}>{copied?L.copied:L.copy}</button>
                    <span className={`mono text-[13px] ${t.ts}`}>{SUPPORT.upi}</span>
                  </div>
                  <p className={`mt-3 text-[12px] ${t.tf} ${isHi(lang)}`}>{lang==="hi"?"एक-बार UPI · कोई खाता या आवर्ती शुल्क नहीं · भुगतान आपके बैंक से होता है, पक्ष इसे संग्रहीत नहीं करता।":"One-time UPI · no account or recurring charge · handled by your bank, never stored by Paksh."}</p>
                </div>
              )}
              {SUPPORT.url && <a href={SUPPORT.url} target="_blank" rel="noopener noreferrer" className={btn}>{L.linkBtn}</a>}
              <p className={`mt-5 text-[12.5px] ${t.tf} ${isHi(lang)}`}>{L.noStrings}</p>
            </div>
          ) : (
            <div className="mt-8 pt-6" style={{borderTop:`1px solid ${t.ink}`}}>
              <div className={`headline text-[18px] ${t.tp} ${readCls(lang)}`}>{L.soonH}</div>
              <p className={`mt-2 text-[14px] leading-[1.6] ${t.ts} ${readCls(lang)}`}>{L.soon}</p>
              <button onClick={()=>go("contact")} className={`mt-4 ${btn2}`}>{L.contact}</button>
            </div>
          )}

          <div className={`mt-8 border-t pt-6 ${t.border}`}>
            <div className={`headline text-[18px] ${t.tp} ${readCls(lang)}`}>{L.whyH}</div>
            <p className={`mt-2 text-[14.5px] leading-[1.62] ${t.ts} ${readCls(lang)}`}>{L.why}</p>
          </div>
        </div>
      );
    }
    function PrivacyPage({ t, lang, consent, setConsent, adsConsent, setAdsConsent, go }) {
      const Row=({h,children})=>(<div className={`border-b py-6 ${t.border}`}><h2 className={`headline text-[20px] ${t.tp} serif mb-2`}>{h}</h2><div className={`text-[15px] leading-[1.62] serif ${t.ts}`}>{children}</div></div>);
      const P = lang==="hi" ? {
        eyebrow:"गोपनीयता", title:"हम क्या इकट्ठा करते हैं, और क्या नहीं",
        lede:"पक्ष बिना निगरानी के पढ़ने के लिए बना है। मुख्य साइट बिना खाते और बिना ट्रैकिंग के चलती है। जो थोड़ा-बहुत हम इकट्ठा करते हैं वह सिर्फ़ साइट चलाने के लिए है, और आपकी अनुमति से आपके रीडिंग लेंस के लिए।",
        c1H:"सेल्फ-होस्टेड फ़ॉन्ट व कोड", c1:"फ़ॉन्ट और ऐप कोड पक्ष के अपने डोमेन से आते हैं, पेज लोड करने के लिए किसी तीसरे-पक्ष CDN से संपर्क नहीं होता।",
        c2H:"विज्ञापन (Google)", c2:"जब तक आप अनुमति न दें, बंद रहता है। अनुमति देने पर Google विज्ञापन दिखाने व नापने के लिए, दूसरी साइटों पर भी, कुकी का उपयोग कर सकता है। आज तक कोई विज्ञापन नेटवर्क कॉन्फ़िगर नहीं है, इसलिए अभी कुछ भी लोड नहीं होता।",
        c3H:"खाता (वैकल्पिक)", c3:"खाता बनाना ज़रूरी नहीं। यदि आप बनाते हैं, तो सिर्फ़ साइन-इन कोड भेजने के लिए आपका ईमेल, और आपकी अनुमति से आपकी 'रीडिंग लेंस' (आप क्या पढ़ते हैं) व 'सहेजी खबरें' रखी जाती हैं। यह निजी है, बेचा नहीं जाता, और यह नहीं बदलता कि आपको कौन-सी खबरें दिखें।",
        adH:"विज्ञापन (Google)", adSub:"बंद, जब तक आप अनुमति न दें",
        anH:"गुमनाम एनालिटिक्स", anSub:"गोपनीयता-सम्मानित गिनती, कोई विज्ञापन-ट्रैकिंग नहीं",
        note1:"आप एनालिटिक्स बंद करके भी हर सुविधा इस्तेमाल कर सकते हैं। बंद करने पर आपकी विज़िट की सारी समग्र माप रुक जाती है।",
        note2:"डेटा के बारे में सवाल?", note2Link:"संपर्क करें"
      } : {
        eyebrow:"Privacy", title:"What we collect, and what we don't",
        lede:"Paksh is built to be read without surveillance. The core site works with no account and no tracking. What little we collect exists only to keep the site running and, if you opt in, to power account features like your Reading Lens.",
        c1H:"Self-hosted fonts & code", c1:"Fonts and app code are served from Paksh's own domain, no third-party CDN is contacted just to load the page, so reading leaks nothing to outside servers.",
        c2H:"Advertising (Google)", c2:"Off unless you allow it. If you do, Google may use cookies to show and measure ads, including across other sites. No ad network is configured today, so nothing loads either way yet.",
        c3H:"Account (optional)", c3:"An account is never required to read Paksh. If you create one, we keep your email (only to send you a sign-in code) and, with your consent, which stories you open (Reading Lens) and any stories you save. It is private to you, never sold, and never used to change which stories you're shown.",
        adH:"Advertising (Google)", adSub:"Off unless you allow it",
        anH:"Anonymous analytics", anSub:"Privacy-respecting counts, no ad tracking",
        note1:"You can switch analytics off and still use every feature. Turning it off stops all aggregate measurement of your visit.",
        note2:"Questions about your data?", note2Link:"Contact us"
      };
      // 6.3B.10: the three explainer blocks (fonts/ads/reading lens) are static information,
      // not controls - a plain hairline-separated list, same document rhythm as the legal Row
      // sections below, instead of three bordered cards. The consent toggle is the one genuine
      // interactive control here, so it keeps a light border - "restrained controls where
      // interaction is genuinely required" - everything else drops the box.
      const explainer=(h,body)=>(<div className="py-3.5 border-b" style={{borderColor:t.line}}><div className={`eyebrow ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".06em"}}>{h}</div><p className={`mt-1.5 text-[13.5px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.55}}>{body}</p></div>);
      return (
        <div className="mx-auto max-w-[1180px] px-4 sm:px-8 py-10">
          <div className="pb-3" style={{borderBottom:`2px solid ${t.ink}`}}>
            <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{P.eyebrow}</div>
            <h1 className={`headline mt-2.5 text-[30px] sm:text-[36px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.02em"}}>{P.title}</h1>
          </div>
          {/* 1.6fr / 1fr explainer */}
          <div className="mt-7 grid lg:grid-cols-[1.6fr_1fr]">
            <div className="lg:border-r lg:pr-8" style={{borderColor:t.line}}>
              <p className={`text-[16px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:1.62,maxWidth:"62ch"}}>{P.lede}</p>
              <div className="mt-5">{explainer(P.c1H,P.c1)}{explainer(P.c2H,P.c2)}{explainer(P.c3H,P.c3)}</div>
            </div>
            <div className="mt-7 lg:mt-0 lg:pl-8 space-y-4">
              {setConsent && (
                <div className={`${t.surface} p-4`} style={{border:`1px solid ${t.line}`}}>
                  <div className="flex items-center justify-between gap-3">
                    <div className="min-w-0"><div className={`text-[13px] font-semibold ${t.tp} ${readCls(lang)}`}>{P.anH}</div><div className={`mt-0.5 text-[10.5px] ${t.tf} ${isHi(lang)}`}>{P.anSub}</div></div>
                    <Toggle on={consent==="granted"} onChange={v=>setConsent(v?"granted":"denied")} label={P.anH} t={t} />
                  </div>
                </div>
              )}
              {setAdsConsent && (
                <div className={`${t.surface} p-4`} style={{border:`1px solid ${t.line}`}}>
                  <div className="flex items-center justify-between gap-3">
                    <div className="min-w-0"><div className={`text-[13px] font-semibold ${t.tp} ${readCls(lang)}`}>{P.adH}</div><div className={`mt-0.5 text-[10.5px] ${t.tf} ${isHi(lang)}`}>{P.adSub}</div></div>
                    <Toggle on={adsConsent==="granted"} onChange={v=>setAdsConsent(v?"granted":"denied")} label={P.adH} t={t} />
                  </div>
                </div>
              )}
              <p className={`text-[12.5px] ${t.tf} ${readCls(lang)}`} style={{lineHeight:1.55}}>{P.note1}</p>
              <p className={`text-[11.5px] ${t.tf} ${isHi(lang)}`} style={{lineHeight:1.5}}>{P.note2} <a href="/contact" onClick={e=>{ e.preventDefault(); go&&go("contact"); }} className={`font-semibold ${t.ts} hover:${t.tp}`}>{P.note2Link}</a>.</p>
            </div>
          </div>
          {/* full legal policy */}
          <div className="mt-10 max-w-3xl">
          <h2 className={`headline text-[20px] ${t.tp} serif`}>Privacy Policy</h2>
          <p className={`mb-1 mt-2 text-[13px] ${t.tf}`}>Last updated: 25 September 2026 · Operated by Redstocks Technology LLP</p>
          {lang==="hi" && <p className={`mb-2 text-[12.5px] deva ${t.tf}`}>पूरी गोपनीयता नीति अंग्रेज़ी में उपलब्ध है।</p>}
          <Row h="Who we are">Paksh (पक्ष) is a media-transparency service that groups how different Indian outlets cover the same news story and shows the spread of that coverage across the political spectrum.</Row>
          <Row h="What we collect">When you use our contact form, we receive the email address and message you choose to send, so that we can reply; that form is processed on our behalf by Formspree. As with most websites, our host (Vercel) keeps standard technical logs (such as IP address and browser type) briefly, for security and reliability. With your consent, we also use Vercel's privacy-first, cookieless Web Analytics to understand, only in aggregate, how the site is used: which stories are read, whether people compare sides, mobile versus desktop, and the like. It does not use cookies, does not identify you, and does not follow you across other websites. If you decline, none of this is collected. If you choose to create a Paksh account, our authentication provider (Supabase) stores your email address, used only to send you a one-time sign-in code — we never ask for or store a password for this. If you then opt into Reading Lens or Saved stories, which stories you've opened or saved are stored against your account. An account is entirely optional; every story on Paksh is readable without one.</Row>
          <Row h="Cookies and tracking">Paksh itself sets no cookies; our analytics (Vercel Web Analytics) is cookieless and stores nothing on your device. Signing in stores your session using your browser's local storage, not a cookie. You choose whether to allow optional analytics in the banner shown on your first visit, and declining is fully respected for the whole session. Optional advertising (Google AdSense) works the same way — off unless you allow it — but no ad network is configured today, so nothing loads regardless of your choice. If that changes, Google may then use cookies to show and measure ads, including across other sites, exactly as your existing choice already allows or blocks.</Row>
          <Row h="How we use information">To respond to your messages; to run the account features you opt into (sending sign-in codes, remembering your Reading Lens and Saved stories); to keep the site secure and reliable; and, from consented, aggregate, non-identifying usage, to understand how readers engage with coverage and improve Paksh. We do not sell your personal information, and we do not build a profile of you or track you across your devices.</Row>
          <Row h="Third parties">We rely on Formspree (processes contact-form messages), Vercel (hosts the site and provides its cookieless Web Analytics), and, only if you create an account, Supabase (stores your account email and, if you opt in, your Reading Lens/Saved data). If we enable advertising in future, Google would also process data under its own policy, and we will update this section before that happens.</Row>
          <Row h="Your choices">You may ask us to access or delete the information you sent through the contact form. If you have a Paksh account, you can sign out at any time in Settings, and can ask us via Contact to delete your account and any Reading Lens/Saved data attached to it.</Row>
          <Row h="Children">Paksh is a general news service and is not directed at children.</Row>
          <Row h="Changes">We may update this policy from time to time; material changes will be reflected by the date shown above.</Row>
          </div>
        </div>
      );
    }
    // 6.3B.8 — an index/archive desk: results read as a plain dated list (FeedRow, already
    // BiasPill-based), not a grid of boxed cards. Every meaningful state is handled explicitly:
    // initial browse (no query), active results, no results. There is no separate loading or
    // error state here - search filters the catalogue already held in memory client-side, so a
    // keystroke never triggers a network request; the one real async gap (the initial catalogue
    // load, before this route can render at all) is covered by PakshApp's route-level PageSkeleton.
    function SearchPage({ t, lang, go, sources, query, setQuery, results, browseCards, searchStatus, open, outletNames, deep, onDeep, older }) {
      const browsing = searchStatus==="browsing";
      // The address bar always matches what is on screen. replaceState: a keystroke is not a history entry.
      useEffect(()=>{
        const q=(query||"").trim();
        const path=q?`/search?q=${encodeURIComponent(q)}`:"/search";
        if(window.location.pathname+window.location.search!==path) window.history.replaceState(null,"",path);
      },[query]);
      const [topic,setTopic]=useState("all"), [span,setSpan]=useState("all"), [pub,setPub]=useState("all"), [region,setRegion]=useState("all"), [sort,setSort]=useState("best"), [shown,setShown]=useState(30);
      useEffect(()=>setShown(30),[query,topic,span,pub,region,sort]);
      const names=outletNames||[];
      const topics=Array.from(new Set(results.map(r=>r.topic).filter(Boolean))).sort();
      const pubs=Array.from(new Set([].concat(...results.slice(0,2000).map(r=>r.outletIdx||[])))).map(i=>[String(i),names[i]]).filter(x=>x[1]).sort((a,b)=>a[1].localeCompare(b[1]));
      let list = browsing ? (browseCards||[]) : results.filter(r=>(topic==="all"||r.topic===topic)&&(region==="all"||r.region===region)&&(span==="all"||hoursOld(r.created_at)<=Number(span)*24)&&(pub==="all"||(r.outletIdx||[]).includes(Number(pub))));
      if(!browsing&&sort==="new") list=list.slice().sort((a,b)=>String(b.created_at||"").localeCompare(String(a.created_at||"")));
      const wanted=searchNorm(query).trim(), outletHits=wanted.length<3?[]:(sources||[]).filter(s=>searchNorm(s.name).includes(wanted)||wanted.includes(searchNorm(s.name))).slice(0,6);
      const filtered=topic!=="all"||span!=="all"||pub!=="all"||region!=="all";
      const clear=()=>{ setTopic("all"); setSpan("all"); setPub("all"); setRegion("all"); };
      const say=(x)=><div className="py-20 text-center"><p role="status" className={`headline text-[19px] ${t.ts} ${readCls(lang)}`}>{x}</p></div>;
      const olderNote=!browsing&&older!=="done"&&deep!=="ready"&&<p role="status" className={`mt-2 text-[12.5px] ${t.tf} ${isHi(lang)}`}>{older==="loading"?tx(lang,"Recent stories shown. Adding older ones…","हाल की खबरें दिखाई जा रही हैं। पुरानी जोड़ी जा रही हैं…"):tx(lang,"Older stories could not be loaded, so these results are incomplete.","पुरानी खबरें लोड नहीं हो सकीं, इसलिए ये नतीजे अधूरे हैं।")}</p>;
      const deepBtn=onDeep&&!browsing&&searchStatus==="ready"&&(deep==="ready"?null:<button onClick={onDeep} disabled={deep==="loading"} className={`text-[13px] font-semibold underline underline-offset-4 ${t.ts} ${isHi(lang)}`} style={{minHeight:40}}>{deep==="loading"?tx(lang,"Loading older summaries…","पुराने सारांश लोड हो रहे हैं…"):deep==="error"?tx(lang,"Older summaries could not be loaded","पुराने सारांश लोड नहीं हो सके"):tx(lang,"Also search inside older summaries (about 5 MB)","पुराने सारांश में भी खोजें (लगभग 5 MB)")}</button>);
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-8">
          {/* On wide screens the masthead field is the search box; a second one here would be a duplicate. */}
          <h1 className={`headline text-[30px] sm:text-[36px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{ui("searchTab",lang)}</h1>
          <div className="mt-4 max-w-xl md:hidden">
            <div className="relative">
              <Search size={17} className={`absolute left-3 top-1/2 -translate-y-1/2 ${t.tf}`} />
              <input autoFocus aria-label={STR[lang].search} value={query||""} onChange={e=>setQuery(e.target.value)} placeholder={STR[lang].search} className={`w-full border py-2.5 pl-10 pr-10 text-[16px] ${t.surface} ${t.border} focus:border-[#15140F] ${t.tp} ${lang==="hi"?"deva":""}`} />
              {query && <button onClick={()=>setQuery("")} aria-label={lang==="hi"?"खोज साफ़ करें":"Clear search"} className={`absolute right-0 top-0 grid h-full place-items-center ${t.tf}`} style={{width:44}}><X size={15}/></button>}
            </div>
          </div>
          {!browsing && searchStatus==="ready" && results.length>0 && (
            <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-5">
              <Select t={t} lang={lang} label={tx(lang,"Order","क्रम")} value={sort} onChange={setSort} options={[["best",tx(lang,"Best match","सबसे सटीक")],["new",tx(lang,"Newest first","नई पहले")]]} />
              <Select t={t} lang={lang} label={tx(lang,"Date","तारीख़")} value={span} onChange={setSpan} options={[["all",tx(lang,"Any time","कभी भी")],["1",tx(lang,"Last 24 hours","पिछले 24 घंटे")],["7",tx(lang,"Last 7 days","पिछले 7 दिन")],["30",tx(lang,"Last 30 days","पिछले 30 दिन")]]} />
              <Select t={t} lang={lang} label={tx(lang,"Topic","विषय")} value={topic} onChange={setTopic} options={[["all",tx(lang,"All topics","सभी विषय")]].concat(topics.map(x=>[x,lang==="hi"?(TOPIC_HI[x]||x):x]))} />
              <Select t={t} lang={lang} label={tx(lang,"Region","क्षेत्र")} value={region} onChange={setRegion} options={[["all",tx(lang,"India and world","भारत और विश्व")],["India",tx(lang,"India","भारत")],["World",tx(lang,"World","विश्व")]]} />
              {pubs.length>0&&<Select t={t} lang={lang} label={tx(lang,"Covered by","कवर करने वाला")} value={pub} onChange={setPub} options={[["all",tx(lang,"Any publication","कोई भी प्रकाशन")]].concat(pubs)} />}
            </div>
          )}
          {outletHits.length>0 && <p className={`mt-4 text-[14px] ${t.ts} ${isHi(lang)}`}>{tx(lang,"Publications: ","प्रकाशन: ")}{outletHits.map((s,i)=><React.Fragment key={s.id}>{i>0&&", "}<a href={"/source/"+encodeURIComponent(s.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); go("source/"+encodeURIComponent(s.id)); }} className={`font-semibold underline underline-offset-4 ${t.tp}`}>{s.name}</a></React.Fragment>)}</p>}
          {searchStatus==="pending" ? say(ui("searchPending",lang))
          : browsing && (browseCards||[]).length===0 ? say(ui("searchHint",lang))
          : searchStatus==="loading" ? say(ui("searchLoading",lang))
          : searchStatus==="error" ? say(ui("searchUnavailable",lang))
          : list.length===0 && older==="loading" && !browsing ? say(ui("searchLoading",lang))
          : list.length===0 ? (
            <div className="py-20 text-center">
              <p role="status" className={`headline text-[19px] ${t.ts} ${readCls(lang)}`}>{STR[lang].noResults}</p>
              <p className={`mt-1 text-[13px] ${t.tf} ${readCls(lang)}`}>{filtered?<button onClick={clear} className="underline underline-offset-4" style={{minHeight:40}}>{tx(lang,"Clear filters","फ़िल्टर हटाएँ")}</button>:STR[lang].noResultsSub}</p>
              {olderNote}{deepBtn}
            </div>
          ) : (
            <>
              {olderNote}
              <h2 role="status" className={`mt-6 mb-3 flex items-baseline justify-between gap-3 pb-2 text-[13px] font-semibold ${t.ts} ${isHi(lang)}`} style={{borderBottom:`1px solid ${t.ink}`}}>
                <span className="min-w-0 break-words">{browsing?ui("latestCoverage",lang):`${STR[lang].resultsFor} "${query}"`}</span>
                <span>{browsing?list.length:tx(lang,pl(list.length,"story","stories"),`${list.length} खबरें`)}</span>
              </h2>
              <div className="space-y-5">{list.slice(0,shown).map(s=><FeedRow key={s.id} story={s} t={t} lang={lang} onOpen={open} />)}</div>
              <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2">
                {list.length>shown && <button onClick={()=>setShown(shown+30)} className={`border px-5 py-2.5 text-[13px] font-semibold ${t.border} ${t.ts} ${isHi(lang)}`}>{ui("showMore",lang)} ({list.length-shown})</button>}
                {deepBtn}
              </div>
            </>
          )}
        </div>
      );
    }
    function FeedSkeleton({ t }) {
      return (
        <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-6">
          <div className="py-[7px]" style={{borderTop:`2px solid ${t.ink}`,borderBottom:`1px solid ${t.ink}`}}><div className="skel h-3 w-40"/></div>
          <div className="grid lg:grid-cols-[250px_1fr_280px]" style={{borderBottom:`2px solid ${t.ink}`}}>
            <div className="order-2 lg:order-1 py-6 lg:pr-7 lg:border-r space-y-4" style={{borderColor:t.line}}>{[0,1].map(i=><div key={i} className="space-y-2"><div className="skel h-5 w-full"/><div className="skel h-3 w-24"/></div>)}</div>
            <div className="order-1 lg:order-2 py-6 lg:px-7 lg:border-r" style={{borderColor:t.line}}><div className="skel h-11 w-full mb-2.5"/><div className="skel h-11 w-4/5 mb-5"/><div className="skel h-24 w-full"/></div>
            <div className="order-3 py-6 lg:pl-7 space-y-3">{[0,1,2].map(i=><div key={i} className="skel h-4 w-full"/>)}</div>
          </div>
        </div>
      );
    }
    // 6.3B.8 — a route-neutral loading placeholder for pages that are neither the home feed
    // nor a shape with its own dedicated skeleton. Deliberately NOT FeedSkeleton's 3-column
    // hero shape: showing that homepage layout under e.g. /topics or /sources while data
    // loads is exactly the "old shell under the new page" problem this phase fixes.
    function PageSkeleton({ t }) {
      return (
        <div className="mx-auto max-w-[1280px] px-4 sm:px-10 py-10">
          <div className="skel h-3 w-40 mb-4"/>
          <div className="skel h-9 w-1/2 mb-6"/>
          <div className="max-w-[640px] space-y-3">
            <div className="skel h-4 w-full"/>
            <div className="skel h-4 w-5/6"/>
            <div className="skel h-4 w-3/4"/>
          </div>
        </div>
      );
    }
    // Shape-matched placeholder for BlindspotPage (6.3B.8) — mirrors its real block order (ink
    // opening, then two facing columns) so the swap to real content is a fade, not a jump; same
    // reasoning as StorySkeleton below. Blindspot's content depends on the full data load
    // (`ready`), unlike StoryPage's per-id detail fetch, so it still needs its own gate.
    function BlindspotSkeleton({ t }) {
      return (
        <div className="mx-auto max-w-[1280px]">
          <div style={{background:"#15140F"}}>
            <div className="px-4 sm:px-10 py-10 sm:py-14">
              <div className="skel h-3 w-24 mb-4"/>
              <div className="skel h-10 w-2/3 mb-3"/>
              <div className="skel h-3 w-1/2"/>
            </div>
          </div>
          <div className="px-4 sm:px-10 py-10 sm:py-14 grid gap-10 lg:grid-cols-2 lg:gap-x-14">
            {[0,1].map(i=>(
              <div key={i}>
                <div className="skel h-3 w-32 mb-5"/>
                <div className="skel h-40 w-full mb-3"/>
                <div className="skel h-4 w-3/4 mb-2"/>
                <div className="skel h-4 w-2/3"/>
              </div>
            ))}
          </div>
        </div>
      );
    }
    // PAKSH 3.3: a shape-matched placeholder for StoryPage's single-column ~1000px layout,
    // used ONLY while an individual event is loading. Previously this fell back to
    // FeedSkeleton (the homepage's 3-column grid), which then popped into a completely
    // different single-column shape once data arrived - a real layout shift on every
    // story open. This mirrors StoryPage's actual block order (back bar, headline, lead,
    // bias instrument, framing table, coverage list) so the swap is a content fade, not a
    // structural jump.
    function StorySkeleton({ t }) {
      // No top-bar row here — InteriorMasthead already renders above this (it degrades to
      // wordmark+back on its own while `story` is still null), so this only needs to mirror
      // the reading column: headline, dek, pill, hero image, framing columns.
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-6">
          <div className="mx-auto max-w-[840px]">
            <div className="skel h-3 w-32 mb-3"/>
            <div className="skel h-9 w-full mb-2"/>
            <div className="skel h-9 w-3/4 mb-4"/>
            <div className="skel h-4 w-full mb-1.5"/>
            <div className="skel h-4 w-5/6"/>
          </div>
          <div className="mx-auto mt-6 max-w-[840px]"><div className="skel h-3.5 w-full"/></div>
          <div className="mx-auto mt-6 max-w-[840px]"><div className="skel w-full" style={{aspectRatio:"16 / 9"}}/></div>
          <div className="mx-auto mt-10 max-w-[840px] grid grid-cols-1 gap-4 md:grid-cols-3">{[0,1,2].map(i=><div key={i} className="skel h-32 w-full"/>)}</div>
        </div>
      );
    }

    /* ---------------- account + accessibility UI ---------------- */
    // The 42x24 switch from the design: 1px ink track, 20px knob, ink-fill when on.
    function Toggle({ on, onChange, label, t }) {
      return (
        <button type="button" role="switch" aria-checked={on?"true":"false"} aria-label={label||""} onClick={()=>onChange(!on)}
          className="relative shrink-0" style={{width:42,height:24,border:`1px solid ${t.ink}`,background:on?t.ink:"transparent"}}>
          <span style={{position:"absolute",top:1,left:on?19:1,width:20,height:20,background:on?(t.gap||"#F4F1EA"):t.ink,transition:"left .18s cubic-bezier(.4,0,.2,1)"}}/>
        </button>
      );
    }
    // Segmented choice (e.g. Standard / Large / Classic), active side ink-filled.
    function SegChoice({ value, options, onChange, t, lang }) {
      return (
        <div className="inline-flex" style={{border:`1px solid ${t.ink}`}}>
          {options.map(([k,label],i)=>{ const on=value===k;
            return <button key={k} type="button" onClick={()=>onChange(k)} className={lang==="hi"?"deva":""}
              style={{padding:"6px 14px",font:"600 12px 'IBM Plex Sans',sans-serif",borderLeft:i>0?`1px solid ${t.ink}`:"none",
                background:on?t.ink:"transparent",color:on?(t.gap||"#F4F1EA"):t.ink}}>{label}</button>;
          })}
        </div>
      );
    }
    const prettyAuthErr=(ex,L)=>{ const m=String((ex&&ex.message)||"").toLowerCase();
      if(m.includes("rate limit")||m.includes("too many")) return L.errRate;
      if(m.includes("invalid")||m.includes("expired")||m.includes("token")) return L.errCode;
      if(m.includes("signups not allowed")||m.includes("not allowed")) return L.errClosed;
      if(m.includes("failed to fetch")||m.includes("networkerror")) return L.errNet;
      return L.errGeneric; };

    // LOGIN / SIGN-UP - "the subscription desk". One unified page: email -> emailed sign-in
    // code -> in. No separate sign-in/create-account choice, because there isn't one - the OTP
    // call always passes create_user:true, so Supabase transparently creates the account on
    // first verify or signs an existing one in otherwise (2026-09-25 auth unification). No
    // password, no Google, no phone, as the primary path; a password fallback still exists
    // below for anyone who already set one. The code length follows the Supabase Auth setting
    // (6-8 digits); the input accepts up to 10.
    function LoginPage({ t, lang, go, onAuthed }) {
      // G-onboarding: a guest who was redirected here from a Follow/Save attempt (see
      // writePendingAction) gets one brief, contextual line explaining why - reusing this
      // same sign-in page rather than a separate "create an account" experience. Read once;
      // this component remounts fresh every time route becomes "login".
      const _pendingReason=(()=>{ const p=readPendingAction();
        return (p&&(p.type==="save"||p.type==="follow-topic"||p.type==="follow-story"))
          ? (lang==="hi"?"विषय फ़ॉलो करने और खबरें सहेजने के लिए खाता बनाएं।":"Create an account to follow topics and save stories.")
          : ""; })();
      const [mode,setMode]=useState("signin");   // signin | signup
      // 2026-09-25 auth hardening: OTP-first default (brief D). Password sign-in still exists
      // as a fallback for anyone who already set one, reached via "Use a password instead" -
      // it is never the first thing a reader sees.
      const [method,setMethod]=useState("code"); // code | password
      const [step,setStep]=useState("email");     // (code method) email | code
      const [email,setEmail]=useState("");
      const [password,setPassword]=useState("");
      const [code,setCode]=useState("");
      const [busy,setBusy]=useState(false);
      const [err,setErr]=useState("");
      const [note,setNote]=useState("");
      const [cool,setCool]=useState(0);            // resend cooldown seconds
      useEffect(()=>{ if(cool<=0) return; const id=setInterval(()=>setCool(c=>c-1),1000); return ()=>clearInterval(id); },[cool]);
      const L = lang==="hi" ? {
        title:"साइन इन करें या खाता बनाएँ",
        lede:"मुफ़्त, कोई पेवॉल नहीं। खाता सिर्फ़ निजीकरण जोड़ता है, पक्ष बिना खाते के भी पूरी तरह पढ़ा जा सकता है।",
        emailL:"ईमेल", emailP:"you@example.com", pwL:"पासवर्ड", pwP:"कम से कम 8 अक्षर",
        signinBtn:"साइन इन करें", createBtn:"खाता बनाएँ", working:"हो रहा है…",
        sendBtn:"मुझे साइन-इन कोड ईमेल करें", sending:"भेजा जा रहा है…",
        otpHelp:"हम आपको एक बार का कोड भेजेंगे। अगर आप पक्ष में नए हैं, तो हम आपका खाता बना देंगे।",
        checkEmail:"अपना ईमेल देखें", sentPre:"हमने ", sentPost:" पर एक 8 अंकों का कोड भेजा है।",
        codeL:"अपना 8 अंकों का साइन-इन कोड डालें", codeP:"8 अंकों का कोड", verifyBtn:"साइन इन करें", verifying:"जाँच हो रही है…",
        change:"ईमेल बदलें", resend:"कोड फिर भेजें", resent:"नया कोड भेज दिया।", resendIn:"फिर भेजें",
        useCode:"पासवर्ड के बजाय ईमेल कोड इस्तेमाल करें", usePw:"इसके बजाय पासवर्ड इस्तेमाल करें",
        pwSignupPrompt:"पक्ष में नए हैं? इसके बजाय पासवर्ड खाता बनाएँ", pwSigninPrompt:"पहले से पासवर्ड खाता है? इसके बजाय साइन इन करें",
        confirm:"पुष्टि करने के लिए अपना ईमेल देखें, फिर साइन इन करें।",
        p1:"आप जो खबरें खोलते हैं उससे बनता आपका अपना ‘रीडिंग लेंस’, सिर्फ़ आपके लिए।",
        p2:"पढ़ने की सुलभता सेटिंग्स हर डिवाइस पर सहेजी जाती हैं।", p3:"पसंदीदा खबरें अख़बार-कतरन की तरह सहेजें।",
        propsH:"खाता क्या जोड़ता है",
        errRate:"बहुत सारे प्रयास। कृपया थोड़ी देर बाद फिर कोशिश करें।",
        errCode:"कोड ग़लत या समय-समाप्त। कृपया दोबारा जाँचें या नया कोड मँगाएँ।",
        errPw:"ईमेल या पासवर्ड ग़लत।", errWeak:"पासवर्ड कम से कम 8 अक्षर का हो।",
        errClosed:"अभी नए साइन-अप बंद हैं।", errNet:"नेटवर्क समस्या। कनेक्शन जाँचें।",
        errGeneric:"कुछ ग़लत हुआ। कृपया दोबारा प्रयास करें।",
        off:"खाते अभी उपलब्ध नहीं हैं।", back:"वापस"
      } : {
        title:"Sign in or create account",
        lede:"Free, no paywall. An account only adds personalisation, Paksh stays fully readable without one.",
        emailL:"Email", emailP:"you@example.com", pwL:"Password", pwP:"At least 8 characters",
        signinBtn:"Sign in", createBtn:"Create account", working:"Working…",
        sendBtn:"Email me a sign-in code", sending:"Sending…",
        otpHelp:"We'll send you a one-time code. If you're new to Paksh, we'll create your account.",
        checkEmail:"Check your email", sentPre:"We sent an 8-digit code to ", sentPost:".",
        codeL:"Enter your 8-digit verification code", codeP:"8-digit code", verifyBtn:"Sign in", verifying:"Checking…",
        change:"Change email", resend:"Resend code", resent:"New code sent.", resendIn:"Resend in",
        useCode:"Use an email code instead", usePw:"Use a password instead",
        pwSignupPrompt:"New here? Create a password account instead", pwSigninPrompt:"Already have a password account? Sign in instead",
        confirm:"Check your email to confirm, then sign in.",
        p1:"Your own Reading Lens, built from the stories you open, visible only to you.",
        p2:"Your reading & accessibility settings saved across devices.", p3:"Clip and save stories like newspaper cuttings.",
        propsH:"What an account adds",
        errRate:"Too many attempts. Please wait a little and try again.",
        errCode:"That code is wrong or expired. Re-check it or request a new one.",
        errPw:"Wrong email or password.", errWeak:"Password must be at least 8 characters.",
        errClosed:"New sign-ups are closed right now.", errNet:"Network problem. Check your connection.",
        errGeneric:"Something went wrong. Please try again.",
        off:"Accounts aren't available yet.", back:"Back"
      };
      // Password sign in / create account.
      async function pwSubmit(e){ e.preventDefault(); if(!email.trim())return; setErr(""); setNote("");
        if(password.length<8){ setErr(L.errWeak); return; } setBusy(true);
        try{ if(mode==="signup"){ const r=await authPasswordSignUp(email.trim(),password); if(r.session){ onAuthed(r.session); } else { setNote(L.confirm); } }
          else { const s=await authPasswordSignIn(email.trim(),password); onAuthed(s); } }
        catch(ex){ const m=String((ex&&ex.message)||"").toLowerCase();
          setErr(m.includes("invalid login")||m.includes("credential")?L.errPw:m.includes("already registered")?(lang==="hi"?"यह ईमेल पहले से पंजीकृत है, साइन इन करें।":"That email is already registered, sign in instead."):prettyAuthErr(ex,L)); }
        finally{ setBusy(false); } }
      // Email OTP: send / verify / resend (with cooldown + feedback).
      async function send(e){ if(e&&e.preventDefault)e.preventDefault(); if(!email.trim())return; setErr(""); setNote(""); setBusy(true);
        try{ await authSendCode(email.trim()); setStep("code"); setNote(L.resent); setCool(30); }catch(ex){ setErr(prettyAuthErr(ex,L)); }finally{ setBusy(false); } }
      async function verify(e){ e.preventDefault(); if(!code.trim())return; setErr(""); setBusy(true);
        try{ const s=await authVerifyCode(email.trim(), code.trim()); onAuthed(s); }catch(ex){ setErr(prettyAuthErr(ex,L)); }finally{ setBusy(false); } }
      const inp=`w-full border-b bg-transparent px-0.5 py-2.5 text-[15px] outline-none ${t.border} focus:border-[#15140F] ${t.tp}`;
      const lblc=`mb-1.5 block text-[12.5px] font-semibold ${t.ts} ${isHi(lang)}`;
      const btn=`w-full border px-5 py-2.5 text-[13px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} disabled:opacity-60 ${isHi(lang)}`;
      const link=`text-[12.5px] underline underline-offset-2 ${t.tf} hover:${t.tp} ${isHi(lang)}`;
      const props=(
        <div>
          <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.propsH}</div>
          <ul className="mt-4 space-y-3">{[L.p1,L.p2,L.p3].map((p,i)=>(
            <li key={i} className={`flex gap-2.5 text-[14px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.7:1.55}}><span className="mt-[9px] h-1.5 w-1.5 shrink-0" style={{background:t.ink}}/>{p}</li>))}</ul>
          <p className={`mt-5 text-[12.5px] leading-[1.6] ${t.tf} ${isHi(lang)}`}>{L.lede}</p>
        </div>
      );
      // 2026-09-25 auth unification: sign-in and account creation are the same OTP call
      // (authSendCode always passes create_user:true - Supabase creates the account on first
      // verify, signs an existing one in otherwise), so there is no "mode" choice to surface on
      // this, the primary path. `mode` still exists purely for the password FALLBACK below,
      // where Supabase genuinely needs two different calls (authPasswordSignUp vs
      // authPasswordSignIn) - it defaults to "signin" (the more common reason to fall back to a
      // password at all) and is switchable only inside that secondary view, via a plain text
      // link, never a prominent tab.
      const form=(
        <div>
          {!authOn() ? <p className={`text-[14px] ${t.tf} ${isHi(lang)}`}>{L.off}</p>
          : method==="password" ? (
            <form onSubmit={pwSubmit} className="space-y-4">
              <div><label className={lblc}>{L.emailL}</label><input aria-label={L.emailL} value={email} onChange={e=>setEmail(e.target.value)} type="email" required autoFocus placeholder={L.emailP} className={inp} inputMode="email" autoComplete="email" /></div>
              <div><label className={lblc}>{L.pwL}</label><input aria-label={L.pwL} value={password} onChange={e=>setPassword(e.target.value)} type="password" required placeholder={L.pwP} className={inp} autoComplete={mode==="signup"?"new-password":"current-password"} /></div>
              {err && <p className="text-[13px] font-medium" style={{color:"#C0392B"}}>{err}</p>}
              {note && <p className={`text-[13px] font-medium ${t.blind} ${isHi(lang)}`}>{note}</p>}
              <button type="submit" disabled={busy} className={btn}>{busy?L.working:(mode==="signup"?L.createBtn:L.signinBtn)}</button>
              <div className="flex items-center justify-between">
                <button type="button" onClick={()=>{setMethod("code");setErr("");setNote("");setStep("email");}} className={link}>{L.useCode}</button>
                <button type="button" onClick={()=>{setMode(mode==="signup"?"signin":"signup");setErr("");setNote("");}} className={link}>{mode==="signup"?L.pwSigninPrompt:L.pwSignupPrompt}</button>
              </div>
            </form>
          ) : step==="email" ? (
            <form onSubmit={send} className="space-y-4">
              <div><label className={lblc}>{L.emailL}</label><input aria-label={L.emailL} value={email} onChange={e=>setEmail(e.target.value)} type="email" required autoFocus placeholder={L.emailP} className={inp} inputMode="email" autoComplete="email" /></div>
              {err && <p className="text-[13px] font-medium" style={{color:"#C0392B"}}>{err}</p>}
              <button type="submit" disabled={busy} className={btn}>{busy?L.sending:L.sendBtn}</button>
              <p className={`text-[12.5px] leading-[1.5] ${t.tf} ${readCls(lang)}`}>{L.otpHelp}</p>
              <button type="button" onClick={()=>{setMethod("password");setErr("");setNote("");}} className={link}>{L.usePw}</button>
            </form>
          ) : (
            <form onSubmit={verify} className="space-y-4">
              <div>
                <h2 className={`headline text-[17px] ${t.tp} ${readCls(lang)}`}>{L.checkEmail}</h2>
                <p className={`mt-1 text-[13px] ${t.ts} ${isHi(lang)}`}>{L.sentPre}<span className="font-semibold">{email}</span>{L.sentPost}</p>
              </div>
              <div><label className={lblc}>{L.codeL}</label><input aria-label={L.codeL} value={code} onChange={e=>setCode(e.target.value.replace(/[^0-9]/g,"").slice(0,10))} required autoFocus placeholder={L.codeP} className={`${inp} mono tracking-[0.3em] text-center text-[20px]`} inputMode="numeric" autoComplete="one-time-code" maxLength={10} /></div>
              {err && <p className="text-[13px] font-medium" style={{color:"#C0392B"}}>{err}</p>}
              {note && !err && <p className={`text-[13px] font-medium ${t.blind} ${isHi(lang)}`}>{note}</p>}
              <button type="submit" disabled={busy} className={btn}>{busy?L.verifying:L.verifyBtn}</button>
              <div className="flex items-center justify-between">
                <button type="button" onClick={()=>{setStep("email");setCode("");setErr("");setNote("");}} className={link}>{L.change}</button>
                <button type="button" onClick={send} disabled={busy||cool>0} className={link}>{cool>0?`${L.resendIn} ${cool}s`:L.resend}</button>
              </div>
            </form>
          )}
        </div>
      );
      // 6.3B.11: the entrance to the publication, not a floating SaaS auth card - no enclosing
      // border around the whole thing. The form is the main column; "what an account adds" is a
      // quiet rail separated by one hairline (desktop only), the same 1.4fr/1fr rhythm already
      // used on Contact.
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          <button onClick={()=>go("home")} className={`mb-6 inline-flex items-center gap-1.5 eyebrow ${t.ts} hover:${t.tp}`} style={{letterSpacing:lang==="hi"?0:".1em"}}><ArrowLeft size={14}/> {L.back}</button>
          <div className="grid md:grid-cols-[1.3fr_1fr]">
            <div className="md:border-r md:pr-8" style={{borderColor:t.line}}>
              {_pendingReason && <p className={`mb-3 text-[13px] font-medium ${t.blind} ${isHi(lang)}`}>{_pendingReason}</p>}
              <h1 className={`headline text-[28px] sm:text-[34px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>
              <div className="mt-6 max-w-[420px]">{form}</div>
            </div>
            <div className="mt-8 md:mt-0 md:pl-8">{props}</div>
          </div>
        </div>
      );
    }

    // SETTINGS - account + accessibility that actually works on every page (applied to <html>).
    function SettingsPage({ t, lang, setLang, a11y, setA11y, auth, onSignOut, consent, setConsent, adsConsent, setAdsConsent, go }) {
      const L = lang==="hi" ? {
        title:"सेटिंग्स", acc:"खाता", free:"मुफ़्त", email:"ईमेल", signout:"साइन आउट", support:"पक्ष का सहयोग करें →",
        guestH:"साइन इन नहीं हैं", guestP:"खाता निजीकरण जोड़ता है (रीडिंग लेंस, सहेजी खबरें)। खबरें हमेशा बिना खाते के खुली रहती हैं।", signin:"साइन इन",
        readLang:"डिफ़ॉल्ट पढ़ने की भाषा", a11yH:"पढ़ने और सुलभता",
        tSize:"अक्षर आकार", tStd:"मानक", tLg:"बड़ा", tCl:"क्लासिक",
        hc:"उच्च कंट्रास्ट", hcS:"गाढ़ा पाठ, सफ़ेद पृष्ठभूमि।",
        dys:"डिस्लेक्सिया-अनुकूल फ़ॉन्ट", dysS:"अधिक सुपाठ्य अक्षर-आकृतियाँ।",
        anon:"गुमनाम एनालिटिक्स", anonS:"गोपनीयता-सम्मानित, कुकी-रहित। सब कुछ इसके बिना भी चलता है।",
        ads:"विज्ञापन (Google)", adsS:"जब तक आप अनुमति न दें, बंद रहता है। Google विज्ञापन दिखाने व नापने के लिए कुकी का उपयोग कर सकता है। सब कुछ इसके बिना भी चलता है।",
        prevH:"झलक", prevBody:"यह नमूना पाठ ऊपर चुनी गई सेटिंग्स के साथ तुरंत बदलता है, ताकि असर तुरंत दिखे। पक्ष हर खबर को हर पक्ष से दिखाता है।"
      } : {
        title:"Settings", acc:"Account", free:"Free", email:"Email", signout:"Sign out", support:"Support Paksh →",
        guestH:"Not signed in", guestP:"An account adds personalisation (Reading Lens, Saved). The news itself is always open, no account needed.", signin:"Sign in",
        readLang:"Default reading language", a11yH:"Reading & accessibility",
        tSize:"Text size", tStd:"Standard", tLg:"Large", tCl:"Classic",
        hc:"High contrast", hcS:"Darker text on a white surface.",
        dys:"Dyslexia-friendly font", dysS:"More distinguishable letterforms.",
        anon:"Anonymous analytics", anonS:"Privacy-respecting, cookieless. Everything works with it off.",
        ads:"Advertising (Google)", adsS:"Off unless you allow it. Google may use cookies to show and measure ads. Everything works with it off.",
        prevH:"Preview", prevBody:"This sample text re-renders with the settings above so you can see the effect immediately. Paksh shows every side of every story."
      };
      const set=(k,v)=>setA11y(Object.assign({},a11y,{[k]:v}));
      // 6.3B.11: the reader's desk - a publication-style list, not three SETTING CARDs. Each
      // section is a heading + hairline rows; only the section boundary itself (a top rule) and
      // the live-preview sample carry any border, since a sample needs a visible edge to read as
      // "this is a preview," not a fourth settings card.
      const row=(label,sub,ctrl)=>(
        <div className={`flex items-center justify-between gap-4 border-b py-4 ${t.border} last:border-b-0`}>
          <div className="min-w-0"><div className={`text-[14px] font-semibold ${t.tp} ${isHi(lang)}`}>{label}</div>{sub&&<div className={`mt-0.5 text-[12.5px] ${t.tf} ${isHi(lang)}`}>{sub}</div>}</div>
          <div className="shrink-0">{ctrl}</div>
        </div>
      );
      const sample={ standard:{h:20,b:15,lh:1.62}, large:{h:24,b:18,lh:1.7}, classic:{h:29,b:22,lh:1.8} }[a11y.textSize]||{h:20,b:15,lh:1.62};
      return (
        <div className="mx-auto max-w-[720px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>

          {/* Account */}
          <div className="mt-8 pt-6" style={{borderTop:`2px solid ${t.ink}`}}>
            <div className={`eyebrow mb-3 ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.acc}</div>
            {auth ? (
              <>
                <div className="flex items-center justify-between gap-3">
                  <div className="min-w-0"><div className={`mono text-[10px] uppercase tracking-wide ${t.tf}`}>{L.email}</div><div className={`truncate text-[15px] font-semibold ${t.tp}`}>{(auth.user&&auth.user.email)||""}</div></div>
                  <span className={`shrink-0 mono px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${t.chip} ${t.ts}`}>{L.free}</span>
                </div>
                {row(L.readLang,null,<SegChoice value={lang} options={[["en","EN"],["hi","हिं"]]} onChange={setLang} t={t} lang={lang} />)}
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  <button onClick={()=>go("support")} className={`text-[13px] font-semibold ${t.blind} hover:underline ${isHi(lang)}`}>{L.support}</button>
                  <button onClick={onSignOut} className={`ml-auto border px-4 py-2 text-[13px] font-semibold ${t.border} ${t.ts} hover:${t.tp} ${isHi(lang)}`}>{L.signout}</button>
                </div>
              </>
            ) : (
              <>
                <div className={`text-[15px] font-semibold ${t.tp} ${isHi(lang)}`}>{L.guestH}</div>
                <p className={`mt-1.5 text-[13px] ${t.tf} ${isHi(lang)}`}>{L.guestP}</p>
                {authOn() && <button onClick={()=>go("login")} className={`mt-4 border px-5 py-2 text-[12px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{L.signin}</button>}
              </>
            )}
          </div>

          {/* Accessibility */}
          <div className="mt-8 pt-6" style={{borderTop:`2px solid ${t.ink}`}}>
            <div className={`eyebrow mb-3 ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.a11yH}</div>
            {row(L.tSize,null,<SegChoice value={a11y.textSize} options={[["standard",L.tStd],["large",L.tLg],["classic",L.tCl]]} onChange={v=>set("textSize",v)} t={t} lang={lang} />)}
            {row(L.hc,L.hcS,<Toggle on={a11y.highContrast} onChange={v=>set("highContrast",v)} label={L.hc} t={t} />)}
            {row(L.dys,L.dysS,<Toggle on={a11y.dyslexiaFont} onChange={v=>set("dyslexiaFont",v)} label={L.dys} t={t} />)}
            {row(L.anon,L.anonS,<Toggle on={consent==="granted"} onChange={v=>setConsent(v?"granted":"denied")} label={L.anon} t={t} />)}
            {setAdsConsent && row(L.ads,L.adsS,<Toggle on={adsConsent==="granted"} onChange={v=>setAdsConsent(v?"granted":"denied")} label={L.ads} t={t} />)}
          </div>

          {/* Live preview - the one place a border earns its keep: a sample needs a visible
              edge to read as "preview," not settings. */}
          <div className="mt-8 pt-6" style={{borderTop:`2px solid ${t.ink}`}}>
            <div className={`eyebrow mb-3 ${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.prevH}</div>
            <div className={`p-5 ${t.surface}`} style={{border:`1px solid ${t.line}`}}>
              <h2 className={`headline ${t.tp} ${readCls(lang)}`} style={{fontSize:sample.h,lineHeight:1.2}}>{lang==="hi"?"हर खबर, हर पक्ष":"Every story, every side"}</h2>
              <p className={`mt-2 ${t.ts} ${readCls(lang)}`} style={{fontSize:sample.b,lineHeight:sample.lh}}>{L.prevBody}</p>
            </div>
          </div>
        </div>
      );
    }

    // ACCOUNT - the avatar's landing. Signed-in menu; a guest is sent to sign in.
    function AccountPage({ t, lang, auth, go, onSignOut }) {
      const L = lang==="hi" ? { title:"मेरा खाता", hi:"नमस्ते", lens:"मेरा रीडिंग लेंस", saved:"सहेजी खबरें", settings:"सेटिंग्स और सुलभता", support:"पक्ष का सहयोग करें", signout:"साइन आउट",
        guestP:"अपना रीडिंग लेंस और सहेजी खबरें देखने के लिए साइन इन करें।", signin:"साइन इन" }
        : { title:"My account", hi:"Hello", lens:"My Reading Lens", saved:"Saved", settings:"Settings & accessibility", support:"Support Paksh", signout:"Sign out",
        guestP:"Sign in to see your Reading Lens and saved stories.", signin:"Sign in" };
      // 6.3B.11: a quiet personal record, not a menu of nav-cards - hairline rows instead of
      // bordered boxes.
      const item=(label,onClick)=>(<button onClick={onClick} className={`flex w-full items-center justify-between border-b py-3.5 text-left ${t.border} hover:${t.tp}`}><span className={`text-[14.5px] font-semibold ${t.tp} ${isHi(lang)}`}>{label}</span><ChevronRight size={16} className={t.tf}/></button>);
      return (
        <div className="mx-auto max-w-[640px] px-4 sm:px-8 py-10">
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>
          {auth ? (
            <>
              <p className={`mt-3 text-[15px] ${t.ts} ${isHi(lang)}`}>{L.hi}, <span className="font-semibold">{(auth.user&&auth.user.email)||""}</span></p>
              <div className="mt-6" style={{borderTop:`1px solid ${t.line}`}}>
                {item(L.lens,()=>go("lens"))}
                {item(L.saved,()=>go("saved"))}
                {item(L.settings,()=>go("settings"))}
                {item(L.support,()=>go("support"))}
              </div>
              <button onClick={onSignOut} className={`mt-6 border px-4 py-2 text-[13px] font-semibold ${t.border} ${t.ts} hover:${t.tp} ${isHi(lang)}`}>{L.signout}</button>
            </>
          ) : (
            <>
              <p className={`mt-3 text-[15px] ${t.ts} ${isHi(lang)}`}>{L.guestP}</p>
              {authOn() && <button onClick={()=>go("login")} className={`mt-5 border px-5 py-2.5 text-[13px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{L.signin}</button>}
            </>
          )}
        </div>
      );
    }

    // 404 - the "Misprint" newspaper treatment.
    function NotFoundPage({ t, lang, go }) {
      const L = lang==="hi" ? { kick:"त्रुटि 404", h:"यह पन्ना कभी दाख़िल ही नहीं हुआ।", p:"जो पता आपने खोला वह हमारे पास नहीं है, शायद कड़ी पुरानी हो या पता ग़लत टाइप हुआ हो।", home:"मुख पृष्ठ पर लौटें", links:"त्वरित कड़ियाँ" }
        : { kick:"Error 404", h:"This page was never filed.", p:"The address you opened isn't one we have, the link may be old, or the URL mistyped.", home:"Back to the front page", links:"Quick links" };
      const quick=[["blindspot",STR[lang].navOS],["sources",STR[lang].navSrc],["about",STR[lang].navMethod],["search",ui("searchTab",lang)]];
      return (
        <PageWrap>
          <div className="mx-auto max-w-[720px] py-8 text-center">
            <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".2em"}}>{L.kick}</div>
            <div className="my-5" style={{borderTop:`2px solid ${t.ink}`,borderBottom:`1px solid ${t.ink}`,padding:"20px 0"}}>
              <h1 className={`headline text-[30px] sm:text-[42px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.02em"}}>{L.h}</h1>
            </div>
            <p className={`mx-auto max-w-[52ch] text-[15px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.6}}>{L.p}</p>
            <a href="/" onClick={e=>{ e.preventDefault(); go("home"); }} className={`mt-7 inline-block border px-5 py-2.5 text-[13px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{L.home}</a>
            <div className={`mt-9 border-t pt-5 ${t.border}`}>
              <div className={`eyebrow mb-3 ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.links}</div>
              {/* Phase 40B: real hrefs - this page is noindex,follow, so these are exactly
                  the links Google is being told it's still worth following. */}
              <div className="flex flex-wrap justify-center gap-x-6 gap-y-2">
                {quick.map(([k,l])=>(<a key={k} href={"/"+k} onClick={e=>{ e.preventDefault(); go(k); }} className={`text-[13px] font-medium ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{l}</a>))}
              </div>
            </div>
          </div>
        </PageWrap>
      );
    }

    // Save/clip toggle. Ink-filled when saved. Guests are nudged to sign in by the handler.
    function SaveButton({ story, saved, onToggle, t, lang }) {
      const on=saved.has(String(story.id));
      return <button type="button" onClick={()=>onToggle(story)} aria-pressed={on?"true":"false"}
        className={`inline-flex items-center gap-1.5 border px-3 py-1.5 text-[12px] font-semibold ${on?`${t.cta} ${t.ctaT} border-transparent`:`${t.border} ${t.ts} hover:${t.tp}`} ${lang==="hi"?"deva":""}`}>
        <Bookmark key={on?"on":"off"} className={on?"pk-pop":""} size={14} fill={on?"currentColor":"none"}/>{on?(lang==="hi"?"सहेजा":"Saved"):(lang==="hi"?"सहेजें":"Save")}</button>;
    }
    // Follow/Following toggle (Phase 31) - ONE component used identically for a story
    // (StoryPage, via the masthead action row) and a topic (TopicPage header). Same visual
    // weight/border language as SaveButton on purpose - it is a sibling control, not a new
    // control language. "on" means "this reader follows it"; labels are passed in so the two
    // call sites can keep their own established copy ("+ Follow" vs "+ Follow topic").
    function FollowButton({ on, onToggle, labelOn, labelOff, t, lang }) {
      return <button type="button" onClick={onToggle} aria-pressed={on?"true":"false"}
        className={`inline-flex items-center gap-1.5 border px-3 py-1.5 text-[12px] font-semibold ${on?`${t.cta} ${t.ctaT} border-transparent`:`${t.border} ${t.ts} hover:${t.tp}`} ${lang==="hi"?"deva":""}`}>
        {on?labelOn:labelOff}</button>;
    }
    // Per-card save action (design mobile card, scissors icon kept for the "clipping" feel).
    // Uses the shared SaveCtx so no card needs save props threaded. Renders nothing when
    // accounts are off; a guest tap routes to sign in. Label matches SaveButton's "Save"/
    // "Saved" (Phase 29B: was "Clip"/"Clipped" here, a different word for the same action
    // as the story-page button - one concept, one name now; the icon stays distinctive.
    function CardClip({ story, t, lang }) {
      const ctx=React.useContext(SaveCtx);
      if(!ctx || !ctx.on) return null;
      const on=ctx.saved.has(String(story.id));
      const act=(e)=>{ e.stopPropagation(); e.preventDefault(); ctx.toggle(story); };
      return (
        <span role="button" tabIndex={0} aria-pressed={on?"true":"false"} onClick={act} onKeyDown={(e)=>{ if(e.key==="Enter"||e.key===" ") act(e); }}
          className={`inline-flex cursor-pointer items-center gap-1 mono text-[10px] font-semibold uppercase tracking-[0.1em] ${on?t.blind:t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>
          <span key={on?"on":"off"} className={on?"pk-pop":""} style={{display:"inline-block"}}>✂</span>{on?(lang==="hi"?"सहेजा":"Saved"):(lang==="hi"?"सहेजें":"Save")}
        </span>
      );
    }

    // Sign-in gate reused by Lens + Saved (the news is never gated; only these personal views are).
    function SignInGate({ t, lang, go, title, body }) {
      return (
        <PageWrap>
          <div className="mx-auto max-w-[520px] py-10 text-center">
            <h1 className={`headline text-[28px] sm:text-[34px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{title}</h1>
            <p className={`mx-auto mt-3 max-w-[44ch] text-[15px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.6}}>{body}</p>
            {authOn() && <button onClick={()=>go("login")} className={`mt-6 border px-5 py-2.5 text-[13px] font-semibold uppercase border-transparent ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{lang==="hi"?"साइन इन":"Sign in"}</button>}
          </div>
        </PageWrap>
      );
    }

    // MY READING LENS - the personal balance bar: distinct-publisher-lean of the stories YOU
    // opened, counted the SAME way a story's bar is (one publisher, one vote). Private to you.
    function LensPage({ t, lang, auth, go, open }) {
      const [rows,setRows]=useState(null);
      useEffect(()=>{ if(!auth) return; listReading(30).then(r=>setRows(r||[])).catch(()=>setRows([])); },[auth]);
      const L = lang==="hi" ? {
        title:"मेरा रीडिंग लेंस", sub:"पिछले 30 दिनों में आपने जो खबरें खोलीं, उनके प्रकाशक-झुकाव के हिसाब से, वही गिनती जो किसी खबर के बार में है। सिर्फ़ आपके लिए।",
        loading:"आपका लेंस तैयार हो रहा है…", empty:"अभी पर्याप्त पढ़ाई नहीं। कुछ खबरें खोलें, आपका संतुलन यहाँ बनेगा।",
        read:"पढ़ी · 30 दिन", least:"सबसे कम पढ़ा पक्ष", topics:"विषय",
        verdictEven:"आप जो खोलते हैं उसमें आपका पढ़ना काफ़ी संतुलित है।",
        nudgeH:"मैं क्या चूक रहा/रही हूँ", nudgeB:"आप सबसे कम जिस पक्ष को पढ़ते हैं, उस ओर के कवरेज के अंतर देखें।", nudgeBtn:"जो छूट रहा है देखें →",
        recent:"हाल में पढ़ी", none:"—",
        privacy:"जिस तरह किसी खबर का बार गिना जाता है उसी तरह: एक प्रकाशक, एक वोट। यह सिर्फ़ आपको दिखता है, और यह कभी नहीं बदलता कि आपको कौन-सी खबरें दिखाई जाती हैं। इतिहास बंद करना हो तो सेटिंग्स में।",
        gateB:"अपना रीडिंग लेंस देखने के लिए साइन इन करें। खबरें हमेशा बिना खाते के खुली रहती हैं।"
      } : {
        title:"My Reading Lens", sub:"The stories you opened in the last 30 days, by each source's publisher lean, counted the same way a story's bar is. Visible to no one but you.",
        loading:"Building your lens…", empty:"Not enough reading yet. Open a few stories and your balance will build here.",
        read:"Read · 30d", least:"Least-read side", topics:"Topics",
        verdictEven:"Your reading is fairly balanced across what you open.",
        nudgeH:"See what I'm missing", nudgeB:"Look at coverage gaps on the side you read least.", nudgeBtn:"See what I'm missing →",
        recent:"Recently read", none:"—",
        privacy:"Counted the same way a story's bar is: one publisher, one vote. Visible to no one but you, and it never changes what stories you're shown. Turn history off in Settings.",
        gateB:"Sign in to see your Reading Lens. The news itself is always open, no account needed."
      };
      if(!auth) return <SignInGate t={t} lang={lang} go={go} title={L.title} body={L.gateB} />;
      const list=rows||[];
      const agg={left:0,center:0,right:0}; list.forEach(r=>{ if(agg[r.side]!=null) agg[r.side]++; });
      const total=list.length;
      const least=["left","center","right"].reduce((a,b)=>agg[b]<agg[a]?b:a,"left");
      const topics=new Set(list.map(r=>r.topic).filter(Boolean)).size;
      const hi=agg.left>=agg.right?"left":"right", lo=agg.left>=agg.right?"right":"left";
      const ratio=agg[lo]>0?(agg[hi]/agg[lo]):0;
      const verdict = total<3 ? "" : (agg.left===agg.right ? L.verdictEven
        : (lang==="hi"
          ? `आप ${lbl(hi,lang)} पक्ष की ओर झुकते हैं, ${lbl(lo,lang)}-कवर खबरों से ${ratio>=2?`लगभग ${Math.round(ratio)} गुना`:"कुछ"} ज़्यादा ${lbl(hi,lang)}-कवर खबरें खोलते हैं।`
          : `You lean ${lbl(hi,lang)} in what you open, ${ratio>=2?`about ${Math.round(ratio)}x`:"somewhat"} as many ${lbl(hi,lang)}-covered stories as ${lbl(lo,lang)}-covered ones.`));
      // 6.3B.11: a plain three-stat line instead of a bordered grid of tiles - this is a
      // personal record, not an analytics panel.
      const statLine=(n,label,clay)=>(<span><span className={`text-[15px] font-semibold ${clay?t.blind:t.tp}`}>{n}</span> <span className={`text-[12px] ${t.tf} ${isHi(lang)}`}>{label}</span></span>);
      const balSub = lang==="hi"?"कोई फ़ैसला नहीं, आपने जो खबरें खोलीं उनके प्रकाशक-झुकाव की गिनती।":"Not a judgement, the arithmetic of the stories you opened, by each source's publisher lean.";
      return (
        <div className="mx-auto max-w-[1000px] px-4 sm:px-8 py-10">
          {/* header: eyebrow + title + N stories · 30 days */}
          <div className="flex flex-wrap items-end justify-between gap-3 pb-3" style={{borderBottom:`2px solid ${t.ink}`}}>
            <div>
              <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{lang==="hi"?"मेरा रीडिंग लेंस":"My reading lens"}</div>
              <h1 className={`headline mt-2 text-[30px] sm:text-[38px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{lang==="hi"?"मेरा न्यूज़ झुकाव":"My news bias"}</h1>
            </div>
            {total>0 && <span className={`shrink-0 text-[13px] ${t.tf} ${readCls(lang)}`}>{total} {lang==="hi"?"खबरें · 30 दिन":"stories · 30 days"}</span>}
          </div>
          {rows===null ? <div className={`py-10 text-center text-[13px] ${t.tf} ${isHi(lang)}`}>{L.loading}</div>
          : total===0 ? <div className={`mt-8 border border-dashed p-10 text-center text-[14px] ${t.border} ${t.tf} ${readCls(lang)}`}>{L.empty}</div>
          : (
            <div className="mt-6 grid lg:grid-cols-[1.6fr_1fr]">
              {/* main: balance pill + verdict + recently read */}
              <div className="min-w-0 lg:border-r lg:pr-8" style={{borderColor:t.line}}>
                <div className={`text-[11px] font-semibold uppercase ${t.tp} ${isHi(lang)}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{lang==="hi"?"आप क्या पढ़ते हैं, उसका संतुलन":"The balance of what you read"}</div>
                <div className={`mt-1.5 text-[13px] ${t.tf} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.6:1.5}}>{balSub}</div>
                {/* 6.3B.11: BiasPill instead of BiasSegments (hatch) - same coverage grammar as
                    everywhere else on Paksh, just describing what YOU read instead of a story. */}
                <div className="mt-4 w-56"><BiasPill counts={agg} t={t} lang={lang} h={14} /></div>
                {verdict && <div className="mt-4 flex items-start gap-2.5 p-3" style={{background:BIAS.left.soft,borderLeft:`2px solid ${BIAS.left.color}`}}><span style={{color:BIAS.left.color,fontSize:13}} aria-hidden="true">◪</span><span className={`text-[13.5px] ${readCls(lang)}`} style={{color:"#3A4B54",lineHeight:lang==="hi"?1.6:1.5}}>{verdict}</span></div>}
                <p className={`mt-3 text-[11px] ${t.tf} ${isHi(lang)}`} style={{lineHeight:1.5}}>{lang==="hi"?"गिनती वैसी ही जैसी खबर की पट्टी में, एक प्रकाशक एक वोट। सिर्फ़ आपको दिखती है।":"Counted the same way a story's bar is: one publisher, one vote. Visible to no one but you."}</p>
                <div className={`mt-6 mb-1 text-[11px] font-semibold uppercase ${t.tp} ${isHi(lang)}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.recent}</div>
                <div>
                  {list.slice(0,8).map((r,i)=>(
                    <StoryLink key={i} id={r.story_id} open={open} className={`flex w-full items-center justify-between gap-3 border-b py-3 text-left ${t.border}`}>
                      <span className={`min-w-0 flex-1 truncate headline text-[14.5px] ${t.tp} ${readCls(lang)}`}>{r.title||r.story_id}</span>
                      {r.side&&BIAS[r.side] && <span className="shrink-0 mono text-[9px] font-semibold uppercase" style={{backgroundColor:BIAS[r.side].soft,color:BIAS[r.side].color,padding:"3px 6px",letterSpacing:".04em"}}>{lbl(r.side,lang)}</span>}
                    </StoryLink>
                  ))}
                </div>
              </div>
              {/* rail: stat line + blindspot nudge + privacy foot */}
              <div className="min-w-0 lg:pl-8 mt-6 lg:mt-0 space-y-5">
                <div className="flex flex-wrap gap-x-5 gap-y-1.5 pb-4 border-b" style={{borderColor:t.line}}>
                  {statLine(total,L.read,false)}
                  {statLine(agg[least],lang==="hi"?`कम पढ़ा: ${lbl(least,lang)}`:`Least: ${lbl(least,lang)}`,true)}
                  {statLine(topics,L.topics,false)}
                </div>
                <div style={{border:`1px solid #E0CBB9`}} className={`${t.blindSoft} p-4`}>
                  <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.nudgeH}</div>
                  <div className={`mt-1.5 text-[13.5px] ${t.blind} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.6:1.5}}>{L.nudgeB}</div>
                  <button onClick={()=>go("blindspot")} className={`mt-3 text-[10px] font-semibold uppercase ${t.blind} ${lang==="hi"?"deva":""}`} style={{border:"1px solid currentColor",padding:"8px 12px",letterSpacing:lang==="hi"?0:".05em"}}>{L.nudgeBtn}</button>
                </div>
                <p className={`pt-3 text-[11.5px] ${t.tf} ${isHi(lang)}`} style={{borderTop:`1px dashed ${t.line}`,lineHeight:1.55}}>{L.privacy}</p>
              </div>
            </div>
          )}
        </div>
      );
    }

    // SAVED / clippings - newspaper-cutting treatment (dashed frame + a "clipped" tab).
    function SavedPage({ t, lang, auth, go, open, savedRows, onUnsave }) {
      const L = lang==="hi" ? { title:"सहेजी खबरें", empty:"अभी कुछ नहीं सहेजा गया।", emptyB:"किसी खबर पर ‘सहेजें’ दबाएँ, वह यहाँ कतरन की तरह जुड़ जाएगी।",
        browse:"मुख्य खबरें देखें →", clipped:"सहेजा", remove:"हटाएँ", gateB:"अपनी सहेजी खबरें देखने के लिए साइन इन करें।" }
        : { title:"Saved", empty:"Nothing saved yet.", emptyB:"Press ‘Save’ on any story and it gets pinned here like a cutting.",
        browse:"Browse top stories →", clipped:"Saved", remove:"Remove", gateB:"Sign in to see your saved stories." };
      if(!auth) return <SignInGate t={t} lang={lang} go={go} title={L.title} body={L.gateB} />;
      const rows=savedRows||[];
      return (
        <PageWrap>
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>
          {savedRows===null ? <div className={`mt-8 py-10 text-center text-[13px] ${t.tf}`}>…</div>
          : rows.length===0 ? (
            <div className={`mt-8 border border-dashed p-12 text-center ${t.border}`}>
              <div className="text-[40px]" aria-hidden="true">✂</div>
              <div className={`mt-3 text-[16px] font-semibold ${t.tp} ${isHi(lang)}`}>{L.empty}</div>
              <p className={`mx-auto mt-1.5 max-w-[40ch] text-[13.5px] ${t.tf} ${readCls(lang)}`}>{L.emptyB}</p>
              <button onClick={()=>go("home")} className={`mt-5 border px-4 py-2 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.browse}</button>
            </div>
          ) : (
            <div className="mt-8 grid gap-6 sm:grid-cols-2">
              {rows.map((r)=>(
                <div key={r.story_id} className="relative" style={{border:`1px dashed #C4BEAE`,padding:"22px 18px 18px"}}>
                  <span className={`absolute mono text-[10px] uppercase tracking-wide ${t.cta} ${t.ctaT}`} style={{top:-9,left:14,padding:"2px 8px"}}>✂ {L.clipped} · {timeAgo(r.saved_at,lang)}</span>
                  <a href={"/story/"+encodeURIComponent(r.story_id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open(r.story_id); }} className="block w-full text-left no-underline">
                    {r.topic && <div className={`eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{lang==="hi"?(TOPIC_HI[r.topic]||r.topic):r.topic}</div>}
                    <h3 className={`headline mt-1.5 text-[18px] leading-[1.24] lc-3 ${t.tp} ${readCls(lang)} hover:underline decoration-1 underline-offset-2`}>{r.title||r.story_id}</h3>
                  </a>
                  <button onClick={()=>onUnsave(r.story_id)} className={`mt-3 mono text-[10.5px] uppercase tracking-wide ${t.tf} hover:${t.blind} ${lang==="hi"?"deva":""}`}>{L.remove}</button>
                </div>
              ))}
            </div>
          )}
        </PageWrap>
      );
    }

    // MY PAKSH (Phase 31, G4) — the personal hub. Reuses existing data end to end: reading_history
    // via listReading (same call LensPage makes, but no bias-balance/verdict recompute here — that
    // stays Lens's job), saved_stories via the savedRows already loaded for /saved (no re-fetch,
    // no re-implementing the clipping UI), follows_topic/follows_story via state already
    // maintained for the Follow buttons. Sections are omitted entirely when empty, never rendered
    // as an empty box; if everything is empty, one restrained first-time message shows instead of
    // a stack of missing sections. Since You Were Last Here is added in a later gate (G6).
    function MyPakshPage({ t, lang, auth, go, open, savedRows, followedTopics, followedStoryRows, onToggleFollowTopic, onToggleFollowStory, cards }) {
      const [readingRows,setReadingRows]=useState(null);
      useEffect(()=>{ if(!auth) return; listReading(30).then(r=>setReadingRows(r||[])).catch(()=>setReadingRows([])); },[auth]);
      // Since You Were Last Here (G6) - v1 scope, decided deliberately narrow: new stories in
      // FOLLOWED TOPICS only, published after the reader's last My Paksh visit. Paksh has no
      // per-story revision timestamp (a development is a new event id, not an edit to an old
      // one), so "updates to a followed STORY" has no honest definition yet without inventing
      // one; that's tracked as open product debt, not guessed at here. Uses `cards` already
      // loaded for the rest of the app - no extra fetch, no fan-out. Sequencing per spec: read
      // the previous marker, derive, render, and only THEN advance the marker - never on failure.
      const [sywlhRows,setSywlhRows]=useState(null);
      // Wait for followedStoryRows to leave its "not yet loaded" null sentinel (refreshFollows
      // in flight) before deriving - otherwise a fast page load could read an empty followedTopics
      // Set that just hasn't finished hydrating yet, under-count real matches, and then advance
      // the marker past them for good.
      useEffect(()=>{ if(!auth || followedStoryRows===null) return; let cancelled=false;
        getLastSeen().then(prev=>{ if(cancelled) return;
          const topics=followedTopics||new Set();
          // _ts(), not raw Date.parse(): published_at/created_at strings from the export
          // pipeline carry no timezone suffix, so a plain Date.parse silently reads them as
          // the VIEWER'S local time instead of UTC - on a UTC+5:30 (IST) browser that skews
          // "is this newer than my last visit" by 5.5 hours, wrongly dropping real matches.
          // _ts() is the same fix timeAgo()/absDate() already use for this exact string shape.
          const prevTs=_ts(prev);
          const rows = (prev && !isNaN(prevTs) && topics.size) ? (cards||[])
            .filter(c=>topics.has(c.topic) && c.created_at && _ts(c.created_at)>prevTs)
            .sort((a,b)=>_ts(b.created_at)-_ts(a.created_at)).slice(0,6) : [];
          setSywlhRows(rows);
          bumpLastSeen();
        }).catch(()=>{ if(!cancelled) setSywlhRows([]); });
        return ()=>{ cancelled=true; };
      },[auth, followedStoryRows===null]);
      const L = lang==="hi" ? {
        title:"मेरा पक्ष", gateB:"अपना पक्ष देखने के लिए साइन इन करें। खबरें हमेशा बिना खाते के खुली रहती हैं।",
        sywlh:"जब से आप यहाँ नहीं थे", recentlyRead:"हाल में पढ़ी", following:"फॉलो की गई",
        saved:"सहेजी खबरें", seeAllSaved:"सभी सहेजी खबरें देखें →",
        openLens:"अपना रीडिंग लेंस देखें →", unfollow:"अनफॉलो",
        firstTimeH:"अभी आपका पक्ष खाली है", firstTimeB:"किसी विषय या खबर को फॉलो करें, या कोई खबर सहेजें — वह यहाँ दिखेगी।",
        browse:"मुख्य खबरें देखें →"
      } : {
        title:"My Paksh", gateB:"Sign in to see your Paksh. The news itself is always open, no account needed.",
        sywlh:"Since you were last here", recentlyRead:"Recently read", following:"Following",
        saved:"Saved", seeAllSaved:"See all saved →",
        openLens:"See your Reading Lens →", unfollow:"Unfollow",
        firstTimeH:"Your Paksh is empty so far", firstTimeB:"Follow a topic or a story, or save one, and it'll show up here.",
        browse:"Browse top stories →"
      };
      if(!auth) return <SignInGate t={t} lang={lang} go={go} title={L.title} body={L.gateB} />;

      const seen=new Set(); const dedup=[];
      (readingRows||[]).forEach(r=>{ if(r.story_id && !seen.has(r.story_id)){ seen.add(r.story_id); dedup.push(r); } });
      // Phase 34 (PD-3): Continue Reading and Recently Read read the identical reading_history
      // query and only differed by which slice of it they showed (first 3 vs next 5) - there is
      // no "unfinished" signal in the data to justify two destinations. One list, one cap (8,
      // same total the two sections showed between them before).
      const recentRows=dedup.slice(0,8);
      const saved=(savedRows||[]).slice(0,4);
      // 2026-09-25 section IA: a followed section is stored in the same follows_topic table as
      // a followed raw topic, distinguished only by a "section:" prefix on the value (see
      // SectionPage/onToggleFollowSection) - split them back apart here so each renders with
      // its own correct label and links to its own real URL (/section/<slug>, not /topic/<key>).
      const followedTopicList=Array.from(followedTopics||[]).filter(x=>!x.startsWith("section:"));
      const followedSectionList=Array.from(followedTopics||[]).map(x=>x.startsWith("section:")?x.slice(8):null).filter(Boolean);
      const followedStories=followedStoryRows||[];
      const sywlh=sywlhRows||[];
      const loading=readingRows===null;
      const hasAnything=sywlh.length||recentRows.length||followedTopicList.length||followedSectionList.length||followedStories.length||saved.length;

      return (
        <PageWrap>
          <h1 className={`headline pk-text-display ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{L.title}</h1>
          {loading ? <div className={`mt-8 py-10 text-center text-[13px] ${t.tf}`}>…</div>
          : !hasAnything ? (
            <div className={`mt-8 border border-dashed p-12 text-center ${t.border}`}>
              <div className={`text-[16px] font-semibold ${t.tp} ${isHi(lang)}`}>{L.firstTimeH}</div>
              <p className={`mx-auto mt-1.5 max-w-[44ch] text-[13.5px] ${t.tf} ${readCls(lang)}`}>{L.firstTimeB}</p>
              <button onClick={()=>go("home")} className={`mt-5 border px-4 py-2 eyebrow ${t.border} ${t.ts} hover:${t.tp} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".08em"}}>{L.browse}</button>
            </div>
          ) : (
            <div className="mt-8 space-y-10">
              {/* Phase 34 (PD-3): the single reading-history destination. Keeps everything either
                  half used to show - topic, headline, bias-side tag, opened-at - as one row per
                  story instead of splitting the same query across two card treatments. No
                  completion/progress/unread state invented; opened_at is the only timestamp the
                  data actually has. */}
              {recentRows.length>0 && (
                <div>
                  <SectionTitle t={t} lang={lang}>{L.recentlyRead}</SectionTitle>
                  <div>
                    {recentRows.map((r,i)=>{ const openedTs=r.opened_at?_ts(r.opened_at):NaN;
                      return (
                      <StoryLink key={i} id={r.story_id} open={open} className={`flex w-full items-center justify-between gap-3 border-b py-3 text-left ${t.border}`}>
                        <span className="min-w-0 flex-1">
                          {r.topic && <span className={`block eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".12em"}}>{lang==="hi"?(TOPIC_HI[r.topic]||r.topic):r.topic}</span>}
                          <span className={`block truncate headline text-[14.5px] ${t.tp} ${readCls(lang)}`}>{r.title||r.story_id}</span>
                        </span>
                        <span className="shrink-0 flex flex-col items-end gap-1.5">
                          {r.side&&BIAS[r.side] && <span className="mono text-[9px] font-semibold uppercase" style={{backgroundColor:BIAS[r.side].soft,color:BIAS[r.side].color,padding:"3px 6px",letterSpacing:".04em"}}>{lbl(r.side,lang)}</span>}
                          {!isNaN(openedTs) && <span className={`mono text-[10px] ${t.tf}`}>{lang==="hi"?`${timeAgo(r.opened_at,lang)} खोली`:`Opened ${timeAgo(r.opened_at,lang)}`}</span>}
                        </span>
                      </StoryLink>
                      );
                    })}
                  </div>
                </div>
              )}

              {sywlh.length>0 && (
                <div>
                  <SectionTitle t={t} lang={lang}>{L.sywlh}</SectionTitle>
                  <div className="grid gap-4 sm:grid-cols-3">
                    {sywlh.map((c)=>(
                      <StoryLink key={c.id} id={c.id} open={open} className={`border p-3 text-left ${t.border} hover:${t.tp}`}>
                        {/* Phase 32D (Change 2): the same Eyebrow every ordinary card already uses
                            (topic + real publish time + Developing chip when applicable) - reused
                            as-is so "since you were last here" says WHEN a story changed, using
                            only facts already on the card, never an unread count. blindspot is
                            deliberately left unwired - that's a Coverage Gap concept, not a
                            Reader Memory one. */}
                        <Eyebrow topic={c.topic} created_at={c.created_at} storyline={c.storyline_id} t={t} lang={lang} />
                        <div className={`mt-1 headline text-[14.5px] leading-[1.28] lc-3 ${t.tp} ${readCls(lang)}`}>{c.headline}</div>
                      </StoryLink>
                    ))}
                  </div>
                </div>
              )}

              {(followedTopicList.length>0 || followedSectionList.length>0 || followedStories.length>0) && (
                <div>
                  <SectionTitle t={t} lang={lang}>{L.following}</SectionTitle>
                  {(followedTopicList.length>0 || followedSectionList.length>0) && (
                    <div className="flex flex-wrap gap-2">
                      {followedSectionList.map(key=>{ const enLabel=(SECTION_ORDER.find(([k])=>k===key)||[])[1]||key;
                        const slug=key.replace(/_/g,"-");
                        return (
                        <span key={"section:"+key} className={`inline-flex items-center gap-2 border px-3 py-1.5 text-[12px] font-semibold ${t.border} ${t.ts}`}>
                          <button onClick={()=>go("section/"+encodeURIComponent(slug))} className={`hover:${t.tp} ${lang==="hi"?"deva":""}`}>{lang==="hi"?(SECTION_HI[key]||enLabel):enLabel}</button>
                          <button onClick={()=>onToggleFollowTopic("section:"+key)} aria-label={L.unfollow} className={`hover:${t.blind}`}>×</button>
                        </span>
                        ); })}
                      {followedTopicList.map(tp=>(
                        <span key={tp} className={`inline-flex items-center gap-2 border px-3 py-1.5 text-[12px] font-semibold ${t.border} ${t.ts}`}>
                          <button onClick={()=>go("topic/"+encodeURIComponent(tp))} className={`hover:${t.tp} ${lang==="hi"?"deva":""}`}>{lang==="hi"?(TOPIC_HI[tp]||tp):tp}</button>
                          <button onClick={()=>onToggleFollowTopic(tp)} aria-label={L.unfollow} className={`hover:${t.blind}`}>×</button>
                        </span>
                      ))}
                    </div>
                  )}
                  {followedStories.length>0 && (
                    <div className="mt-3">
                      {followedStories.slice(0,8).map((r)=>(
                        <div key={r.story_id} className={`flex w-full items-center justify-between gap-3 border-b py-3 ${t.border}`}>
                          <StoryLink id={r.story_id} open={open} className={`min-w-0 flex-1 truncate headline text-[14.5px] text-left ${t.tp} ${readCls(lang)}`}>{r.title||r.story_id}</StoryLink>
                          <button onClick={()=>onToggleFollowStory({id:r.story_id})} className={`shrink-0 mono text-[10px] uppercase ${t.tf} hover:${t.blind}`}>{L.unfollow}</button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {saved.length>0 && (
                <div>
                  <SectionTitle t={t} lang={lang} right={<button onClick={()=>go("saved")} className={`text-[12px] font-semibold ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{L.seeAllSaved}</button>}>{L.saved}</SectionTitle>
                  <div>
                    {saved.map((r)=>(
                      <StoryLink key={r.story_id} id={r.story_id} open={open} className={`flex w-full items-center justify-between gap-3 border-b py-3 text-left ${t.border}`}>
                        <span className={`min-w-0 flex-1 truncate headline text-[14.5px] ${t.tp} ${readCls(lang)}`}>{r.title||r.story_id}</span>
                      </StoryLink>
                    ))}
                  </div>
                </div>
              )}

              <div className="pt-2">
                <button onClick={()=>go("lens")} className={`text-[12.5px] font-semibold ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{L.openLens}</button>
              </div>
            </div>
          )}
        </PageWrap>
      );
    }

    // STORYLINE timeline — how a saga developed across days. Dated thread of the linked events,
    // the current one marked. Each entry is a real event with its own bias bar; the storyline is
    // purely a chronology of coverage, it never re-computes or merges any bias count.
    function StorylineTimeline({ storyline, currentId, t, lang, open, compact }) {
      if(!storyline || !(storyline.events||[]).length) return null;
      // is_update:false entries re-report facts an earlier entry already carries (see
      // storylines.py::_is_meaningful_update) and are skipped here so they don't clutter the
      // thread — except the entry the reader is actually on, which always shows regardless.
      const evs=storyline.events.filter(ev=>ev.is_update!==false || String(ev.id)===String(currentId));
      return (
        <ol className="relative mt-4" style={{marginLeft:6}}>
          <span style={{position:"absolute",left:0,top:4,bottom:4,width:2,background:t.line}}/>
          {evs.map((ev)=>{ const cur=String(ev.id)===String(currentId);
            const lc=ev.lean_counts||{left:0,center:0,right:0};
            const title=(lang==="hi"&&ev.title_hi)?ev.title_hi:ev.title;
            return (
              <li key={ev.id} className="relative pb-5" style={{paddingLeft:22}}>
                <span style={{position:"absolute",left:-3,top:5,width:9,height:9,borderRadius:9,background:cur?t.ink:(t.gap||"#F4F1EA"),border:`2px solid ${t.ink}`}}/>
                <div className={`mono text-[10px] uppercase tracking-[0.1em] ${t.tf} ${lang==="hi"?"deva":""}`}>{absDate(ev.date,lang)||timeAgo(ev.date,lang)}</div>
                {cur
                  ? <div className={`headline mt-1 text-[15px] ${t.tp} ${readCls(lang)}`} style={{lineHeight:1.3}}>{title} <span className={`mono text-[9px] uppercase tracking-wide ${t.blind}`}>· {lang==="hi"?"यह खबर":"this story"}</span></div>
                  : <a href={"/story/"+encodeURIComponent(ev.id)} onClick={e=>{ if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return; e.preventDefault(); open&&open(ev.id); }} className={`block no-underline group cursor-pointer mt-1 headline text-[15px] ${t.ts} ${readCls(lang)} group-hover:underline decoration-1 underline-offset-2`} style={{lineHeight:1.3}}>{title}</a>}
                {/* 6.3B.8: BiasPill instead of BiasSegments (hatch) - shared with StoryPage's
                    "How this developed" section, so this fix reaches both surfaces. */}
                {!compact && (lc.left+lc.center+lc.right)>0 && <div className="mt-2 w-36"><BiasPill counts={lc} t={t} lang={lang} h={6} /></div>}
              </li>
            );
          })}
        </ol>
      );
    }
    // STORYLINE page (/storyline/:id) — the whole saga: header + the full dated thread.
    // The index is lean (no events), so fetch the full per-saga file on open; `lean` gives an
    // instant header while it loads.
    function StorylinePage({ id, lean, t, lang, open, go }) {
      const [storyline,setStoryline]=useState(lean||null);
      const [loaded,setLoaded]=useState(!!lean);
      useEffect(()=>{ let live=true; if(!id) return; setStoryline(lean||null); setLoaded(!!lean);
        apiGet("storylines/"+id).then(s=>{ if(live){ setStoryline(s); setLoaded(true); } }).catch(()=>{ if(live){ setLoaded(true); if(!lean) setStoryline(null); } });
        return ()=>{live=false;}; },[id]);
      const L = lang==="hi"
        ? { eyebrow:tx(lang,"","कई दिनों की खबर"), updates:"अपडेट", note:"यह एक ‘स्टोरीलाइन’ है, समय के साथ इसी घटनाक्रम पर आई अलग-अलग खबरों की कड़ी। हर कड़ी अपनी अलग बायस बार रखती है, स्टोरीलाइन सिर्फ़ क्रम दिखाती है, कोई गिनती दोबारा नहीं जोड़ती।", missing:"यह स्टोरीलाइन नहीं मिली।" }
        : { eyebrow:hoursOld((lean||{}).updated_at||(lean||{}).end)<=DEVELOPING_HOURS?"Developing story":"Story over time", updates:"updates", note:"A storyline is a thread of separate stories about the same developing saga over time. Each entry keeps its own bias bar; the storyline only orders them, it never re-counts anything.", missing:"That storyline wasn't found." };
      // 6.3B.8: back/eyebrow moved to the masthead (Masthead treats "storyline" as a reading
      // route now, same as story/blindspot) - this body starts directly with the headline.
      // Distinguishes genuinely-not-found (loaded, no data) from still-fetching (no `lean` and
      // the per-saga file hasn't resolved yet), so a real 404 never flashes during a normal load.
      if(!storyline) {
        if(!loaded) return (
          <div className="mx-auto max-w-[840px] px-4 sm:px-8 py-10">
            <div className="skel h-3 w-32 mb-3"/><div className="skel h-9 w-full mb-2"/><div className="skel h-9 w-2/3 mb-6"/>
            <div className="skel h-16 w-full"/>
          </div>
        );
        return <div className={`mx-auto max-w-[840px] px-4 sm:px-8 py-16 text-center ${t.tf} ${isHi(lang)}`}>{L.missing}</div>;
      }
      const title=(lang==="hi"&&storyline.title_hi)?storyline.title_hi:storyline.title;
      const tp=lang==="hi"?(TOPIC_HI[storyline.topic]||storyline.topic):storyline.topic;
      return (
        <div className="mx-auto max-w-[840px] px-4 sm:px-8 py-10">
          <div className={`eyebrow ${t.blind} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".16em"}}>{L.eyebrow}{tp?` · ${tp}`:""}</div>
          <h1 className={`headline mt-2 text-[26px] sm:text-[34px] ${t.tp} ${readCls(lang)}`} style={{letterSpacing:lang==="hi"?0:"-0.018em"}}>{title}</h1>
          <div className={`mt-2 mono text-[11px] ${t.tf} ${lang==="hi"?"deva":""}`}>{storyline.n_updates??storyline.n_events} {L.updates} · {absDate(storyline.start,lang)} → {absDate(storyline.end,lang)}</div>
          {/* PAKSH 3.3: moved above the timeline (was below it) - a first-time reader should
              know what a storyline IS before parsing a dated list of entries, not after. */}
          <p className={`mt-4 text-[12px] leading-[1.6] ${t.tf} ${isHi(lang)}`}>{L.note}</p>
          <div className="mt-4"><ShareRow path={"/storyline/"+encodeURIComponent(id)} title={title} t={t} lang={lang} /></div>
          <div className="mt-6"><StorylineTimeline storyline={storyline} t={t} lang={lang} open={open} /></div>
        </div>
      );
    }
    // "Developing" chip — marks a story that belongs to a saga thread (Eyebrow + story header).
    // Paksh 7A: the ◇ marker now carries t.dev (the indigo "developing/ongoing" accent) instead
    // of the generic muted tone - same colour-the-marker-only pattern DevelopingRail already
    // uses one component away (its own ◇ update marker), just not previously applied here too.
    function DevelopingChip({ t, lang }) {
      return <span className={`inline-flex items-center gap-1 mono text-[9px] font-bold uppercase tracking-[0.12em] ${t.ts}`} style={{padding:"2px 6px",border:`1px solid ${t.line}`}}><span aria-hidden="true" className={t.dev}>◇</span>{lang==="hi"?"विकसित होती":"Developing"}</span>;
    }

    /* ---------------- routing + app ---------------- */
    function parsePath(){
      const p=(typeof window!=="undefined"?(window.location.pathname||"/"):"/");
      const seg=p.split("/").filter(Boolean);
      if(seg[0]==="story"&&seg[1]) return {view:"story", id:decodeURIComponent(seg[1])};
      if(seg[0]==="topic"&&seg[1]) return {view:"topic", topic:decodeURIComponent(seg[1])};
      if(seg[0]==="section"&&seg[1]) return {view:"section", slug:decodeURIComponent(seg[1])};
      if(seg[0]==="source"&&seg[1]&&seg.length===2) return {view:"source", id:decodeURIComponent(seg[1])};
      if(seg[0]==="storyline"&&seg[1]) return {view:"storyline", id:decodeURIComponent(seg[1])};
      if(seg.length===0) return {view:"home"};
      // /search?q=... carries its query in the URL (shareable, bookmarkable, survives a
      // hard reload or a direct link) rather than only in in-memory React state - the App
      // component reads `q` here and syncs it into the shared query state on arrival.
      if(seg.length===1 && seg[0]==="search"){
        const qs=new URLSearchParams((typeof window!=="undefined"?window.location.search:"")||"");
        return {view:"search", q:qs.get("q")||""};
      }
      if(seg.length===1 && ["blindspot","topics","all-topics","sources","about","contact","privacy","support","login","settings","account","saved","lens","storylines","my-paksh"].includes(seg[0])) return {view:seg[0]};
      return {view:"404"};
    }
    // First-run onboarding: a reading-language ask + four one-line explainers of how to read
    // Paksh (the bias bar, coverage gaps, publisher-not-article, bilingual). Shown once, then
    // remembered in localStorage ("paksh-onboarded"). Dismissable at any step.
    // 2026-09-25 onboarding hardening: SECTION_ORDER mirrors section_rank.py's SECTIONS dict
    // (key + exact English label) so this step never depends on sections.json having loaded
    // yet, and never drifts from the 13 curated sections that are actually live.
    const SECTION_ORDER = [
      ["india","India"], ["politics_policy","Politics & Policy"], ["economy","Economy"],
      ["finance_markets","Finance & Markets"], ["defence_security","Defence & Security"],
      ["technology","Technology"], ["india_world","India & World"], ["world","World"],
      ["society","Society"], ["health","Health"], ["science_space","Science & Space"],
      ["sports","Sports"], ["culture_entertainment","Culture & Entertainment"],
    ];
    function Onboarding({ t, lang, setLang, onDone, interests, onToggleInterest, auth, go }) {
      const [step,setStep]=useState(0);
      // Account prompt (G-onboarding): shown after interests, ONLY for a guest - an already
      // signed-in reader (rare but real: "first visit" on a device where they'd already signed
      // in before onboarding ran) has nothing to be prompted for, so their Continue/Get-started
      // press finishes onboarding directly, exactly as it always did.
      const [showAcct,setShowAcct]=useState(false);
      const LAST_STEP=5;
      const dlg=useRef(null); useDialog(dlg,()=>onDone());
      const steps = lang==="hi" ? [
        {k:"बायस बार", b:"कितने आउटलेट वाम, केंद्र या दक्षिण झुके हैं — एक प्रकाशक, एक वोट।"},
        {k:"कवरेज का अंतर", b:"जब एक पक्ष कवर करे और दूसरा न करे, पक्ष उसे चिह्नित करता है।"},
        {k:"झुकाव प्रकाशन का", b:"हर आउटलेट का झुकाव संपादक तय करते हैं, कोई एल्गोरिद्म नहीं।"},
        {k:"द्विभाषी", b:"हर खबर अंग्रेज़ी और हिंदी में। कभी भी भाषा बदलें।"},
      ] : [
        {k:"The bias bar", b:"Counts how many outlets lean Left, Centre or Right — one publisher, one vote."},
        {k:"Coverage gaps", b:"Flagged when one side covers a story and the other doesn't."},
        {k:"Lean is the publisher's", b:"Set by editors for each outlet, never guessed by an algorithm."},
        {k:"Bilingual", b:"Every story in English and Hindi. Switch anytime."},
      ];
      const L = lang==="hi"
        ? { welcome:"पक्ष में आपका स्वागत है", pick:"पढ़ने की भाषा चुनें", next:"आगे", start:"शुरू करें", skip:"छोड़ें",
            interestsH:"फ़ॉलो करने के लिए सेक्शन चुनें", interestsB:"खाता बनाने पर ये आपके होमपेज पर “आपके लिए” चुनाव तय करेंगे। अभी छोड़ना ठीक है, आपकी पसंद सुरक्षित रहेगी।", interestsHint:"3-8 चुनने का सुझाव",
            acctTitle:"पक्ष को अपना बनाएं", acctBody:"खाता बनाने पर आप विषय फ़ॉलो कर सकते हैं, खबरें सहेज सकते हैं, और अपनी पसंद हर डिवाइस पर रख सकते हैं।",
            acctPrimary:"खाता बनाएं / साइन इन करें", acctSecondary:"बिना खाते के जारी रखें" }
        : { welcome:"Welcome to Paksh", pick:"Choose your reading language", next:"Next", start:"Get started", skip:"Skip",
            interestsH:"Pick sections to follow", interestsB:"These shape your “For you” picks once you have an account. Skip is fine — we'll keep your choices either way.", interestsHint:"3-8 is a good start",
            acctTitle:"Make Paksh yours", acctBody:"Create an account to follow topics, save stories, and keep your interests across devices.",
            acctPrimary:"Create account / Sign in", acctSecondary:"Continue without account" };
      const done=()=>onDone();
      const continueFromInterests=()=>{ if(auth){ done(); } else { setShowAcct(true); } };
      const createAccount=()=>{ done(); go&&go("login"); };
      return (
        <div className="fixed inset-0 z-[60] flex items-end justify-center p-0 sm:items-center sm:p-4" style={{background:"rgba(21,20,15,0.55)"}}>
          <div ref={dlg} role="dialog" aria-modal="true" aria-label={tx(lang,"Set up Paksh","पक्ष सेट करें")} tabIndex={-1} className={`pk-sheet w-full max-w-[460px] border-t sm:border ${t.surface} ${t.border}`} style={{boxShadow:"0 -8px 40px rgba(0,0,0,0.30)"}}>
            <div className="flex items-center justify-between px-5 pt-4">
              <span className="mono text-[10px] uppercase tracking-[0.16em]" style={{color:"#75442E"}}>{showAcct?(lang==="hi"?"खाता":"Account"):step===0?(lang==="hi"?"आपका स्वागत है":"Welcome"):`${lang==="hi"?"चरण":"Step"} ${step} ${lang==="hi"?"/":"of"} ${LAST_STEP}`}</span>
              {!showAcct && <button onClick={done} className={`mono text-[11px] uppercase tracking-wide ${t.tf} hover:${t.tp} ${lang==="hi"?"deva":""}`}>{L.skip}</button>}
            </div>
            {showAcct ? (
              <div className="px-5 pb-5 pt-3">
                <h2 className={`headline mt-1 text-[21px] ${t.tp} ${readCls(lang)}`}>{L.acctTitle}</h2>
                <p className={`mt-2.5 text-[14px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.6}}>{L.acctBody}</p>
              </div>
            ) : step===0 ? (
              <div className="px-5 pb-5 pt-4 text-center">
                <div className={`brand-hi text-[46px] leading-none ${t.tp}`}>पक्ष</div>
                <div className={`mt-2 eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".18em"}}>{lang==="hi"?"समाचार, संदर्भ के साथ।":"News, with context."}</div>
                <div className={`mt-5 eyebrow ${t.tf} ${lang==="hi"?"deva":""}`} style={{letterSpacing:lang==="hi"?0:".14em"}}>{L.pick}</div>
                <div className="mt-3 grid grid-cols-2 gap-3">
                  {[["en","English"],["hi","हिंदी"]].map(([k,label])=>(
                    <button key={k} onClick={()=>{ setLang(k); }} className={`border px-4 py-3 text-[15px] font-semibold ${lang===k?`${t.cta} ${t.ctaT} border-transparent`:`${t.border} ${t.ts} hover:${t.tp}`} ${k==="hi"?"deva":""}`}>{label}</button>
                  ))}
                </div>
              </div>
            ) : step===LAST_STEP ? (
              <div className="px-5 pb-5 pt-3">
                <h2 className={`headline mt-1 text-[21px] ${t.tp} ${readCls(lang)}`}>{L.interestsH}</h2>
                <p className={`mt-1.5 text-[13.5px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.6}}>{L.interestsB}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {SECTION_ORDER.map(([k,enLabel])=>{ const on=(interests||[]).includes(k);
                    return <button key={k} onClick={()=>onToggleInterest(k)} className={`border px-3 py-1.5 text-[12.5px] font-semibold ${on?`${t.cta} ${t.ctaT} border-transparent`:`${t.border} ${t.ts} hover:${t.tp}`} ${lang==="hi"?"deva":""}`}>{lang==="hi"?(SECTION_HI[k]||enLabel):enLabel}</button>; })}
                </div>
                {/* Phase 32D (Change 4): live, uncapped count - no maximum is enforced anywhere
                    in onToggleInterest, and this doesn't add one; it just stops the hint from
                    being static text. */}
                <p className={`mt-3 text-[11.5px] ${t.tf} ${isHi(lang)}`}>{lang==="hi"?`${(interests||[]).length} चुने गए · ${L.interestsHint}`:`${(interests||[]).length} selected · ${L.interestsHint}`}</p>
              </div>
            ) : (
              <div className="px-5 pb-5 pt-3">
                <h2 className={`headline mt-1 text-[21px] ${t.tp} ${readCls(lang)}`}>{steps[step-1].k}</h2>
                <p className={`mt-2 text-[14.5px] ${t.ts} ${readCls(lang)}`} style={{lineHeight:lang==="hi"?1.75:1.6}}>{steps[step-1].b}</p>
              </div>
            )}
            {showAcct ? (
              <div className={`flex flex-col gap-2 border-t px-5 py-3 ${t.border}`}>
                <button onClick={createAccount} className={`border border-transparent px-5 py-2.5 text-[13px] font-semibold ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{L.acctPrimary}</button>
                <button onClick={done} className={`px-5 py-2 text-[13px] font-semibold ${t.ts} hover:${t.tp} ${isHi(lang)}`}>{L.acctSecondary}</button>
              </div>
            ) : (
              <div className={`flex items-center justify-between border-t px-5 py-3 ${t.border}`}>
                <div className="flex gap-1.5">{[0,1,2,3,4,5].map(i=><span key={i} style={{width:6,height:6,borderRadius:0,background:i===step?t.ink:t.line}}/>)}</div>
                <button onClick={()=> step<LAST_STEP?setStep(step+1):continueFromInterests()} className={`border border-transparent px-5 py-2 text-[13px] font-semibold ${t.cta} ${t.ctaT} ${isHi(lang)}`}>{step<LAST_STEP?L.next:L.start}</button>
              </div>
            )}
          </div>
        </div>
      );
    }

    // Consent gate. Nothing is tracked until the visitor accepts here; "Decline" is honoured
    // for the whole session and remembered. Copy is deliberately plain about what's collected.
    function ConsentBanner({ t, lang, onChoose, onChooseAds, needAnalytics, needAds, go }) {
      const L = lang==="hi" ? {
        text:"क्या हम विज़िट गिन सकते हैं? बिना कुकी, गुमनाम, और कोई विज्ञापन-ट्रैकिंग नहीं।",
        adText:"विज्ञापन (वैकल्पिक): पक्ष को चलाने के लिए Google के विज्ञापन दिखाए जा सकते हैं। Google विज्ञापन दिखाने और नापने के लिए कुकी का उपयोग कर सकता है, दूसरी साइटों पर भी। आप मना करेंगे तो कोई विज्ञापन नेटवर्क लोड नहीं होगा।",
        accept:"स्वीकार करें", decline:"मना करें", allowAds:"विज्ञापन की अनुमति दें", noAds:"विज्ञापन नहीं", more:"गोपनीयता"
      } : {
        text:"May we count visits? Cookieless and anonymous, with no ad tracking.",
        adText:"Ads (optional): to help fund Paksh we may show Google ads. Google can use cookies to show and measure ads, including across other sites. If you decline, no ad network is loaded.",
        accept:"Accept", decline:"Decline", allowAds:"Allow ads", noAds:"No ads", more:"Privacy"
      };
      const btnNo = `border px-3.5 py-1.5 text-[12.5px] font-semibold ${t.border} ${t.ts} hover:${t.tp} ${isHi(lang)}`;
      const btnYes = `px-3.5 py-1.5 text-[12.5px] font-semibold ${t.cta} ${t.ctaT} ${isHi(lang)}`;
      return (
        <div className="fixed inset-x-0 bottom-16 z-50 px-4 md:bottom-4" role="region" aria-label={lang==="hi"?"सहमति":"Consent choices"}>
          <div className={`mx-auto flex max-w-2xl flex-col gap-3 border px-4 py-2.5 ${t.surface} ${t.border}`} style={{boxShadow:"0 6px 24px rgba(0,0,0,0.18)"}}>
            {needAnalytics && (
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <p className={`text-[12.5px] leading-[1.55] ${t.ts} ${isHi(lang)}`}>{L.text} <button onClick={()=>go("privacy")} className={`underline underline-offset-2 ${t.tf} hover:${t.tp}`}>{L.more}</button></p>
                <div className="flex shrink-0 gap-2">
                  <button onClick={()=>onChoose("denied")} className={btnNo}>{L.decline}</button>
                  <button onClick={()=>onChoose("granted")} className={btnYes}>{L.accept}</button>
                </div>
              </div>
            )}
            {needAds && (
              <div className={`flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-4 ${needAnalytics?"border-t pt-4":""} ${t.border}`}>
                <p className={`text-[12.5px] leading-[1.55] ${t.ts} ${isHi(lang)}`}>{L.adText}{!needAnalytics && <> <button onClick={()=>go("privacy")} className={`underline underline-offset-2 ${t.tf} hover:${t.tp}`}>{L.more}</button></>}</p>
                <div className="flex shrink-0 gap-2">
                  <button onClick={()=>onChooseAds("denied")} className={btnNo}>{L.noAds}</button>
                  <button onClick={()=>onChooseAds("granted")} className={btnYes}>{L.allowAds}</button>
                </div>
              </div>
            )}
          </div>
        </div>
      );
    }

    // The two Hindi views. Buttons, not tabs: they filter the page below and do not open a different one.
    function HindiScope({ t, value, onChange }) {
      const opts=[["all","सभी खबरें","सभी खबरें, हिंदी शीर्षक और सारांश के साथ। मूल रिपोर्टें अपनी-अपनी भाषा में खुलती हैं।"],
        ["media","हिंदी मीडिया","वे खबरें जिनकी ज़्यादातर रिपोर्टें हिंदी भाषा के प्रकाशनों की हैं।"]];
      return (
        <div className="mx-auto max-w-[1240px] px-4 sm:px-10 pt-4 deva" lang="hi">
          <div role="group" aria-label="कौन-सी खबरें दिखें" className="flex flex-wrap items-center gap-x-5 gap-y-1">
            {opts.map(([k,label])=>{ const on=value===k; return <button key={k} aria-pressed={on} onClick={()=>onChange(k)} className={`text-[15px] ${on?`font-semibold ${t.tp}`:t.ts}`} style={{minHeight:40,borderBottom:`2px solid ${on?"#15140F":"transparent"}`}}>{label}</button>; })}
            <p className={`text-[12.5px] ${t.tf}`} style={{lineHeight:1.6}}>{(opts.find(o=>o[0]===value)||opts[0])[2]}</p>
          </div>
        </div>
      );
    }

    function PakshApp() {
      const [route,setRoute]=useState(parsePath());
      // Default reading language: a remembered choice (set in Settings), else English.
      // Order: a shared ?lang= link, then a saved choice, then a browser set to Hindi, then English.
      const [lang,setLang]=useState(()=>{ try{ const u=new URLSearchParams(window.location.search).get("lang"); if(u==="hi"||u==="en") return u;
        const s=localStorage.getItem("paksh-lang"); if(s==="hi"||s==="en") return s; return /^hi\b/i.test(navigator.language||"")?"hi":"en"; }catch(e){ return "en"; } });
      useEffect(()=>{ document.documentElement.lang=lang; },[lang]);
      const [hiScope,setHiScopeState]=useState(()=>{ try{ const u=new URLSearchParams(window.location.search).get("feed"); if(u==="hindi-media") return "media"; if(u==="all") return "all";
        return localStorage.getItem("paksh-hindi-feed")==="media"?"media":"all"; }catch(e){ return "all"; } });
      const setHiScope=(v)=>{ setHiScopeState(v); try{ localStorage.setItem("paksh-hindi-feed",v);
        const u=new URL(window.location.href); if(v==="media"){ u.searchParams.set("lang","hi"); u.searchParams.set("feed","hindi-media"); } else { u.searchParams.delete("feed"); }
        window.history.replaceState(null,"",u.pathname+u.search+u.hash); }catch(e){} };
      const [setup,setSetup]=useState(false);   // the welcome steps open only when a reader asks for them
      // Account session (Supabase, direct REST) + accessibility prefs. Accessibility is applied
      // to <html> for guests too (news is never gated); it's mirrored to the profile when signed in.
      const [auth,setAuth]=useState(null);
      const [a11y,setA11yState]=useState(readA11y);
      const [savedIds,setSavedIds]=useState(()=>new Set());   // story_ids the user has clipped
      const [savedRows,setSavedRows]=useState(null);          // full saved list for the Saved page
      const [followedTopics,setFollowedTopics]=useState(()=>new Set());   // Phase 31: topics the user follows
      const [followedStories,setFollowedStories]=useState(()=>new Set()); // Phase 31: story_ids the user follows
      const [followedStoryRows,setFollowedStoryRows]=useState(null); // Phase 31: full rows (title/topic) for My Paksh
      const [lensStats,setLensStats]=useState({topics:[],sides:{left:0,center:0,right:0},total:0}); // reading summary → feed/gaps personalization
      const [onboard,setOnboard]=useState(()=>{ try{ return !localStorage.getItem("paksh-onboarded"); }catch(e){ return false; } });
      const [interests,setInterestsState]=useState(readInterests); // Phase 31 (G5): onboarding topic picks
      const [query,setQuery]=useState("");
      const [data,setData]=useState(_boot.ready||{events:[],blindspots:[],gaps:{left:[],right:[],agg:{}},topics:[],sources:[],summary:{},storylines:[],sections:[],freshness:{},failed:false});
      const [detail,setDetail]=useState(_boot.detail);
      // Coverage Gaps: blindspots.json carries only a 40-per-column teaser list (loaded on every page).
      // The Coverage Gaps page needs EVERY gap its own header counts, so it fetches the complete,
      // identically-ranked list once, on first visit. null = not requested, "error" = keep the teaser.
      const [gapsAll,setGapsAll]=useState(null);
      useEffect(()=>{
        if(route.view!=="blindspot" || gapsAll!==null) return;
        setGapsAll("loading");
        apiGet("blindspots-all").then(g=>setGapsAll({left:g.left_heavier||[],right:g.right_heavier||[]})).catch(()=>setGapsAll("error"));
      },[route.view,gapsAll]);
      // Search reads a compact index (headlines, topics, counts); a Topic page reads its own file. The full
      // archive is the fallback for both, and what "search older summaries" loads on request.
      const [searchIndex,setSearchIndex]=useState(null), [deepSearch,setDeepSearch]=useState(false), [topicRows,setTopicRows]=useState(()=>{ const b=_boot.topic; return b&&b.file?{[b.name]:b.file.events||[]}:{}; });
      useEffect(()=>{ if(route.view!=="search"||searchIndex!==null||!(query||"").trim()) return; setSearchIndex("loading");
        const shape=(x)=>(x.rows||[]).map(r=>({id:r[0],title:r[1],title_hi:r[2],topic:r[3],region:r[4],lang:r[5],published_at:r[6],lean_counts:{left:r[7][0],center:r[7][1],right:r[7][2]},international:r[7][3],outlets:r[8]}));
        (_boot.search||apiGet("search-index")).then(x=>{ _boot.search=null; setSearchIndex({outlets:x.outlets||[],events:shape(x),older:x.older?"loading":"done"});
          if(x.older) apiGet("search-index-older").then(y=>setSearchIndex(i=>({...i,events:i.events.concat(shape(y)),older:"done"}))).catch(()=>setSearchIndex(i=>({...i,older:"error"}))); }).catch(()=>setSearchIndex("error")); },[route.view,query,searchIndex]);
      useEffect(()=>{ const n=route.view==="topic"&&route.topic; if(!n||topicRows[n]) return; setTopicRows(x=>({...x,[n]:"loading"}));
        const early=_boot.topic&&_boot.topic.name===n?_boot.topic.rows:null; _boot.topic=null;
        (early||apiGet("topics/"+topicSlug(n))).then(d=>{ setTopicRows(x=>({...x,[n]:d.events||[]})); setTopicInfo(x=>({...x,[n]:{counts:d.counts||null,more:!!d.more}})); }).catch(()=>setTopicRows(x=>({...x,[n]:"error"}))); },[route.view,route.topic,topicRows]);
      // A topic opens with its newest 60 stories. The rest (megabytes for a big topic) come when the reader asks for more.
      const [topicInfo,setTopicInfo]=useState(()=>{ const b=_boot.topic; return b&&b.file?{[b.name]:{counts:b.file.counts||null,more:!!b.file.more}}:{}; });
      const loadWholeTopic=(n)=>{ const i=topicInfo[n]; if(!i||!i.more) return; setTopicInfo(x=>({...x,[n]:{...i,more:false,loading:true}}));
        apiGet("topics/"+topicSlug(n)+"-all").then(d=>{ setTopicRows(x=>({...x,[n]:d.events||[]})); setTopicInfo(x=>({...x,[n]:{...i,more:false}})); }).catch(()=>setTopicInfo(x=>({...x,[n]:{...i,more:true}}))); };
      const [archive,setArchive]=useState(null);   // older events, lazy-loaded for search/topic browsing
      const [ready,setReady]=useState(!!_boot.ready);
      const [consent,setConsent]=useState(consentState);   // "" undecided | "granted" | "denied"
      const [adsConsent,setAdsConsent]=useState(adsConsentState);   // advertising: its own choice, "" until the visitor decides

      useEffect(()=>{ if(_boot.ready) return; (_boot.data||loadAll(!NEEDS_FULL.includes(route.view))).then(d=>{ setData(d); setReady(true); }); },[]);
      const fullWanted=ready&&data.partial&&!data.failed&&(route.view!=="search"||Array.isArray((searchIndex||{}).events)||searchIndex==="error"||!(query||"").trim());
      useEffect(()=>{ if(!fullWanted) return; let live=true; const id=setTimeout(()=>apiGet("events").then(e=>{ if(live) setData(d=>({...d,partial:false,events:e.events||d.events})); }).catch(()=>{ if(live&&NEEDS_FULL.includes(route.view)) setData(d=>({...d,failed:true})); }), NEEDS_FULL.includes(route.view)?0:1200);
        return ()=>{ live=false; clearTimeout(id); }; },[fullWanted,route.view]);
      // Load cookieless Vercel Web Analytics ONLY after the visitor accepts. Denied/undecided
      // visitors get zero analytics script and zero beacons.
      useEffect(()=>{ if(consent==="granted") loadVercelAnalytics(); },[consent]);
      // Google AdSense: injected ONLY after an explicit "granted" for advertising. Undecided/denied
      // visitors never load the ad network (no script, no cookies, no requests to Google).
      useEffect(()=>{ if(adsConsent==="granted") loadAdSense(); },[adsConsent]);
      useEffect(()=>{ const on=()=>setRoute(parsePath()); window.addEventListener("popstate",on); return ()=>window.removeEventListener("popstate",on); },[]);
      // Arriving at /search?q=... (a direct link, a hard reload, or Back/Forward restoring a
      // different query) must populate the shared query state immediately - otherwise the
      // reader lands on an empty search box next to a query sitting unused in the address bar,
      // and has to type it again. One-way sync only (route -> query): SearchPage's own typing
      // mirrors the other direction straight to the URL via replaceState, so there's no loop.
      useEffect(()=>{ if(route.view==="search" && typeof route.q==="string" && route.q!==query) setQuery(route.q); },[route.view,route.q]);
      // 6.3B.5/6.3B.10: light-mode background hardcoded here (independent of TOKENS.light.bg /
      // styles.css's own body{} rule - this JS inline style wins over both). Dark mode is
      // retired, so this now just sets the paper-white canvas once, no theme branching, no
      // `.dark` class, no localStorage theme write.
      useEffect(()=>{ document.body.style.backgroundColor="#F8F7F2"; },[]);
      useEffect(()=>{ window.scrollTo(0,0); if(route.view==="story"&&route.id&&!detail[route.id]){ apiGet("events/"+route.id).then(full=>setDetail(d=>({...d,[route.id]:full}))).catch(()=>{ const archiveEvents=Array.isArray(archive)?archive:[]; const f=(data.events||[]).concat(data.blindspots||[]).concat(archiveEvents).find(x=>String(x.id)===String(route.id)); setDetail(d=>({...d,[route.id]:f||STORY_NOT_FOUND})); }); } },[route,data,archive]);
      // events.json is capped to recent stories for a light first paint; the older tail lives in
      // events-archive.json and is fetched ONCE, either the first time the user browses beyond
      // the feed (a Topic / Sections/Topics index) or the first time they actually type a search
      // query - landing on /search with an empty box does NOT fetch it (Paksh 18B). "loading"/
      // "error" string sentinels (instead of leaving archive silently stuck at [] forever on
      // failure) let both the archive-consumers below and SearchPage tell "still fetching" and
      // "fetch failed" apart from "fetched, genuinely nothing more" - see allEvents below and
      // searchStatus further down.
      useEffect(()=>{
        if(archive!==null) return;
        const wantsArchive=topicRows[route.topic]==="error" || deepSearch || (route.view==="search" && searchIndex==="error");
        if(!wantsArchive) return;
        setArchive("loading");
        apiGet("events-archive").then(a=>setArchive(a.events||[])).catch(()=>setArchive("error"));
      },[route.view,route.topic,archive,topicRows,deepSearch,searchIndex]);
      // debouncedQuery/searchStatus/searchRows (client-side search over allEvents) are defined
      // further below, once allEvents itself exists - see the Paksh 18B comment there.

      // Apply accessibility to <html> immediately and whenever it changes (so every page reflects it).
      useEffect(()=>{ applyA11y(a11y); },[a11y]);
      // Restore a signed-in session on load (refreshes the token if needed); then pull the
      // account's saved prefs (accessibility + default language) and merge them in.
      useEffect(()=>{ if(!authOn()) return;
        // First honour a magic-link / email-confirm redirect (tokens in the URL), then fall back
        // to a stored session. Either way, hydrate prefs + saved + lens for cross-device continuity.
        authSessionFromUrl().then(()=>authEnsure()).then(s=>{ if(!s){ setAuth(null); return; } setAuth(s);
          loadPrefs().then(p=>{ if(!p) return;
            if(p.a11y) setA11yState(prev=>{ const merged=Object.assign({}, prev, p.a11y); writeA11y(merged); return merged; });
            if(p.lang==="en"||p.lang==="hi") setLang(p.lang);
            // Phase 31 (G5): the account is the source of truth once it has interests saved;
            // otherwise, a guest's local picks (made before this sign-in) migrate up once.
            if(Array.isArray(p.interests) && p.interests.length){ setInterestsState(p.interests); writeInterests(p.interests); }
            else { const local=readInterests(); if(local.length) savePrefsRemote({ interests:local }); }
            // G-onboarding: a returning authenticated reader on a device that never ran
            // onboarding locally (new browser/device) must not be re-onboarded just because
            // THIS device's localStorage is empty - the account itself already says so.
            if(p.onboarded){ try{ localStorage.setItem("paksh-onboarded","1"); }catch(e){} setOnboard(false); }
          });
          refreshSaved(); refreshLens(); refreshFollows(); }).catch(()=>setAuth(null)); },[]);
      // Pull the saved list (ids for button state + rows for the Saved page).
      const refreshSaved=()=>{ listSaved().then(rows=>{ rows=rows||[]; setSavedRows(rows); setSavedIds(new Set(rows.map(r=>String(r.story_id)))); }).catch(()=>{ setSavedRows([]); }); };
      // Pull the follow lists (Phase 31) - button state on StoryPage/TopicPage, and the
      // Following section on My Paksh. Best-effort like refreshSaved: a failure here must
      // never block editorial content, so it just leaves the sets as they were.
      const refreshFollows=()=>{
        listFollowedTopics().then(rows=>setFollowedTopics(new Set((rows||[]).map(r=>r.topic)))).catch(()=>{});
        listFollowedStories().then(rows=>{ rows=rows||[]; setFollowedStoryRows(rows); setFollowedStories(new Set(rows.map(r=>String(r.story_id)))); }).catch(()=>{ setFollowedStoryRows([]); });
      };
      // Summarise the reader's last-30-day history (top topics + lean split) for the transparent
      // personalization rails on the feed and Coverage Gaps. Never changes ranking or the bias bar.
      const refreshLens=()=>{ if(!authOn()||!_uid()){ setLensStats({topics:[],sides:{left:0,center:0,right:0},total:0}); return; }
        listReading(30).then(rows=>{ rows=rows||[]; const sides={left:0,center:0,right:0}; const tc={};
          rows.forEach(r=>{ if(sides[r.side]!=null)sides[r.side]++; if(r.topic)tc[r.topic]=(tc[r.topic]||0)+1; });
          setLensStats({ topics:Object.keys(tc).sort((a,b)=>tc[b]-tc[a]), sides, total:rows.length }); }).catch(()=>{}); };
      // Record every opened story into the Reading Lens (signed-in only; best-effort).
      useEffect(()=>{ if(route.view==="story"&&route.id&&auth&&detail[route.id]&&detail[route.id]!==STORY_NOT_FOUND){ recordRead(toCard(detail[route.id],lang)); } },[route.view,route.id,auth,detail]);

      const t=TOKENS.light;
      const nav=(path)=>{ const cur=window.location.pathname+window.location.search; if(cur!==path){ window.history.pushState(null,"",path); } setRoute(parsePath()); };
      const go=(v)=> nav(v==="home"?"/":"/"+v);
      const open=(id)=>{ track("story_open",{device:deviceClass()}); nav("/story/"+encodeURIComponent(id)); };
      const goTopic=(tp)=> nav("/topic/"+encodeURIComponent(tp));
      const goSection=(slug)=> nav("/section/"+encodeURIComponent(slug));
      const goStoryline=(id)=> nav("/storyline/"+encodeURIComponent(id));
      const goStorylines=()=> nav("/storylines");
      const chooseLang=(l)=>{ track("lang_switch",{to:l}); setLang(l); try{ localStorage.setItem("paksh-lang",l); }catch(e){} if(auth) savePrefsRemote({ lang:l }); };
      // Accessibility setter: update state, persist locally (applies for everyone), sync to the account.
      const setA11y=(p)=>{ setA11yState(p); writeA11y(p); if(auth) savePrefsRemote({ a11y:p }); };
      const onAuthed=(s)=>{ setAuth(s); track("sign_in",{}); loadPrefs().then(p=>{ if(p&&p.a11y){ const merged=Object.assign({},a11y,p.a11y); setA11yState(merged); writeA11y(merged); } if(p&&(p.lang==="en"||p.lang==="hi")) setLang(p.lang);
          if(p&&Array.isArray(p.interests)&&p.interests.length){ setInterestsState(p.interests); writeInterests(p.interests); }
          else { const local=readInterests(); if(local.length) savePrefsRemote({ interests:local }); }
        }); refreshSaved(); refreshLens(); refreshFollows();
        // G-onboarding: replay a guest's Follow/Save attempt that sent them here (see
        // writePendingAction in toggleSave/toggleFollowTopic/toggleFollowStory above) - reusing
        // the SAME saveStory/followTopic/followStory calls those already make, never a second
        // Follow/Save path - then return them to where they were instead of the homepage.
        const pending=readPendingAction(); writePendingAction(null);
        if(pending && pending.type==="save" && pending.story){ saveStory(pending.story).then(refreshSaved).catch(refreshSaved); }
        else if(pending && pending.type==="follow-topic" && pending.topic){ followTopic(pending.topic).catch(refreshFollows); }
        else if(pending && pending.type==="follow-story" && pending.story){ followStory(pending.story).catch(refreshFollows); }
        if(pending && pending.returnPath){ nav(pending.returnPath); } else { go("home"); } };
      // Toggle one interest during onboarding: local-first (works for guests), mirrored to the
      // account when signed in - same shape as setA11y just above it in spirit.
      const toggleInterest=(topic)=>{ const on=interests.includes(topic); const next=on?interests.filter(x=>x!==topic):interests.concat([topic]);
        setInterestsState(next); writeInterests(next); if(auth) savePrefsRemote({ interests:next }); };
      const onSignOut=()=>{ authSignOut().finally(()=>{ setAuth(null); setSavedIds(new Set()); setSavedRows(null); setLensStats({topics:[],sides:{left:0,center:0,right:0},total:0}); setFollowedTopics(new Set()); setFollowedStories(new Set()); setFollowedStoryRows(null); go("home"); }); };
      const setConsentChoice=(v)=>{ try{ localStorage.setItem("paksh-consent",v); }catch(e){} setConsent(v); };
      // Withdrawing ad consent after the ad script has already run: a loaded script cannot be
      // unloaded, so reload the page (a fresh page never loads it). Cookies Google already set on
      // its own domains can only be cleared by the visitor in their browser.
      const setAdsChoice=(v)=>{ const wasLoaded=!!window.__pakshAds; try{ localStorage.setItem("paksh-consent-ads",v); }catch(e){} setAdsConsent(v); if(v!=="granted" && wasLoaded){ try{ window.location.reload(); }catch(e){} } };
      // G-onboarding: mark the ACCOUNT as onboarded too (prefs.onboarded), not just this
      // device's localStorage - the one thing that lets a returning signed-in reader on a
      // brand-new device skip onboarding (see the loadPrefs().then(...) restore above).
      const finishOnboarding=()=>{ try{ localStorage.setItem("paksh-onboarded","1"); }catch(e){} setOnboard(false); if(auth) savePrefsRemote({ onboarded:true }); };
      // Clip / unclip a story. A guest is sent to sign in (Saved is a personal feature; news is
      // not) - the intended action is remembered (see writePendingAction) and replayed once
      // sign-in succeeds, so the reader never has to repeat the click.
      const toggleSave=(story)=>{ if(!auth){ writePendingAction({ type:"save", story, returnPath:window.location.pathname+window.location.search }); go("login"); return; }
        const id=String(story.id); const on=savedIds.has(id);
        const next=new Set(savedIds); if(on){ next.delete(id); } else { next.add(id); } setSavedIds(next);
        if(on){ unsaveStory(id).then(refreshSaved).catch(refreshSaved); }
        else { saveStory(story).then(refreshSaved).catch(refreshSaved); } };
      // Follow / unfollow a topic or story (Phase 31) - independent state from Save, same
      // optimistic-update-then-reconcile shape as toggleSave. On failure, refreshFollows()
      // re-pulls the real server state so the button never gets stuck showing a lie. Same
      // pending-action replay as toggleSave above for a guest's Follow attempt.
      const toggleFollowTopic=(topic)=>{ if(!auth){ writePendingAction({ type:"follow-topic", topic, returnPath:window.location.pathname+window.location.search }); go("login"); return; }
        const on=followedTopics.has(topic);
        const next=new Set(followedTopics); if(on){ next.delete(topic); } else { next.add(topic); } setFollowedTopics(next);
        if(on){ unfollowTopic(topic).catch(refreshFollows); } else { followTopic(topic).catch(refreshFollows); } };
      const toggleFollowStory=(story)=>{ if(!auth){ writePendingAction({ type:"follow-story", story, returnPath:window.location.pathname+window.location.search }); go("login"); return; }
        const id=String(story.id); const on=followedStories.has(id);
        const next=new Set(followedStories); if(on){ next.delete(id); } else { next.add(id); } setFollowedStories(next);
        if(on){ unfollowStory(id).catch(refreshFollows); } else { followStory(story).catch(refreshFollows); } };

      // Combine recent (always loaded) with the lazy archive once it arrives, so Search / Topic /
      // Sections cover the FULL catalogue while the home feed's first paint stayed small. The two
      // lists are disjoint (recent = events[:N], archive = events[N:]), so there are no duplicates.
      const allEvents=(Array.isArray(archive)&&archive.length)?data.events.concat(archive):data.events;
      // Interface language and publication language are different things. English shows stories covered mainly in
      // English, as before. Hindi shows every story (Paksh writes a Hindi headline and summary for each), or, if the
      // reader asks, only those where most of the reports are from Hindi-language publications.
      const inView=c=>lang==="hi"?(hiScope!=="media"||c.srclang==="hi"):c.srclang==="en";
      const topicTotal=(n)=>{ const c=(topicInfo[n]||{}).counts; return !c?0:lang!=="hi"?c.en:hiScope==="media"?c.hi:c.en+c.hi; };
      const baseCards=allEvents.map(e=>toCard(e,lang)).filter(inView);
      const baseOne=data.blindspots.map(e=>toCard(e,lang)).filter(inView);
      const gapSrc=(gapsAll && typeof gapsAll==="object") ? gapsAll : {left:data.gaps.left, right:data.gaps.right};
      const gapL=(gapSrc.left||[]).map(e=>toCard(e,lang)).filter(inView);
      const gapR=(gapSrc.right||[]).map(e=>toCard(e,lang)).filter(inView);
      const gapAgg=data.gaps.agg||{};
      // --- India-first home ranking ------------------------------------------
      // Top Stories is strictly India-centric. Foreign stories (region "World", set
      // per-event by the pipeline) and Sports live in their own Sections, NOT on the
      // home feed. To allow world news back on the home, drop the region check below.
      const HOME_EXCLUDE_TOPICS = ["Sports"];
      const [regionFilter, setRegionFilter] = useState("National");
      const ageHours=c=>{ const tt=_ts(c.created_at); return isNaN(tt)?9999:Math.max(0,(Date.now()-tt)/3600000); };
      // Home feed leads by the EXPORT-TIME importance score (see export_static._importance):
      // distinct outlets across left/centre/right, decayed by recency. It is computed in
      // the pipeline (not here), carries no topic weighting, and is a plain field on each
      // event. The previous in-browser rank() with per-topic CIVIC weights was removed so
      // ordering is arithmetic and explainable. Ties fall back to newest-first.
      // FRONT-PAGE ordering: recency-gated feed_rank (8h half-life, computed in
      // export_static._feed_rank) so the feed leads with what's current. Falls back to
      // importance if an older export hasn't written feed_rank yet. Sections/search/topic
      // stay newest-first (below); the importance score used elsewhere is unchanged.
      const rank=c=>(typeof c.feed_rank==="number"?c.feed_rank:0);
      const homeFilter=c=>{ if (HOME_EXCLUDE_TOPICS.includes(c.topic)) return false; const isWorld=(c.region||"India")==="World"; return regionFilter==="International"?isWorld:!isWorld; };
      const homeCards=baseCards.filter(homeFilter).sort((a,b)=>(rank(b)-rank(a))||(ageHours(a)-ageHours(b)));
      const homeOne=baseOne.filter(homeFilter).sort((a,b)=>(rank(b)-rank(a))||(ageHours(a)-ageHours(b)));
      // sections / search / topic pages: newest-first so new articles always show there too
      baseCards.sort((a,b)=>ageHours(a)-ageHours(b)); baseOne.sort((a,b)=>ageHours(a)-ageHours(b));
      const countsByTopic={}; baseCards.forEach(c=>{ const k=c.topic||"Society"; countsByTopic[k]=(countsByTopic[k]||0)+1; });
      const topicsOrdered=Object.keys(countsByTopic).sort((a,b)=>countsByTopic[b]-countsByTopic[a]);
      // Editorial sections (13-section taxonomy, section_rank.py): sections.json carries only
      // ids, never article content (see export_static.py) - the frontend resolves each id
      // against the SAME baseCards already loaded for topics/search. Two layers, matching
      // section_rank.select_all_sections_full(): `story_ids` is the top-N ranked/diversified
      // list (the lead + secondary editorial area - rendered in that exact order, never
      // re-sorted client-side), `all_story_ids` is the FULL classified library (uncapped,
      // newest-first) - a section's "show more" must browse this, not the top-N ranking
      // (regression fix: the top-N ranking was previously mistaken for the entire section,
      // capping every section's visible library at ~20 stories regardless of how many
      // actually qualified).
      const cardById={}; baseCards.forEach(c=>{ cardById[c.id]=c; });
      const sectionsOrdered=data.sections||[];
      const sectionBySlug={}; sectionsOrdered.forEach(s=>{ sectionBySlug[s.slug]=s; });
      const sectionByKey={}; sectionsOrdered.forEach(s=>{ sectionByKey[s.key]=s; });
      const itemsForSection=(slug)=>{ const s=sectionBySlug[slug];
        if(!s) return {ranked:[], library:[]};
        const ranked=(s.story_ids||[]).map(id=>cardById[id]).filter(Boolean);
        const library=(s.all_story_ids&&s.all_story_ids.length?s.all_story_ids:s.story_ids||[]).map(id=>cardById[id]).filter(Boolean);
        return {ranked, library};
      };
      // 2026-09-25 onboarding hardening: onboarding's interest picker now stores curated
      // section_rank.py KEYS (e.g. "politics_policy"), not raw per-event `topic` strings, so
      // "For You" below can no longer match interests against card.topic directly. A section's
      // real membership is a text/region classifier, not a simple topic alias, so this reuses
      // each section's own server-computed story-id list rather than approximating it here.
      // Any interest value from BEFORE this change (a raw topic string) simply matches nothing
      // in sectionByKey and falls through to the pre-existing card.topic check in HomeView, so
      // no reader's existing picks silently stop working.
      const interestSectionIds = useMemo(()=>{
        const set=new Set();
        (interests||[]).forEach(k=>{ const s=sectionByKey[k];
          if(!s) return;
          (s.all_story_ids&&s.all_story_ids.length?s.all_story_ids:s.story_ids||[]).forEach(id=>set.add(String(id)));
        });
        return set;
      }, [interests, data.sections]);
      const lastTs=(data.events||[]).reduce((mx,e)=>{ const ts=_ts(e.published_at||""); return isNaN(ts)?mx:Math.max(mx,ts); },0);
      const stats={ stories:homeCards.length, outlets:(data.sources||[]).length,
        gaps:(gapAgg.total!=null?gapAgg.total:(gapL.length+gapR.length)),
        updated:(lastTs?new Date(lastTs).toISOString():""),
        regionFilter, setRegionFilter };
      // Roster size per lean (distinct outlets tracked), for the Coverage-Gaps rate columns.
      const rosterByLean={left:0,center:0,right:0};
      (data.sources||[]).forEach(s=>{ if(rosterByLean[s.lean]!=null) rosterByLean[s.lean]++; });
      // Paksh 18B: search is client-side over the same static event data every other view
      // already uses (Render/`/api/search` are retired; there is no server to ask). Matches
      // the ORIGINAL event fields (title/title_hi/summary/summary_hi), not the render-time
      // toCard() headline/lead, so a match in either language is found regardless of which
      // language the UI is currently showing - matched events are then shaped via toCard()
      // for display, same as every other card list here, so no separate toSearchCard() shape
      // is needed any more. AND semantics across whitespace-split tokens (every token must
      // hit at least one field), same shape the old search_events() RPC used.
      //
      // query -> debouncedQuery stays debounced 300ms so fast typing doesn't recompute the
      // filter (or thrash which query "wins" while the archive fetch above is still in
      // flight) on every keystroke. Once debouncedQuery settles, filtering ~14k plain objects
      // is a synchronous, sub-millisecond operation, so - unlike the old async fetch - there
      // is nothing to race: useMemo always recomputes fresh from the LATEST debouncedQuery/
      // allEvents/lang, so there is no stale response to discard and no generation-counter
      // guard is needed. searchStatus distinguishes "still fetching the archive" and "archive
      // fetch failed" from "no matches", so SearchPage never has to pretend a load failure is
      // zero results.
      const [debouncedQuery,setDebouncedQuery]=useState("");
      useEffect(()=>{
        const timer=setTimeout(()=>setDebouncedQuery((query||"").trim()),300);
        return ()=>clearTimeout(timer);
      },[query]);
      // Phase 29B: the 300ms debounce above means `debouncedQuery` briefly still holds the
      // OLD (or empty) value right after a keystroke, which used to fall through to the
      // "browsing" branch below and flash the generic latest-coverage feed as if the search
      // box were empty - looked like a failed/ignored search for that window. `pending` is
      // true exactly during that gap (the raw query the reader is looking at differs from
      // what has actually been searched yet) and is checked first, so the reader always sees
      // an explicit "Searching…" state instead of stale browsing content.
      const trimmedQuery = (query||"").trim();
      const pending = trimmedQuery!=="" && trimmedQuery!==debouncedQuery;
      const searchStatus = pending ? "pending"
        : !debouncedQuery ? "browsing"
        : (searchIndex==="error" && archive==="error") ? "error"
        : (!searchIndex || searchIndex==="loading" || (searchIndex==="error" && !Array.isArray(archive))) ? "loading"
        : "ready";
      // Index rows carry no summaries, so take them from whatever is already loaded (recent stories, or the archive).
      const searchPool=useMemo(()=>{ if(!searchIndex||typeof searchIndex==="string") return allEvents;
        const have=new Map(allEvents.map(e=>[e.id,e])); const listed=new Set(); const out=searchIndex.events.map(e=>{ listed.add(e.id); const f=have.get(e.id); return f?{...f,outlets:e.outlets}:e; }); return searchIndex.older==="done"?out:out.concat(allEvents.filter(e=>!listed.has(e.id))); },[searchIndex,data.events,archive]);
      const searchRows = useMemo(()=>{
        if(searchStatus!=="ready") return [];
        return rankSearch(searchPool,debouncedQuery).map(e=>toCard(e,lang));
      },[searchStatus,debouncedQuery,searchPool,lang]);
      const results=searchRows;
      // Pre-query browse view: baseCards is already the full loaded catalogue, newest-first
      // (see the sort above) — reuse it in place rather than a second fetch or an empty state.
      const browseCards=baseCards.slice(0,24);
      const storyNotFound = route.view==="story" && detail[route.id]===STORY_NOT_FOUND;
      const story = route.view==="story" ? (detail[route.id]&&!storyNotFound?toDetail(detail[route.id],lang):null) : null;
      // Story-page maturity P1: "keep a reader moving" used to mean same-topic only, ignoring
      // two STRONGER relationships already attached to this exact story (storyline siblings,
      // a verified story_context link) - both already rendered higher up this same page.
      // Priority, capped at 6, no duplicates, never the current story itself:
      //   A. storyline siblings (story.storyline.events, excluding is_update===false re-reports
      //      and this story itself)
      //   B. the one verified story_context.historical_event, if any
      //   C. the EXISTING topic filter, unchanged, filling only whatever slots remain
      // A/B entries are looked up in the SAME baseCards pool the topic filter already uses (no
      // new fetch, no new query) - an id not yet loaded there is silently skipped, exactly like
      // the pre-existing topic filter already silently skips anything not in baseCards.
      const related = (() => {
        if (!story) return [];
        const selfId = String(story.id);
        const byId = new Map(baseCards.map(c => [String(c.id), c]));
        const seen = new Set([selfId]);
        const picked = [];
        const add = (id) => {
          const key = String(id);
          if (seen.has(key)) return;
          const card = byId.get(key);
          if (!card) return;                 // not in the loaded pool - skip, don't fetch
          seen.add(key);
          picked.push(card);
        };
        (story.storyline && Array.isArray(story.storyline.events) ? story.storyline.events : [])
          .filter(ev => ev.is_update !== false && String(ev.id) !== selfId)
          .forEach(ev => add(ev.id));
        if (story.story_context && story.story_context.historical_event) {
          add(story.story_context.historical_event.id);
        }
        if (picked.length < 6) {
          baseCards
            .filter(c => c.topic === story.topic && !seen.has(String(c.id)))
            .forEach(c => { if (picked.length < 6) add(c.id); });
        }
        return picked.slice(0, 6);
      })();
      const headerView = route.view==="story" ? "" : route.view;

      // Route-aware <title> for client-side navigation. Story pages already ship a unique,
      // crawler-visible <title> from the pre-rendered HTML (export_static._story_html) — this
      // only keeps it (and every other view, which had NO client-side title update before this)
      // correct after an in-app navigation, never on first paint of a server-rendered page.
      useEffect(()=>{
        // Phase 40B: route-aware robots meta. static/index.html ships "index, follow" as the
        // default for every client-only route (Phase 40A: nothing ever overrode it, so
        // /login, /account, /saved etc. were silently indexable). Private/utility views get
        // noindex,nofollow (nothing there is public editorial content, nothing worth Google
        // following into); /search and the client-rendered 404 get noindex,follow (Google's
        // own documented pattern for internal search-results pages - not indexed as their own
        // result, but a search page's real story links are still worth following). An id that
        // doesn't resolve is noindex too, matching the static /404.html this exact case is
        // served from - otherwise this would flip that page's correct noindex back to
        // index,follow the instant React hydrates, before the fetch even confirms the id is
        // invalid. Runs BEFORE the title logic's own early return below (a valid/loading story
        // still needs this to reach index,follow - the title branch returns early, this must not).
        const PRIVATE_VIEWS = ["login","settings","account","saved","lens","my-paksh"];
        const robotsContent = PRIVATE_VIEWS.includes(route.view) ? "noindex, nofollow"
          : (route.view==="search" || route.view==="404" || storyNotFound) ? "noindex, follow"
          : "index, follow";
        try{
          let tag = document.querySelector('meta[name="robots"]');
          if(!tag){ tag=document.createElement("meta"); tag.setAttribute("name","robots"); document.head.appendChild(tag); }
          tag.setAttribute("content", robotsContent);
        }catch(e){}

        const suffix=(s)=> s ? `${s} | Paksh` : "Paksh";
        const home = lang==="hi" ? "पक्ष: समाचार, संदर्भ के साथ।" : "Paksh: News, with context.";
        // Story pages already ship a correct, crawler-visible SSR title (headline | Paksh).
        // While the client-side detail fetch is still in flight, `story` is briefly null -
        // leave document.title alone rather than downgrading it to a generic placeholder;
        // only overwrite it once the real headline is known.
        if(route.view==="story"){ if(story){ try{ document.title = suffix(story.headline); }catch(e){} } return; }
        let title=home;
        if(route.view==="topic") title = suffix(route.topic);
        else if(route.view==="topics") title = suffix(ui("sections",lang));
        else if(route.view==="all-topics") title = suffix(lang==="hi"?"सभी विषय":"All Topics");
        else if(route.view==="section") { const sp=(data.sections||[]).find(s=>s.slug===route.slug); title = suffix(sp ? (lang==="hi"?(SECTION_HI[sp.key]||sp.label):sp.label) : ui("sections",lang)); }
        else if(route.view==="blindspot") title = suffix(STR[lang].osTitle);
        else if(route.view==="search") title = suffix(ui("searchTab",lang));
        else if(route.view==="storylines") title = suffix(ui("developingStories",lang));
        else if(route.view==="storyline") { const sl=(data.storylines||[]).find(s=>s.id===route.id);
          title = suffix(sl ? ((lang==="hi"&&sl.title_hi)?sl.title_hi:sl.title) : ui("developingStories",lang)); }
        else if(route.view==="source") return;
        else if(route.view==="sources") title = suffix(STR[lang].navSrc);
        else if(route.view==="about") title = suffix(STR[lang].navMethod);
        else if(route.view==="contact") title = suffix(lang==="hi"?"संपर्क":"Contact");
        else if(route.view==="support") title = suffix(lang==="hi"?"सहयोग":"Support");
        else if(route.view==="privacy") title = suffix(lang==="hi"?"गोपनीयता":"Privacy");
        else if(route.view==="login") title = suffix(lang==="hi"?"साइन इन":"Sign in");
        else if(route.view==="settings") title = suffix(lang==="hi"?"सेटिंग्स":"Settings");
        else if(route.view==="account") title = suffix(lang==="hi"?"खाता":"Account");
        else if(route.view==="saved") title = suffix(lang==="hi"?"सेव की गई":"Saved");
        else if(route.view==="lens") title = suffix(lang==="hi"?"रीडिंग लेंस":"Reading Lens");
        else if(route.view==="my-paksh") title = suffix(lang==="hi"?"मेरा पक्ष":"My Paksh");
        else if(route.view==="404") title = suffix(lang==="hi"?"पेज नहीं मिला":"Page not found");
        try{ document.title = title; }catch(e){}
      },[route.view, route.id, route.topic, route.slug, lang, story, data.storylines, data.sections, storyNotFound]);

      return (
        <SaveCtx.Provider value={{ saved:savedIds, toggle:toggleSave, on:authOn(), go }}>
        <div className={`min-h-screen font-sans ${t.bg} ${t.tp}`}>
          <a href="#main" className="sr-only-focusable">{lang==="hi"?"मुख्य सामग्री पर जाएँ":"Skip to content"}</a>
          {/* 6.3B.6: the DEVELOPING ticker is gone - too noisy, made the site feel like a
              news terminal. BreakingTicker itself is untouched (dormant), not deleted, in
              case a future breaking-news treatment wants it. */}
          <Masthead t={t} lang={lang} setLang={chooseLang} go={go} view={route.view} auth={auth} openHelp={()=>go("about")} savedCount={savedIds.size} regionFilter={regionFilter} setRegionFilter={setRegionFilter} story={story} sectionLabel={route.view==="blindspot"?STR[lang].osTitle:(route.view==="storyline"?ui("developingStories",lang):undefined)} openTopic={goTopic} saved={savedIds} onToggleSave={toggleSave} followingStory={!!(story && followedStories.has(String(story.id)))} onToggleFollowStory={toggleFollowStory} query={query} setQuery={setQuery} />
          <main id="main" className="pb-24 md:pb-10" style={{minHeight:"100vh"}}>
            {lang==="hi" && ["home","topic","topics","all-topics","section","blindspot"].includes(route.view) && <HindiScope t={t} value={hiScope} onChange={setHiScope} />}
            <div className="pk-page" key={route.view+(route.id||route.topic||"")}>
            {route.view==="login" ? <LoginPage t={t} lang={lang} go={go} onAuthed={onAuthed} />
            : route.view==="settings" ? <SettingsPage t={t} lang={lang} setLang={chooseLang} a11y={a11y} setA11y={setA11y} auth={auth} onSignOut={onSignOut} consent={consent} setConsent={setConsentChoice} adsConsent={adsConsent} setAdsConsent={setAdsChoice} go={go} />
            : route.view==="account" ? <AccountPage t={t} lang={lang} auth={auth} go={go} onSignOut={onSignOut} />
            : route.view==="storyline" ? <StorylinePage id={route.id} lean={(data.storylines||[]).find(s=>s.id===route.id)} t={t} lang={lang} open={open} go={go} />
            : route.view==="storylines" ? <StorylinesHub storylines={data.storylines} t={t} lang={lang} goStoryline={goStoryline} />
            : route.view==="lens" ? <LensPage t={t} lang={lang} auth={auth} go={go} open={open} />
            : route.view==="saved" ? <SavedPage t={t} lang={lang} auth={auth} go={go} open={open} savedRows={savedRows} onUnsave={(id)=>toggleSave({id})} />
            : route.view==="my-paksh" ? <MyPakshPage t={t} lang={lang} auth={auth} go={go} open={open} savedRows={savedRows} followedTopics={followedTopics} followedStoryRows={followedStoryRows} onToggleFollowTopic={toggleFollowTopic} onToggleFollowStory={toggleFollowStory} cards={baseCards} />
            : route.view==="404" ? <NotFoundPage t={t} lang={lang} go={go} />
            /* 6.3B.8 — story and blindspot resolve their OWN loading state, each with a
               shape-matched skeleton, instead of sharing the homepage's FeedSkeleton behind
               a single `!ready` gate placed before every route branch (the actual mechanism
               that was putting the homepage's 3-column shape under /blindspot and /story
               while data was still loading — see the 6.3B.8 architecture audit). story's
               detail fetch is independent of the catalogue's `ready` flag, so it only needs
               `story` itself; blindspot's data comes from the same catalogue load as home,
               so it still gates on `ready`. */
            : route.view==="story" ? (storyNotFound ? <NotFoundPage t={t} lang={lang} go={go} /> : story ? <StoryPage story={story} t={t} lang={lang} go={go} openTopic={goTopic} related={related} open={open} a11y={a11y} auth={auth} goStoryline={goStoryline} /> : <StorySkeleton t={t} />)
            : route.view==="blindspot" ? (ready ? <BlindspotPage left={gapL} right={gapR} roster={rosterByLean} agg={gapAgg} stats={stats} t={t} lang={lang} open={open} go={go} auth={auth} lens={lensStats} freshness={data.freshness} /> : <BlindspotSkeleton t={t} />)
            : route.view==="source" ? <OutletPage id={route.id} t={t} lang={lang} go={go} open={open} />
            : (!ready || (data.partial && NEEDS_FULL.includes(route.view))) ? (route.view==="home" ? <FeedSkeleton t={t} /> : <PageSkeleton t={t} />)
            : (data.failed && !["about","contact","privacy","support"].includes(route.view)) ? <LoadFailed t={t} lang={lang} />
            : route.view==="topics" ? <SectionsHub sections={sectionsOrdered} cardById={cardById} t={t} lang={lang} goSection={goSection} go={go} />
            : route.view==="all-topics" ? <TopicsHub topics={topicsOrdered} counts={countsByTopic} cards={baseCards} t={t} lang={lang} goTopic={goTopic} />
            : route.view==="section" ? (()=>{ const _sec=itemsForSection(route.slug); const _spec=sectionBySlug[route.slug]; const _skey=_spec&&_spec.key;
                return <SectionPage slug={route.slug} spec={_spec} ranked={_sec.ranked} library={_sec.library} t={t} lang={lang} open={open} go={go}
                  followingSection={_skey?followedTopics.has("section:"+_skey):false}
                  onToggleFollowSection={_skey?()=>toggleFollowTopic("section:"+_skey):undefined} />; })()
            : route.view==="topic" ? <TopicPage topic={route.topic} total={Array.isArray(topicRows[route.topic])||topicRows[route.topic]==="error"?topicTotal(route.topic):null} onMore={()=>loadWholeTopic(route.topic)} loadingMore={!!(topicInfo[route.topic]||{}).loading} items={Array.isArray(topicRows[route.topic])?topicRows[route.topic].map(e=>toCard(e,lang)).filter(inView).sort((a,b)=>ageHours(a)-ageHours(b)):baseCards.filter(c=>c.topic===route.topic)} t={t} lang={lang} open={open} go={go} auth={auth} followingTopic={followedTopics.has(route.topic)} onToggleFollowTopic={toggleFollowTopic} />
            : route.view==="sources" ? <SourcesPage t={t} lang={lang} sources={data.sources} go={go} />
            : route.view==="about" ? <AboutPage t={t} lang={lang} agg={gapAgg} go={go} />
            : route.view==="contact" ? <ContactPage t={t} lang={lang} contacts={(data.freshness||{}).contacts} />
            : route.view==="privacy" ? <PrivacyPage t={t} lang={lang} consent={consent} setConsent={setConsentChoice} adsConsent={adsConsent} setAdsConsent={setAdsChoice} go={go} />
            : route.view==="support" ? <SupportPage t={t} lang={lang} go={go} />
            : route.view==="search" ? <SearchPage t={t} lang={lang} go={go} sources={data.sources} query={query} setQuery={setQuery} results={results} browseCards={browseCards} searchStatus={searchStatus} open={open} outletNames={(searchIndex&&searchIndex.outlets)||[]} older={(searchIndex&&searchIndex.older)||"done"} deep={deepSearch?(archive==="error"?"error":Array.isArray(archive)?"ready":"loading"):""} onDeep={()=>setDeepSearch(true)} />
            : (!homeCards.length ? <PageWrap><div className={`py-28 text-center ${t.tf} ${isHi(lang)}`}>{STR[lang].noStories}</div></PageWrap>
               : <HomeView cards={homeCards} gapLeft={gapL} gapRight={gapR} topics={topicsOrdered} counts={countsByTopic} stats={stats} t={t} lang={lang} open={open} goTopic={goTopic} go={go} auth={auth} lens={lensStats} interests={interests} interestSectionIds={interestSectionIds} openHelp={()=>go("about")} storylines={data.storylines} goStoryline={goStoryline} goStorylines={goStorylines} freshness={data.freshness} welcome={onboard?<WelcomeStrip t={t} lang={lang} onSetup={()=>setSetup(true)} onDismiss={finishOnboarding} />:null} />)}
            </div>
          </main>
          <Footer t={t} lang={lang} go={go} />
          <BottomNav t={t} lang={lang} view={headerView} go={go} auth={auth} />
          {onboard && setup && <Onboarding t={t} lang={lang} setLang={chooseLang} onDone={finishOnboarding} interests={interests} onToggleInterest={toggleInterest} auth={auth} go={go} />}
          {/* Asked once, never over a dialog. The ad question appears only when there are ads to show. */}
          {!(onboard && setup) && (consent==="" || (adsConsent==="" && ADSENSE_CLIENT)) && <ConsentBanner t={t} lang={lang} go={go}
            needAnalytics={consent===""} needAds={adsConsent==="" && !!ADSENSE_CLIENT}
            onChoose={(v)=>{ setConsentChoice(v); }} onChooseAds={(v)=>{ setAdsChoice(v); }} />}
        </div>
        </SaveCtx.Provider>
      );
    }
    // Every page arrives as readable HTML. Keep it on screen until the app has the data for that page, then swap
    // once, instead of wiping it for a grey skeleton. Pages with nothing pre-written (app.html) start at once, and
    // nobody waits more than 6 seconds.
    (function start(){
      const root=document.getElementById("root"); const at=parsePath(); let done=false;
      const mount=()=>{ if(done) return; done=true; ReactDOM.createRoot(root).render(<PakshApp />); };
      if(!root.querySelector("main")){ mount(); return; }
      setTimeout(mount,6000);
      // A story needs only its own file; the feed (ten times larger) follows after it is on screen.
      if(at.view==="story") apiGet("events/"+at.id).then(d=>{ _boot.detail={[at.id]:d}; }).catch(()=>{}).then(mount);
      else {
        // Ask for the page's own list at the same time as the shared files, not after them.
        const q=at.view==="search"&&(at.q||"").trim();
        if(q) _boot.search=apiGet("search-index");
        if(at.view==="topic") _boot.topic={name:at.topic, rows:apiGet("topics/"+topicSlug(at.topic))};
        const own=(_boot.search||(_boot.topic&&_boot.topic.rows.then(d=>{ _boot.topic.file=d; }))||Promise.resolve()).catch(()=>{});
        _boot.data=loadAll(!NEEDS_FULL.includes(at.view)); Promise.all([_boot.data,own]).then(([d])=>{ _boot.ready=d; mount(); });
      }
    })();