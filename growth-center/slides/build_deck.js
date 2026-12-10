// Builds RISA_Growth_APM_Thurram_Sandeep.pptx. All figures come from app/plan.py + app/metrics.py (see README "Slide figure reconciliation").
const pptxgen = require("pptxgenjs");
const p = new pptxgen(); p.layout = "LAYOUT_WIDE"; p.author = "Thurram Sandeep"; p.title = "Growth strategy - CampusFest attendee growth";
const NAVY="14213D", ACC="1F5EFF", GRN="0F8A4F", RED="C8372D", AMB="B7791F", MUT="5B6577", LN="D9DEE8", BG="F4F6FA";
const F="Calibri";
function head(s, title, sub){
  s.background={color:"FFFFFF"};
  s.addShape(p.ShapeType.rect,{x:0,y:0,w:13.33,h:0.08,fill:{color:ACC}});
  s.addText(title,{x:0.35,y:0.14,w:12.6,h:0.62,fontFace:F,fontSize:20,bold:true,color:NAVY,margin:0,valign:"top",isTextBox:true});
  if(sub) s.addText(sub,{x:0.35,y:0.78,w:12.6,h:0.26,fontFace:F,fontSize:10.5,color:MUT,margin:0,isTextBox:true});
}
function foot(s,t){ s.addText(t,{x:0.35,y:7.12,w:12.6,h:0.3,fontFace:F,fontSize:8.5,color:MUT,margin:0,valign:"top",isTextBox:true}); }
const c=(t,o={})=>({text:t,options:{fontFace:F,fontSize:9.5,color:"1B2438",valign:"middle",margin:[1,4,1,4],...o}});
const h=(t,o={})=>c(t,{bold:true,color:"FFFFFF",fill:{color:NAVY},fontSize:9.5,...o});
function box(s,x,y,w,hh,title,color){ s.addShape(p.ShapeType.rect,{x,y,w,h:hh,fill:{color:BG},line:{color:LN,width:0.75}}); s.addShape(p.ShapeType.rect,{x,y,w:0.06,h:hh,fill:{color:color||ACC},line:{color:color||ACC,width:0}}); s.addText(title,{x:x+0.14,y:y+0.05,w:w-0.2,h:0.26,fontFace:F,fontSize:11,bold:true,color:color||ACC,margin:0,isTextBox:true}); }
const bd={type:"solid",pt:0.5,color:LN};

// ---------------- SLIDE 1
let s=p.addSlide(); head(s,"Aim for 2,399 verified attendees (base), 2,738 (stretch) in Bengaluru on ₹3.0L vs 2,050 at CampusFest",
 "Thurram Sandeep · IIT (BHU) Varanasi · Challenge A  |  Bengaluru = PLAN, CampusFest 2025 (fictional) = HISTORY  |  [H] historical [S] sourced [A] assumption [P] projection");
