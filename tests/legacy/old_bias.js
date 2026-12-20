// Η λογική bias του παλιού desk.html (commit 2e33b27), ΑΥΤΟΥΣΙΑ ανάμεσα στις δύο γραμμές.
// Μόνο για έλεγχο ισοδυναμίας με το bias.py. Δεν χρησιμοποιείται από το app.
// Εκτέλεση σε Mac: osascript -l JavaScript tests/legacy/old_bias.js cases.json > expected.json
function bias(D){
const esc=s=>String(s??'');
const gr=(x,d=2)=>Number(x).toFixed(d).replace('.',',');
// ---------- αρχή παλιού κώδικα ----------
const S=t=>D.scanner.find(r=>r.t===t)||{};
const spy=S('SPY'),qqq=S('QQQ'),iwm=S('IWM');
const trend=(r)=>{if(!r.p||!r.ma200)return [0,'—'];const a50=r.ma50?r.p>r.ma50:null,a200=r.p>r.ma200;
 const txt=`${gr(r.p)} · 50DMA ${r.ma50?gr(r.ma50):'—'} · 200DMA ${gr(r.ma200)}`;
 if(a200&&a50!==false)return [1,txt];if(!a200&&a50!==true)return [-1,txt];return [0,txt]};
const vix=D.vix.last,vprev=D.vix.prev5;
const vixLvl=vix<17?1:vix<20?0:vix<25?-1:-2;
const vixChg=vprev?(vix/vprev-1)*100:0;
const yr=D.yields.rows.find(r=>r[0]==='10Y'),ych=Math.round((yr[2]-yr[1])*100);
const fn=D.fed.next||{hike:0,cut:0};
const ct=D.cot||{};
const cotS=ct.lev_chg==null?0:ct.lev_chg>=20000?1:ct.lev_chg<=-20000?-1:0;
const kf=x=>(x>0?'+':x<0?'−':'')+gr(Math.abs(x)/1000,1)+'K';
const cotTxt=ct.lev_net==null?'—':`Net ${kf(ct.lev_net)} · εβδ. ${kf(ct.lev_chg)} · index ${ct.lev_idx}/100${ct.lev_idx>=90?' (συνωστισμός long)':ct.lev_idx<=10?' (συνωστισμός short)':''} · ${esc(ct.date||'')}`;
const fg=D.fg||{},fgv=fg.score;
const fgS=fgv==null?0:fgv<=45?-1:fgv<55?0:fgv<=75?1:0;
const fgR={'extreme fear':'Ακραίος φόβος','fear':'Φόβος','neutral':'Ουδέτερο','greed':'Απληστία','extreme greed':'Ακραία απληστία'};
const fgTxt=fgv==null?'—':`${Math.round(fgv)} · ${fgR[fg.rating]||esc(fg.rating||'')}${fg.prev_week!=null?` (πριν 1 εβδ.: ${Math.round(fg.prev_week)})`:''}`;
const iv=D.ivr||{},ivv=iv.value;
const ivS=ivv==null?0:ivv<=30?1:ivv<=60?0:-1;
const ivTxt=ivv==null?'—':`${Math.round(ivv)}/100 · percentile ${Math.round(iv.pct)}%${iv.prev5!=null?` (πριν 5 ημ.: ${Math.round(iv.prev5)})`:''} · εύρος έτους ${gr(iv.lo)}–${gr(iv.hi)}`;
let ivx='';
if(ivv!=null){const hiR=ivv>=50,dir=iv.prev5!=null?(ivv<iv.prev5-5?' Το IV Rank πέφτει: η μεταβλητότητα υποχωρεί.':ivv>iv.prev5+5?' Το IV Rank ανεβαίνει: η μεταβλητότητα φουσκώνει.':''):'';
 ivx='VIX × IV Rank: '+(vix>=25?'VIX πάνω από 25: εκτός αγοράς, ό,τι κι αν δείχνει το IV Rank.'
 :vix>=20?(hiR?'VIX πάνω από 20 και ψηλά στο εύρος της χρονιάς: μόνο grade-A με μειωμένο ρίσκο.':'VIX πάνω από 20, αλλά στο κάτω μισό του εύρους της χρονιάς: προσοχή, χωρίς ακραίο φόβο.')
 :(hiR?'Χαμηλό VIX, αλλά ψηλά για τα δεδομένα της χρονιάς: πρόσεχε αλλαγή κλίματος.':'Ήρεμη αγορά, απόλυτα και σε σχέση με τη χρονιά: καλό περιβάλλον για trend following.'))+dir}
const F=[
 ['Τάση S&P 500 (SPY vs 50/200DMA)',...trend(spy),2,'Πάνω και από τους δύο = ανοδική δομή, κάτω και από τους δύο = καθοδική'],
 ['Τάση Nasdaq 100 (QQQ)',...trend(qqq),1,'Η ηγεσία του tech επιβεβαιώνει ή όχι την κίνηση του SPX'],
 ['Small caps (IWM): συμμετοχή',...trend(iwm),1,'Ευρεία συμμετοχή στηρίζει την τάση'],
 ['Επίπεδο VIX',vixLvl,`${gr(vix)} (ζώνη ${vix<13?'<13':vix<17?'13–17':vix<20?'17–20':vix<25?'20–25':'>25'})`,1,'<17 +1 · 17–20 0 · 20–25 −1 · >25 −2'],
 ['IV Rank (VIX, 52 εβδομάδες)',ivS,ivTxt,1,'Πού βρίσκεται το VIX στο εύρος του έτους: ≤30 +1 (ήρεμα) · 30–60 0 · >60 −1 (αναταραχή). Percentile = % των ημερών του έτους με χαμηλότερο VIX'],
 ['Τάση VIX 5 ημερών',vixChg<-10?1:vixChg>10?-1:0,`${vixChg>0?'+':''}${gr(vixChg,1)}% (από ${gr(vprev)})`,1,'Πτώση πάνω από 10% = ο φόβος υποχωρεί'],
 ['Απόδοση 10ετούς (5 ημέρες)',ych<=-5?1:ych>=5?-1:0,`${gr(yr[2])}% (${ych>0?'+':''}${ych} μ.β.)`,1,'Άνοδος αποδόσεων πιέζει τις αποτιμήσεις, κυρίως στο tech'],
 ['Fed: τιμολόγηση επόμενης συνεδρίασης',fn.hike>=60?-1:fn.cut>=60?1:0,`Αύξηση ${gr(fn.hike,1)}% · μείωση ${gr(fn.cut,1)}% (${esc(fn.meeting||'')})`,1,'Αυστηροποίηση = αρνητικό για τις μετοχές'],
 ['CNN Fear & Greed',fgS,fgTxt,1,'≤45 (φόβος) −1 · 45–55 0 · 55–75 (απληστία) +1 · >75 0 (υπερβολική απληστία, κίνδυνος αντιστροφής)'],
 ['COT: leveraged funds (S&P)',cotS,cotTxt,1,'Εβδομαδιαία αλλαγή net θέσης hedge funds: ≥ +20K +1 · ≤ −20K −1 · ενδιάμεσα 0. COT index ≥90 ή ≤10 = συνωστισμός'],
 ['Momentum 1 μήνα (SPY)',spy.m1>2?1:spy.m1<-2?-1:0,`${spy.m1>0?'+':''}${gr(spy.m1)}%`,1,'Πάνω από +2% θετικό, κάτω από −2% αρνητικό'],
];
let tot=0,max=0;
F.forEach(f=>{const s=f[1],w=f[3];tot+=s*w;max+=(f[0]==='Επίπεδο VIX'?2:1)*w});
const score=Math.round(tot/max*100);
const label=score>=40?'Bullish':score>=15?'Ήπια bullish':score>-15?'Ουδέτερο / μικτό':score>-40?'Ήπια bearish':'Bearish';
// ---------- τέλος παλιού κώδικα ----------
return {score,label,total:tot,max,points:F.map(f=>f[1]*f[3]),reading:ivx.replace('VIX × IV Rank: ','')};
}
function run(argv){
ObjC.import('Foundation');
const read=p=>ObjC.unwrap($.NSString.stringWithContentsOfFileEncodingError(p,4,null));
return JSON.stringify(JSON.parse(read(argv[0])).map(bias));
}
