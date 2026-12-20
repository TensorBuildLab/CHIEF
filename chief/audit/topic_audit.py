"""Keyword audit: how much text each detailed operations topic has, by source authority grade.

    python chief/audit/topic_audit.py data/chief/gen/passages.jsonl chief/audit/topic_audit_<date>.json

A passage counts for a topic when the topic pattern matches at least twice; all of the passage tokens (chars/4) are
then credited to the topic. Grades: auth = federal manuals + open textbooks + O*NET, sw = software docs,
paper = research papers, comm = Wikipedia + Stack Exchange. `auth_docs` = distinct authoritative documents.
"""
import json, re, collections, sys
from multiprocessing import Pool
T = [  # (competency, topic, regex)
("T1","chillers",r"\bchillers?\b"),("T1","cooling towers",r"cooling towers?"),("T1","boilers",r"\bboilers?\b"),
("T1","steam systems and traps",r"steam traps?|condensate return|steam (system|distribution|header)"),
("T1","air handling units",r"air[- ]handling units?|\bAHUs?\b|air handlers?"),("T1","VAV systems",r"\bVAV\b|variable air volume"),
("T1","fan coils and unit ventilators",r"fan[- ]coils?|unit ventilators?"),("T1","heat pumps",r"heat pumps?"),
("T1","VRF systems",r"variable refrigerant flow|\bVRF\b|\bVRV\b"),("T1","rooftop and packaged units",r"rooftop units?|\bRTUs?\b|packaged (units?|air condition)"),
("T1","refrigeration and refrigerants",r"\brefrigerants?\b|refrigeration cycle"),("T1","pumps",r"centrifugal pumps?|pump (curve|seal|impeller)|cavitation|\bNPSH\b"),
("T1","fans, belts and drives",r"fan (belts?|curves?|laws?|bearings?)|belt (tension|drives?)|sheaves?"),
("T1","hydronic systems and balancing",r"hydronic|balancing valves?|chilled[- ]water (loop|piping|system)"),("T1","heat exchangers",r"heat exchangers?"),
("T1","thermal storage",r"thermal (energy )?storage|ice storage"),("T1","domestic hot water",r"domestic hot water|water heaters?"),
("T1","plumbing and backflow",r"backflow|plumbing fixtures?|sanitary drain|water closets?"),
("T1","water treatment",r"water treatment|corrosion inhibitors?|biocides?|scale inhibitors?|blowdown"),("T1","compressed air",r"compressed air|air compressors?"),
("T1","switchgear and breakers",r"switchgear|switchboards?|panelboards?|circuit breakers?"),("T1","transformers",r"\btransformers?\b"),
("T1","variable speed drives",r"variable[- ](frequency|speed) drives?|\bVFDs?\b|\bVSDs?\b"),("T1","electric motors",r"induction motors?|motor (windings?|bearings?|starters?|insulation)"),
("T1","emergency power and UPS",r"(emergency|standby|diesel) generators?|uninterruptible power|\bUPS\b|automatic transfer switch"),
("T1","lighting systems and controls",r"lighting controls?|luminaires?|ballasts?|occupancy sensors?"),
("T1","fire protection systems",r"sprinkler systems?|fire pumps?|fire alarm|standpipes?"),("T1","smoke control and dampers",r"smoke (control|dampers?)|fire dampers?"),
("T1","elevators and escalators",r"elevators?|escalators?"),("T1","envelope and roofing",r"roofing|roof membranes?|building envelope|curtain walls?|air barriers?"),
("T1","lab and kitchen exhaust",r"fume hoods?|kitchen (exhaust|hoods?)|laboratory ventilation"),("T1","data centre cooling",r"data cent(er|re)s?|\bCRACs?\b|\bCRAHs?\b"),
("T1","healthcare and cleanroom spaces",r"cleanrooms?|operating rooms?|isolation rooms?|pressure relationships?"),("T1","district energy and central plants",r"district (heating|cooling|energy)|central plants?"),
("T1","solar PV and batteries",r"photovoltaic|PV (systems?|arrays?|inverters?)|battery (energy )?storage"),("T1","EV charging",r"EV charg|electric vehicle (supply|charg)"),
("T1","combined heat and power",r"combined heat and power|cogeneration"),("T1","combustion and burners",r"combustion (analysis|efficiency|air)|flue gas|burners?"),
("T2","BAS in general",r"building automation|building management systems?|\bBAS\b|\bBMS\b|\bDDC\b"),("T2","BACnet",r"BACnet"),
("T2","Modbus, LonWorks, KNX",r"Modbus|LonWorks|LonTalk|\bKNX\b"),("T2","PID control and loop tuning",r"\bPID\b|proportional[- ]integral|loop tuning"),
("T2","sequences of operation",r"sequences? of operations?|control sequences?"),("T2","economizers",r"economi[sz]ers?"),
("T2","setpoint resets",r"(supply air temperature|static pressure|chilled water( supply)? temperature|hot water) reset|setpoint reset|trim and respond"),
("T2","sensors and calibration",r"calibrat\w+ (of )?(the )?(sensors?|transmitters?|thermostats?)|sensor calibration|thermistors?|\bRTDs?\b"),
("T2","actuators, valves, dampers",r"actuators?|control valves?|damper (linkage|actuators?)"),("T2","demand controlled ventilation",r"demand[- ]control(led)? ventilation|\bDCV\b|CO2[- ]based"),
("T2","scheduling and optimal start",r"optimal start|occupancy schedules?|time[- ]of[- ]day schedul"),("T2","alarm management",r"alarm (management|priorit\w+|floods?|rationali[sz]ation)|nuisance alarms?"),
("T2","trend logging",r"trend (logs?|data|logging)|trending"),("T2","point naming and semantic models",r"point nam(es|ing)|Haystack|Brick (schema|model)|semantic (models?|tags?)"),
("T2","pneumatic controls",r"pneumatic (controls?|thermostats?|actuators?)"),("T2","control system cybersecurity",r"cyber[- ]?security|network segmentation"),
("T3","operator rounds and logs",r"operator rounds|daily (rounds|logs?)|log ?sheets?|shift (logs?|turnover)|operating logs?"),
("T3","start-up and shutdown procedures",r"start[- ]?up procedures?|shut[- ]?down procedures?|seasonal (start|change)"),("T3","standard operating procedures",r"standard operating procedures?|\bSOPs?\b"),
("T3","water chemistry testing",r"water (chemistry|testing|analysis)|cycles of concentration"),("T3","filters and filter changes",r"filter (changes?|replacement|loading)|\bMERV\b"),
("T3","custodial and housekeeping",r"custodial|janitorial|housekeeping"),("T3","grounds, snow, pests",r"pest (control|management)|snow removal|grounds maintenance|landscap"),
("T3","waste and recycling",r"recycling|solid waste|waste (management|streams?)"),
("T4","preventive maintenance",r"preventive maintenance|\bPM (schedules?|programs?|tasks?)"),
("T4","predictive and condition-based maintenance",r"predictive maintenance|condition[- ]based|vibration analysis|thermograph|infrared (scan|inspection)|oil analysis"),
("T4","reliability-centred maintenance",r"reliability[- ]cent(er|re)d maintenance|\bRCM\b|failure modes? and effects|\bFMEA\b"),("T4","CMMS and work orders",r"\bCMMS\b|work orders?|computeri[sz]ed maintenance"),
("T4","spare parts and inventory",r"spare parts|storerooms?|inventory control"),("T4","lubrication, bearings, alignment",r"lubricat|bearings?|shaft alignment"),
("T4","maintenance metrics and backlog",r"maintenance backlog|deferred maintenance|mean time between|\bMTBF\b"),("T4","service contracts and contractors",r"(service|maintenance) contracts?|service providers?|outsourc"),
("T4","asset and condition assessment",r"condition assessments?|asset management|facility condition index|\bFCI\b"),
("T5","fault detection and diagnostics",r"fault detection|\bFDD\b|\bAFDD\b"),("T5","troubleshooting guidance",r"troubleshoot"),("T5","root cause analysis",r"root causes?"),
("T5","common HVAC faults",r"simultaneous heating and cooling|hunting|stuck (dampers?|valves?)|leaking valves?|short[- ]cycl"),
("T5","refrigerant charge and leaks",r"refrigerant (charge|leaks?)|superheat|subcooling"),("T5","low delta-T",r"low delta[- ]?T|delta[- ]T syndrome"),
("T5","electrical testing",r"megger|insulation resistance|multimeters?|clamp meters?|voltage (drop|imbalance|unbalance)"),
("T6","thermal comfort",r"thermal comfort|\bPMV\b|operative temperature"),("T6","ventilation and outdoor air",r"ventilation rates?|outdoor air(flow)?|outside air|air changes"),
("T6","indoor air contaminants",r"indoor air quality|\bIAQ\b|\bVOCs?\b|PM2\.5|radon|carbon monoxide"),("T6","humidity and mould",r"\bmou?ld\b|moisture (control|problems?)|dehumidif"),
("T6","Legionella and water hygiene",r"legionell"),("T6","air cleaning and UVGI",r"\bUVGI\b|ultraviolet germicidal|air cleaning|\bHEPA\b"),("T6","noise and acoustics",r"noise (control|criteria|levels?)|acoustic"),
("T6","lighting quality",r"illuminance|glare|daylight"),("T6","occupant comfort complaints",r"(occupant|tenant|comfort) complaints?|hot[- ]and[- ]cold calls?|too (hot|cold)"),
("T7","benchmarking",r"benchmark|energy use intensity|\bEUI\b|Portfolio Manager"),("T7","energy audits",r"energy audits?|walk[- ]through audits?|energy assessments?"),
("T7","measurement and verification",r"measurement and verification|\bM&V\b|IPMVP"),("T7","utility bills, rates, demand charges",r"utility (bills?|rates?|tariffs?)|demand charges?|time[- ]of[- ]use|peak demand"),
("T7","demand response and load shedding",r"demand response|load shed|grid[- ]interactive|demand flexib"),("T7","metering and submetering",r"sub-?meter|interval (data|meters?)|advanced meter"),
("T7","energy information systems",r"energy management (and )?information systems?|\bEMIS\b|energy information systems?|monitoring[- ]based"),
("T7","chiller plant optimisation",r"chiller plant|kW/ton|condenser water reset|chiller (staging|sequencing)"),("T7","boiler and combustion efficiency",r"boiler efficiency|combustion efficiency|excess air|stack temperature"),
("T7","retrofits and efficiency measures",r"energy conservation measures?|\bECMs?\b|energy efficiency measures?|retrofits?"),("T7","water efficiency",r"water (efficiency|conservation)|water use (intensity|reduction)|leak detection"),
("T7","energy management programmes",r"ISO 50001|energy management (plans?|programs?|systems?)"),
("T8","lockout/tagout",r"lockout|tagout|\bLOTO\b"),("T8","confined spaces",r"confined spaces?"),("T8","arc flash and electrical safety",r"arc[- ]flash|electrical safety|NFPA 70E|energized work"),
("T8","PPE and hazard communication",r"personal protective equipment|\bPPE\b|hazard communication|safety data sheets?"),("T8","asbestos and lead",r"asbestos|lead[- ]based paint"),
("T8","refrigerant regulations",r"Section 608|refrigerant (recovery|reclaim|management)|ozone[- ]depleting"),("T8","pressure vessels and relief valves",r"pressure vessels?|boiler inspect|relief valves?|safety valves?"),
("T8","fall protection and ladders",r"fall protection|ladder safety|scaffold"),("T8","hot work and fire safety",r"hot work|fire watch|fire extinguishers?"),
("T8","codes, inspections, permits",r"code compliance|authority having jurisdiction|\bAHJ\b|permits?"),
("T9","emergency plans and procedures",r"emergency (response|action|operations?) plans?|emergency procedures?|emergency preparedness"),("T9","power outages",r"power (outages?|failures?)|loss of power|black ?outs?"),
("T9","floods and water damage",r"flood|water intrusion|burst pipes?|water damage"),("T9","evacuation",r"evacuat"),
("T9","freeze and extreme weather",r"freeze protection|frozen (pipes?|coils?)|freezestat|heat waves?|extreme (heat|cold|weather)|hurricane|wildfire smoke"),
("T9","continuity and resilience",r"business continuity|resilien|disaster recovery"),("T9","gas and chemical releases",r"gas leaks?|chemical (spills?|releases?)|refrigerant release"),("T9","pandemic operation",r"pandemic|COVID|infectious aerosol"),
("T10","commissioning process",r"commissioning"),("T10","existing-building commissioning",r"retro-?commissioning|recommissioning|existing building commissioning|monitoring[- ]based commissioning|re-?tuning"),
("T10","functional and acceptance testing",r"functional (performance )?tests?|acceptance tests?|point[- ]to[- ]point"),("T10","testing, adjusting, balancing",r"testing,? adjusting,? and balancing|\bTAB\b|air balanc|water balanc"),
("T10","O&M manuals and turnover",r"O&M manuals?|systems manual|as[- ]built|record drawings"),("T10","operator training",r"operator training|training of (operat|maintenance)"),
("T11","capital planning and renewal",r"capital (planning|renewal|improvements?|budgets?)|reserve stud"),("T11","life-cycle cost",r"life[- ]cycle cost|\bLCCA?\b|net present value|payback"),
("T11","operating budgets",r"operating budgets?|budget(ing)? (process|variance)|O&M (costs?|budgets?)"),("T11","procurement and performance contracts",r"energy savings performance contract|\bESPC\b|\bESCO\b|procurement"),
("T11","staffing and workload",r"staffing (levels?|plans?|ratios?)|workload|full[- ]time equivalents?"),("T11","space management",r"space (management|planning|utili[sz]ation)"),
("T11","equipment service life and replacement",r"service life|useful life|replacement (plans?|schedules?)"),
("T12","tenant and occupant relations",r"(tenant|occupant) (communication|relations|engagement|satisfaction|surveys?)"),("T12","service requests and help desk",r"customer service|help ?desk|service requests?"),
("T12","supervision and team management",r"supervis(e|ion|ors?)|performance (reviews?|evaluations?)"),("T12","training and certification of staff",r"certification|apprentice|on[- ]the[- ]job training|competenc"),
("T12","leases and tenant charges",r"\bleases?\b|tenant improvements?|after[- ]hours"),("T12","reporting and record keeping",r"monthly reports?|management reports?|record[- ]?keeping"),
("T13","decarbonisation and electrification",r"decarboni[sz]|electrification|net[- ]zero|carbon neutral"),("T13","greenhouse gas accounting",r"greenhouse gas|\bGHG\b|carbon (emissions?|footprint)"),
("T13","green building certification",r"\bLEED\b|BREEAM|Green Mark"),("T13","low-GWP refrigerant transition",r"global warming potential|\bGWP\b|\bA2L\b"),
("T13","renewable energy procurement",r"renewable energy (certificates?|credits?|procure)|power purchase agreements?"),("T13","building performance standards",r"building performance standards?|\bBEPS\b|Local Law 97|energy disclosure"),
("T14","analytics and dashboards",r"data analytics|dashboards?|visuali[sz]ation"),("T14","digital twins and BIM",r"digital twins?|\bBIM\b|building information model"),
("T14","IoT and wireless sensing",r"\bIoT\b|internet of things|wireless sensors?"),("T14","data quality",r"data quality|missing data|data cleaning|outliers?"),
("T14","advanced control and machine learning",r"model predictive control|\bMPC\b|machine learning|reinforcement learning"),("T14","regression and degree days",r"regression|degree[- ]days?"),
]
RX = [re.compile(r, re.I) for _, _, r in T]
GR = {"federal": 0, "oer": 0, "onet": 0, "swdocs": 1, "papers": 2, "wiki": 3, "stackexchange": 3}
def work(lines):
    tok = [[0.0] * 4 for _ in T]; docs = [set() for _ in T]
    for l in lines:
        r = json.loads(l); g = GR[r["group"]]; x = r["text"]; n = len(x) / 4
        for i, rx in enumerate(RX):
            it = rx.finditer(x); c = 0
            for _ in it:
                c += 1
                if c >= 2: break
            if c >= 2:
                tok[i][g] += n
                if g == 0: docs[i].add(r["doc"])
    return tok, docs