// left: observed funnel
box(s,0.35,1.12,4.15,3.55,"[H] Observed funnel, CampusFest 2025 (as of 20 Apr)");
s.addTable([
 [h("Stage"),h("Count",{align:"right"}),h("Step rate",{align:"right"})],
 [c("Reach (summed, not unique)"),c("666,297",{align:"right"}),c("")],
 [c("Landing sessions (anonymous)"),c("24,645",{align:"right"}),c("")],
 [c("Identified people (campaign)"),c("3,500",{align:"right"}),c("")],
 [c("Registered people"),c("2,800",{align:"right"}),c("80.0%",{align:"right"})],
 [c("Eligible (confirmed)"),c("2,500",{align:"right"}),c("89.3%",{align:"right"})],
 [c("Registered who attended"),c("1,925",{align:"right"}),c("77.0%",{align:"right"})],
 [c("+ walk-ins (no registration)"),c("125",{align:"right"}),c("")],
 [c("= Verified external visitors",{bold:true}),c("2,050",{align:"right",bold:true}),c("goal 2,200",{align:"right"})],
 [c("Spend · cost/attendee"),c("₹2,74,000",{align:"right"}),c("₹134",{align:"right"})],
],{x:0.45,y:1.45,w:3.95,colW:[2.05,0.95,0.95],rowH:0.28,border:bd});
s.addText("Platform reach and sessions are anonymous counts, kept apart from identified people.",{x:0.45,y:4.38,w:3.95,h:0.28,fontFace:F,fontSize:8,color:MUT,margin:0,isTextBox:true});
// middle: segments
box(s,4.6,1.12,4.35,3.55,"Audience segments and priority");
s.addTable([
 [h("Segment [H]"),h("Ident.",{align:"right"}),h("→visit",{align:"right"}),h("Show-up",{align:"right"}),h("₹/att.",{align:"right"})],
 [c("A Peer, club, organic",{fontSize:9}),c("2,050",{align:"right"}),c("68.8%",{align:"right"}),c("86.5%",{align:"right"}),c("₹87",{align:"right"})],
 [c("B Paid + creators",{fontSize:9}),c("1,450",{align:"right"}),c("35.5%",{align:"right"}),c("59.2%",{align:"right"}),c("₹295",{align:"right"})],
 [c("Walk-ins",{fontSize:9}),c("125",{align:"right"}),c("n/a",{align:"right"}),c("n/a",{align:"right"}),c("n/a",{align:"right"})],
],{x:4.7,y:1.45,w:4.15,colW:[1.65,0.6,0.65,0.7,0.55],rowH:0.3,border:bd});
s.addText([
 {text:"Why Bengaluru: ",options:{bold:true}},{text:"Bengaluru Urban has the most colleges of any Indian district, 1,148 [S: AISHE 2023-24 via Zee News]. Dense clusters suit peer channels, our cheapest segment. Feasibility (transit, venues) is my judgment, not sourced.\n"},
 {text:"Size [A]: ",options:{bold:true}},{text:"120 target colleges (about 10%) × 680 average enrolment [S: AISHE 2019-20 national average via The Hindu] ≈ 81,600 students; 3,553 identified people would be 4.4% of that pool.\n"},
 {text:"Priority: ",options:{bold:true}},{text:"A first (3.4× cheaper per attendee). B is trimmed, not cut: it is 55% of spend and 25% of attendees."}
],{x:4.72,y:2.85,w:4.1,h:1.8,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:3});
// right: arithmetic
box(s,9.05,1.12,3.93,3.55,"[P] Arithmetic behind the headline",GRN);
s.addText([
 {text:"Base = 2,050 + 0.85 × (125 + 238 + 47)\n",options:{bold:true}},{text:"= 2,050 + 0.85 × 411 = 2,399  (₹3.00L → ₹125/attendee)\n"},
 {text:"Stretch = 2,050 + 0.85 × (909 − 99)\n",options:{bold:true}},{text:"= 2,738  (₹3.10L → ₹113/attendee)\n"},
 {text:"0.85 = overlap haircut [A]. 125 = show-up +5pp on 2,500 eligible; 238 = rebalance gain 477 minus loss 239; 47 = recovered registrants; stretch adds I3 scale, +10pp show-up, walk-in capture.",options:{fontSize:8.5,color:MUT}}
],{x:9.2,y:1.45,w:3.7,h:1.75,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:2});
s.addText([
 {text:"Capacity [A]: ",options:{bold:true}},{text:"Day 1 held 69.8% of unique visitors. That gives 1,674 (base) and 1,910 (stretch) against an assumed 2,000/day, so 96% full at stretch. The workbook has no capacity field.\n"},
 {text:"To unlock stretch: ",options:{bold:true,color:RED}},{text:"show-up uplift must double to +10pp AND the group-code pilot must pass (together +339)."}
],{x:9.2,y:3.2,w:3.7,h:1.45,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:3});
// bottom: scenario strip
box(s,0.35,4.8,12.63,2.2,"Funnel for the plan and sensitivity (what moves the number)",NAVY);
s.addTable([
 [h("Scenario"),h("Attendees",{align:"right"}),h("vs 2,050",{align:"right"}),h("Spend",{align:"right"}),h("₹/attendee",{align:"right"}),h("Peak-day load (of 2,000)",{align:"right"}),h("What it assumes")],
 [c("Observed CampusFest [H]"),c("2,050",{align:"right"}),c("0%",{align:"right"}),c("₹2.74L",{align:"right"}),c("₹134",{align:"right"}),c("1,430 (72%)",{align:"right"}),c("Actual verified external visitors")],
 [c("Base [P]",{bold:true}),c("2,399",{align:"right",bold:true}),c("+17%",{align:"right"}),c("₹3.00L",{align:"right"}),c("₹125",{align:"right"}),c("1,674 (84%)",{align:"right"}),c("Funded initiatives only; pilot counts 0 until it passes its gate")],
 [c("Stretch [P]",{bold:true}),c("2,738",{align:"right",bold:true}),c("+34%",{align:"right"}),c("₹3.10L",{align:"right"}),c("₹113",{align:"right"}),c("1,910 (96%)",{align:"right"}),c("Pilot passes, show-up +10pp, walk-in capture funded (+₹10k unlock)")],
 [c("Show-up uplift 0pp [P]"),c("2,290",{align:"right"}),c("+12%",{align:"right"}),c("₹3.00L",{align:"right"}),c("₹131",{align:"right"}),c("1,598",{align:"right"}),c("Reminders do nothing; reallocation and recovery still work")],
 [c("Budget −10% (₹2.7L) [P]"),c("2,036",{align:"right"}),c("−1%",{align:"right"}),c("₹2.70L",{align:"right"}),c("₹133",{align:"right"}),c("1,420",{align:"right"}),c("Cut comes from paid/creators at their average cost; no new initiatives")],
 [c("Budget −20% (₹2.4L) [P]"),c("1,934",{align:"right"}),c("−6%",{align:"right"}),c("₹2.40L",{align:"right"}),c("₹124",{align:"right"}),c("1,349",{align:"right"}),c("Same rule, deeper cut")],
],{x:0.45,y:5.1,w:12.43,colW:[2.2,0.9,0.8,0.8,0.9,1.65,5.18],rowH:0.265,border:bd});
foot(s,"Sources: workbook Attendee_Dataset.xlsx (computed by app/metrics.py, cross-checked with pandas). Zee News AISHE 2023-24: zeenews.india.com/education/50-districts-30-of-indias-colleges-the-hidden-geography-of-higher-education-3060810.html · AISHE 2019-20 enrolment per college: inkl.com/news/karnataka-added-most-number-of-colleges-in-india-in-2019-20-survey");

// ---------------- SLIDE 2
s=p.addSlide(); head(s,"Fund three, pilot one, defer one: ₹26k new money + ₹70k moved adds 349 attendees (base 2,399)",
 "Rank = gross attendees at full scale × confidence [A]; fund in rank order within ₹26k new money (₹3.00L − ₹2.74L). Confidence < 0.6 = pilot first. Gross figures precede the 0.85 overlap haircut.");
const dec=(t,col)=>c(t,{bold:true,color:"FFFFFF",fill:{color:col},align:"center"});
s.addTable([
 [h("#"),h("Idea and mechanism"),h("Add'l unique attendees",{align:"right"}),h("Budget",{align:"left"}),h("People · timeline (T = festival day)"),h("Test and KPI"),h("Decision")],
 [c("1",{bold:true}),c("Rebalance spend. Move ₹70k from Paid Social and Creators (₹295 per attendee, 59% show-up) to Ambassadors and Referrals (₹92). Peer commitment brings people who actually come.",{fontSize:9}),c("+238 net (gain 477 − loss 239). Score 167",{align:"right",fontSize:9}),c("₹0 new; ₹70k moved (₹45k paid, ₹25k creators)",{fontSize:9}),c("1 channel owner. Two ₹35k steps: T−75 and T−60",{fontSize:9}),c("Step 1 first. KPI: cost per eligible registrant of receiving channels vs portfolio median",{fontSize:9}),dec("FUND",GRN)],
 [c("2",{bold:true}),c("Group-registration codes for clubs ('bring your club'). College Partnerships had 90% identified-to-registered and 92% show-up, our best conversion.",{fontSize:9}),c("+78 pilot; +310 if scaled to ₹40k. Score 155",{align:"right",fontSize:9}),c("₹10k pilot; ₹30k more moved from remaining paid/creators only if gate passes",{fontSize:9}),c("2 partnership leads + 6 volunteers. Pilot T−60 to T−35; gate T−35",{fontSize:9}),c("Tagged pilot campaign. KPI: cost per eligible registrant, identified→registered, ≥ 80 eligible",{fontSize:9}),dec("PILOT",AMB)],
 [c("3",{bold:true}),c("Show-up engine. WhatsApp/SMS reminders at T−7, T−2, T−0, QR ticket in calendar, friend-confirm. Targets the 23% of eligible registrants who did not come.",{fontSize:9}),c("+125 (+5pp × 2,500 eligible). Score 100",{align:"right",fontSize:9}),c("₹14k",{align:"right",fontSize:9}),c("1 ops lead + 2 volunteers. Build T−14; send T−7 to T−0",{fontSize:9}),c("Randomly remind half of eligible first. KPI: show-up treated vs control; reply rate",{fontSize:9}),dec("FUND",GRN)],
 [c("4",{bold:true}),c("Registration recovery. 700 identified people never registered; 160 opted out; 275 started the form. Nurture the 540 reachable with a shorter form.",{fontSize:9}),c("+47 (12% recovery [A]). Score 33",{align:"right",fontSize:9}),c("₹2k",{align:"right",fontSize:9}),c("1 owner. T−30 to T−7",{fontSize:9}),c("KPI: re-registration rate within 7 days of contact; min 100 contacted",{fontSize:9}),dec("FUND",GRN)],
 [c("5",{bold:true}),c("On-campus walk-in capture (gate booths, walk-in QR). Walk-ins were 6% of visitors but their source is not in the data.",{fontSize:9}),c("+60 per ₹10k if it works. Score 18",{align:"right",fontSize:9}),c("₹10k, unfunded (cap spent)",{align:"right",fontSize:9}),c("4 volunteers, event week",{fontSize:9}),c("Needs a source tag first; revisit if ≥ ₹10k is unspent at T−14",{fontSize:9}),dec("DEFER",MUT)],
],{x:0.35,y:1.18,w:12.63,colW:[0.3,3.6,1.5,1.7,1.9,2.55,0.78],rowH:[0.28,0.74,0.74,0.74,0.66,0.66],border:bd});
box(s,0.35,5.3,4.15,1.75,"Reconciliation to budget and slide 1",GRN);
s.addText("New money: 14k + 2k + 10k = ₹26k = ₹3.00L − ₹2.74L.\nFunded gross: 125 + 238 + 47 = 411; × 0.85 overlap = 349 net.\nBase: 2,050 observed + 349 = 2,399 (slide 1).\nPilot and idea 5 are the stretch (+339 net), not the base.",{x:0.5,y:5.62,w:3.9,h:1.4,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:2});
box(s,4.6,5.3,4.4,1.75,"Most consequential tradeoff",RED);
s.addText("Idea 1 gives up about 239 attendees we can see (paid/creators) to buy 477 at an assumed 1.6× marginal cost [A]. It stays positive until marginal cost reaches 3.2× the channel average (at 2.5× it nets only +67). I accept that risk because it needs no new money and is reversible in a week.",{x:4.75,y:5.62,w:4.15,h:1.4,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true});
box(s,9.1,5.3,3.88,1.75,"What I avoid, and start tomorrow",NAVY);
s.addText("Avoid: a larger paid/creator budget (₹295–₹337 per attendee) and city-wide brand ads (no evidence here).\nTomorrow: create the 'Group codes pilot' campaign in the Growth Center, assign 2 leads, and email 20 club presidents with codes.",{x:9.25,y:5.62,w:3.65,h:1.4,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:3});
foot(s,"Unit costs from CampusFest 2025 (H). Marginal multiplier 1.6×, overlap 0.85, confidence scores, and 12% recovery are planning assumptions (A). Workings: README 'Prioritization' and app/plan.py.");