if __name__ == "__main__":
    src = sys.argv[1]; out = sys.argv[2]
    def chunks():
        buf = []
        for l in open(src):
            buf.append(l)
            if len(buf) >= 400: yield buf; buf = []
        if buf: yield buf
    tok = [[0.0] * 4 for _ in T]; docs = [set() for _ in T]
    with Pool(64) as p:
        for t, d in p.imap_unordered(work, chunks()):
            for i in range(len(T)):
                for g in range(4): tok[i][g] += t[i][g]
                docs[i] |= d[i]
    res = [dict(comp=c, topic=n, auth_tok=tok[i][0], auth_docs=len(docs[i]), sw_tok=tok[i][1], paper_tok=tok[i][2], comm_tok=tok[i][3]) for i, (c, n, _) in enumerate(T)]
    json.dump(res, open(out, "w"), indent=1)
    print(len(T), "topics")
    for r in sorted(res, key=lambda r: r["auth_tok"]):
        print(f"{r['comp']:4s} {r['topic']:42s} auth {r['auth_tok']/1e3:7.0f}k tok in {r['auth_docs']:3d} docs | sw {r['sw_tok']/1e3:6.0f}k | papers {r['paper_tok']/1e6:6.2f}M | community {r['comm_tok']/1e6:5.2f}M")