// ---------------- SLIDE 3
s=p.addSlide(); head(s,"Scale, change or stop each bet on dated signals the dashboard and copilot both compute",
 "Pre-event leading indicators are computed by the app for any as-of date; verified attendance exists only from T (end of Day 1 first). App rule: scale ≤ 0.8× median cost per eligible and conversion ≥ median; 'change' ≥ 1.5×; < 80 eligible = too early.");
s.addTable([
 [h("Idea"),h("Biggest uncertainty"),h("Early signal and when"),h("Min sample · decision date"),h("SCALE if",{color:"FFFFFF",fill:{color:GRN}}),h("CHANGE if",{color:"FFFFFF",fill:{color:AMB}}),h("STOP if",{color:"FFFFFF",fill:{color:RED}}),h("Action")],
 [c("1 Rebalance",{bold:true,fontSize:9}),c("Marginal cost is really 1.6×, not higher",{fontSize:9}),c("Receiving channels' cost per eligible vs median, 7 days after step 1",{fontSize:9}),c("≥ 80 eligible per channel · T−68",{fontSize:9}),c("≤ 0.8× median and id→reg ≥ median",{fontSize:9}),c("0.8–1.5× median: hold second ₹35k",{fontSize:9}),c("≥ 1.5× median (app 'change')",{fontSize:9}),c("Release or return step 2; donors stay cut if ≥ 1.5× at T−7",{fontSize:9})],
 [c("2 Group codes",{bold:true,fontSize:9}),c("Codes bring new people, not relabelled existing ones",{fontSize:9}),c("Pilot cost per eligible and id→reg",{fontSize:9}),c("≥ 80 eligible · T−35",{fontSize:9}),c("≤ ₹118 and ≥ 80% id→reg: release ₹30k",{fontSize:9}),c("₹118–150: fix code mechanics, retest 7 days",{fontSize:9}),c("> ₹150 or < 60% id→reg",{fontSize:9}),c("Stop: return ₹10k, fund idea 5 pilot instead",{fontSize:9})],
 [c("3 Show-up engine",{bold:true,fontSize:9}),c("Reminders change behaviour, not just read receipts",{fontSize:9}),c("Reminder reply rate at T−2; then end of Day 1 show-up, treated vs control",{fontSize:9}),c("≥ 1,000 eligible per arm · T−2 and end Day 1",{fontSize:9}),c("Treated ≥ control + 3pp",{fontSize:9}),c("0 to +3pp: add buddy nudge for Day 2",{fontSize:9}),c("Negative, or Day-1 show-up < 49% (history 54%)",{fontSize:9}),c("Day-2 SMS push to eligible who have not attended",{fontSize:9})],
 [c("4 Recovery",{bold:true,fontSize:9}),c("12% recovery is plausible for abandoned starters",{fontSize:9}),c("Re-registration within 7 days of contact",{fontSize:9}),c("≥ 100 contacted · T−23",{fontSize:9}),c("≥ 10% (54 of 540)",{fontSize:9}),c("5–10%: shorten form",{fontSize:9}),c("< 5% after 14 days",{fontSize:9}),c("Stop outreach, keep ₹2k unspent",{fontSize:9})],
 [c("5 Walk-ins (deferred)",{bold:true,fontSize:9}),c("Where walk-ins come from is unknown",{fontSize:9}),c("Unspent budget at T−14 and a walk-in source tag exists",{fontSize:9}),c("T−14",{fontSize:9}),c("Both true: run ₹10k booths",{fontSize:9}),c("No tag: add the tag first",{fontSize:9}),c("No unspent budget",{fontSize:9}),c("Remain deferred",{fontSize:9})],
],{x:0.35,y:1.3,w:12.63,colW:[1.05,1.6,1.9,1.45,1.55,1.5,1.55,2.03],rowH:[0.3,0.66,0.62,0.66,0.52,0.52],border:bd});
box(s,0.35,4.78,6.2,2.27,"Dashboard signal → copilot recommendation → assigned task (real, as of 5 Apr 2025)",ACC);
s.addText([
 {text:"1  Dashboard: ",options:{bold:true}},{text:"Paid Social costs ₹155 per eligible registrant (1.73× the ₹90 median) and Creator Partners ₹220 (2.46×); both badge 'change'. No verified attendance exists yet.\n"},
 {text:"2  Copilot: ",options:{bold:true}},{text:"ranks all 7 campaigns, labels this a leading indicator, lists the hypothesis (low-intent clicks) separately from facts, and proposes 'Cap Creator Partners spend and add a reminder sequence'.\n"},
 {text:"3  Task: ",options:{bold:true}},{text:"owner Nisha Rao, due 7 Apr; saved once only after Confirm. After the event the same rule is validated: show-up was 59% and 60% for these two vs 77% overall [H]."}
],{x:0.5,y:5.1,w:5.95,h:1.9,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:3});
box(s,6.65,4.78,6.33,2.27,"Adapting before it is too late",NAVY);
s.addText([
 {text:"Budget cut: ",options:{bold:true}},{text:"−10% gives 2,036 and −20% gives 1,934 attendees. The copilot's what-if tool recomputes this from the same function the slides use.\n"},
 {text:"Lower show-up: ",options:{bold:true}},{text:"if the +5pp uplift is 0pp the base falls to 2,290 (−109); at +2.5pp it is 2,345.\n"},
 {text:"Cannot be known from the data: ",options:{bold:true}},{text:"whether any campaign caused attendance (attribution only), and audience college or age. Evidence needed: a 7-day holdout of one channel in one college cluster, and extra form fields.\n"},
 {text:"Honest limits: ",options:{bold:true}},{text:"thresholds were set from one historical event and should be re-based after the T−35 gate."}
],{x:6.8,y:5.1,w:6.05,h:1.9,fontFace:F,fontSize:9.5,color:"1B2438",margin:0,valign:"top",isTextBox:true,paraSpaceAfter:3});
foot(s,"Thresholds live in app/decisions.py (RULES) and are shown by the dashboard badges. ₹118 = 1.6 × ₹74 (College Partnerships' historical cost per eligible registrant); ₹150 ≈ 2×.");
const path = require("path");

p.writeFile({
  fileName: path.join(__dirname, "RISA_Growth_APM_Thurram_Sandeep.pptx")
}).then(() => console.log("PowerPoint generated successfully!"));