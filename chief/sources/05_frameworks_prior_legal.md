# 05 - Competency frameworks, prior work, and legal status (ASHRAE & codes)

_Compiled 2026-11-11. Machine-readable version: `05_frameworks_prior_legal.json`. Not legal advice._

## TL;DR

- **Backbone taxonomy:** BBWG Building Operations Professional JTA (5 duties / 42 tasks, weighted) + O*NET (CC BY 4.0, redistributable verbatim) for occupations; crosswalk to IFMA 11, BOC, CEM, ASHRAE BCxP/OPMP as labels only.
- **Correction to brief:** BBWG JTAs are *not* public domain - copyright was transferred to NIBS in 2015 ("All rights reserved"), download requires registration + Terms of Use. Use task names as labels, don't mirror the PDFs.
- **ASHRAE OPMP is being sunset** (certifications expire Dec 31, 2027 per ASHRAE page snippet) - cite it, but anchor on BBWG/O*NET.
- **Prior work gap:** no open, competency-structured, license-clean building-operations corpus/benchmark exists; closest are tiny single-site QA sets, narrow FDD, Brick-QA, AECBench (Chinese AEC), AssetOpsBench (industrial).
- **Legal:** PRO (D.C. Cir. 2023) and UpCodes (3d Cir. 2026) protect posting *incorporated* standards to inform about the law - not training/redistribution. ROSS (3d Cir. Sept 2026) shows training a competing tool on copyrighted text can fail fair use. Public corpus: no standards/Handbook text; private extension: lawfully bought copies, RAG preferred, no weight release.

## 1. Competency frameworks

### BBWG Job Task Analysis: Building Operations Professional

- **Owner:** NIBS CWCC (originally NREL/DOE)  
- **URL:** https://nibs.org/wp-content/uploads/2025/04/AT03c_BldgOpsProf_JTA.pdf  
- **Landing:** https://nibs.org/bbwg/
- **Date:** Feb-Dec 2014 (DACUM, validated by survey)
- **License:** Prepared under NREL Subcontract AXL-4-42107-01 for DOE Better Buildings Workforce Guidelines; 'Copyright of completed Job Task Analysis transferred to National Institute of Building Sciences Commercial Workforce Credentialing Council in February 2015' and '©National Institute of Building Sciences 2015. All rights reserved.' Free download, but NIBS BBWG page requires registration and acceptance of Terms of Use. NOT public domain despite federal funding.
- **Use in corpus:** Use duty/task names as taxonomy labels (facts/short phrases) with citation; do not redistribute PDF or long verbatim tables.
- **Verified:** True
- **Job description:** Manages the maintenance and operation of building systems and installed equipment, and performs general maintenance to maintain the building's operability, optimize building performance, and ensure the comfort, productivity and safety of the building occupants.

- **A. Supervising Personnel** (8%): 1 Develop workload analyses; 2 Analyze staffing productivity; 3 Supervise building staff; 4 Secure outside service providers
- **B. Conduct Planning Activities** (15%): 1 Update procedures (SOPs, BOPs, operating plans, emergency plans); 2 Develop equipment operations plans; 3 Develop planned maintenance schedules; 4 Contribute to construction standards and guidelines; 5 Contribute to capital renewal plans; 6 Conduct data management activities
- **C. Operating Buildings** (50%): 1 Perform workplace hazard assessments; 2 Participate in emergency drills; 3 Manage the PPE program; 4 Manage third party inspections; 5 Respond to building emergencies; 6 Manage building securities; 7 Coordinate/conduct occupant training; 8 Conduct risk management activities; 9 Manage responses to inclement weather conditions/issues; 10 Respond to tenant requests/issues; 11 Conduct equipment checks; 12 Conduct daily rounds; 13 Coordinate facility operations (normal); 14 Coordinate facility operations (other than normal); 15 Manage the work order process; 16 Investigate indoor environmental quality; 17 Conduct tenant relations activities; 18 Manage consumables; 19 Manage outside facility contractors/service providers; 20 Manage environmental requirements (permits, etc.); 21 Implement an energy management program; 22 Maintain the facility and systems; 23 Conduct facility repair activities
- **D. Optimizing the Facility** (20%): 1 Conduct measurement and verification activities; 2 Analyze system performance; 3 Identify cost saving measures; 4 Respond to changing energy costs; 5 Optimize system performance; 6 Identify sustainability opportunities
- **E. Contributing to Budgeting Activities** (7%): 1 Contribute to long-term facility budget plan (5 years); 2 Contribute to facility operations budget; 3 Contribute to capital improvement budget(s)

**Building systems knowledge (Table 3):** Air compressor and distribution system; Air distribution system; Building automation system; Building control system; Building envelope; Chilled water system; Combined heat and power system; Communication systems; Condenser water system; Conveyance systems; Cooling generation equipment; District energy systems; Domestic hot water system; Electrical power system; Elevator/escalator systems; Emergency alert systems; Energy metering and monitoring system; Energy recovery system; Fresh air systems; Fuel storage and distribution systems (USTs, ASTs); Heat generation equipment; HVAC control system; HVACR system; Irrigation equipment; Life safety systems; Lighting control system; Lighting system; Onsite energy generation (CHP, PV, wind, thermal, generators); Potable cold water system; Primary sewer/gray water systems; Process systems and controls; Pumps and pumping system; Renewable energy system; Specialty exhaust systems; Standpipe/sprinkler systems; Steam and hot water system; Steam distribution system; Thermal energy storage system; UPS / building energy storage systems; Variable drive system; Water distribution and control system

**Specialized knowledge (selected from Table 2):** Psychrometrics; Heat transfer; Fluid dynamics; Control theory; Sequence of operations; Normal equipment operating parameters/limits; Failure modes; Root cause analysis techniques; Indicators of problems with equipment; Interpreting equipment test readings; Lock-out/tag-outs; Refrigerant recovery techniques; Demand management strategies; Rate schedules for utilities; Basic utility bill analysis; Benchmarking; Baselines; Energy load profiles; IPMVP / M&V; Remote system fluency (DDC); Work order processes / CMMS; Levels of maintenance; recommended maintenance schedules; Expected life of major building components; Life cycle costing; break-even analysis; Incident command systems / NIMS; Interim life safety measures (fire watch); Infection control; contaminant limits; asbestos (ACM/PACM); OSHA safety codes; PPE; SDS/GHS; EPA regulations; permitting; ADA; Tenant/occupant requirements and tolerances; Service level agreements; RFP process; contracts

_Notes:_ Table 4 also lists general math/measurement knowledge; Tables list tools, software, codes & standards and chemical analysis kits.

### BBWG JTA: Energy Manager

- **Owner:** NIBS CWCC  
- **URL:** https://nibs.org/wp-content/uploads/2025/04/AT03d_BldgEnergyMgr_JTA.pdf  
- **Landing:** https://nibs.org/bbwg/
- **Date:** Jan 2014 DACUM
- **License:** Prepared under NREL Subcontract AXL-4-42107-01 for DOE Better Buildings Workforce Guidelines; 'Copyright of completed Job Task Analysis transferred to National Institute of Building Sciences Commercial Workforce Credentialing Council in February 2015' and '©National Institute of Building Sciences 2015. All rights reserved.' Free download, but NIBS BBWG page requires registration and acceptance of Terms of Use. NOT public domain despite federal funding.
- **Use in corpus:** taxonomy labels only
- **Verified:** True
- **Job description:** Responsible for managing and continually improving energy performance in commercial buildings by establishing and maintaining an energy program management system that supports the mission and goals of the organization.

- **A. Planning Effective Energy Management** (29%): 1 Identify the energy management scope; 2 Develop energy management policies and objectives; 3 Assess energy usage; 4 Identify energy performance baselines; 5 Planning energy audits; 6 Identify energy opportunities; 7 Prioritize energy opportunities; 8 Consult on capital (non-energy) projects; 9 Coordinate with other departments/divisions
- **B. Managing Energy Information** (11%): 1 Gather energy management data (utility, weather, etc.); 2 Analyze energy management data; 3 Complete reports (internal and external)
- **C. Implementing the Energy Management Program** (20%): 1 Implement managerial initiatives (training, procurement, communication, design standards); 2 Coordinate team resources; 3 Evaluate results of managerial initiatives; 4 Manage ongoing commissioning
- **D. Managing Budgets and Finances** (13%): 1 Audit utility invoices; 2 Forecast energy costs; 3 Procure cost effective energy sources; 4 Prepare budgets
- **E. Implementing Energy Efficient Projects** (22%): 1 Plan project implementation; 2 Implement energy projects; 3 Conduct project close-out activities; 4 Monitor project performance
- **F. Managing Energy Communications** (5%): 1 Advocate for energy conservation; 2 Communicate energy information to senior management; 3 Coordinate energy program with external parties

### BBWG JTA: Building Energy Auditor

- **Owner:** NIBS CWCC  
- **URL:** https://nibs.org/wp-content/uploads/2025/04/AT03a_BldgEnergyAuditor_JTA.pdf  
- **Landing:** https://nibs.org/bbwg/
- **Date:** Feb 2014 DACUM
- **License:** Prepared under NREL Subcontract AXL-4-42107-01 for DOE Better Buildings Workforce Guidelines; 'Copyright of completed Job Task Analysis transferred to National Institute of Building Sciences Commercial Workforce Credentialing Council in February 2015' and '©National Institute of Building Sciences 2015. All rights reserved.' Free download, but NIBS BBWG page requires registration and acceptance of Terms of Use. NOT public domain despite federal funding.
- **Use in corpus:** taxonomy labels only
- **Verified:** True
- **Job description:** Energy solutions professional who assesses building systems and site conditions; analyzes and evaluates equipment and energy usage; and recommends strategies to optimize building resource utilization.

- **A. Communicating with Stakeholders** (5%): 1 Identify the owner's project team; 2 Review the scope and process with the client
- **B. Developing the Action Plan** (7%): 1 Conduct pre-audit activities; 2 Generate preliminary list of systems and assemblies to be audited; 3 Determine audit tools and forms; 4 Determine project schedule; 5 Identify safety and access requirements of the facility
- **C. Conducting Pre-site Visit Data Collection Activities** (4%): 1 Obtain utility information; 2 Obtain facility data from point of contact; 3 Gather historical weather data
- **D. Collecting Data On-site** (21%): 1 Obtain information from facility staff; 2 Obtain information from facility occupants; 3 Assess the building envelope; 4 Assess building systems and components
- **E. Analyzing Building Performance Data** (25%): 1 Establish energy and cost baseline; 2 Establish benchmarks; 3 Disaggregate the energy end use breakdown
- **F. Identifying Opportunities for Improving Building Performance** (30%): 1 Identify deviations from best practices; 2 Determine energy impact of each measure; 3 Estimate implementation cost; 4 Conduct an economic analysis
- **G. Producing the Deliverable** (8%): 1 Write a summary audit report

### BBWG JTA: Building Commissioning Professional

- **Owner:** NIBS CWCC  
- **URL:** https://nibs.org/wp-content/uploads/2025/04/AT03b_BldgCommProf_JTA.pdf  
- **Landing:** https://nibs.org/bbwg/
- **Date:** Feb 2014 DACUM
- **License:** Prepared under NREL Subcontract AXL-4-42107-01 for DOE Better Buildings Workforce Guidelines; 'Copyright of completed Job Task Analysis transferred to National Institute of Building Sciences Commercial Workforce Credentialing Council in February 2015' and '©National Institute of Building Sciences 2015. All rights reserved.' Free download, but NIBS BBWG page requires registration and acceptance of Terms of Use. NOT public domain despite federal funding.
- **Use in corpus:** taxonomy labels only
- **Verified:** True
- **Job description:** Leads, plans, coordinates and manages a commissioning team to implement commissioning processes in new and existing buildings.

- **A. Managing Commissioning Projects** (18%): 1 Identify scope; 2 Develop Cx team; 3 Manage Cx budget; 4 Identify Cx deliverables; 5 Participate in VE activities; 6 Review project documents; 7 Monitor construction schedule; 8 Participate in project meetings; 9 Conduct Cx meetings; 10 Track deficiencies (issues log); 11 Facilitate risk assessment; 12 Assess pass/fail criteria for functional test results; 13 Identify tasks for completion of Cx processes
- **B. Preparing Commissioning Documentation** (19%): 1 Assist in developing the OPR/CFR; 2 Create system/equipment list; 3 Create Cx tracking metrics; 4 Develop Cx plan; 5 Develop Cx schedules; 6 Develop communications plans; 7 Create Cx specifications; 8 Write system verification checklists; 9 Create FPTs; 10 Determine site visit protocols; 11 Develop issues logs; 12 Document Cx meetings; 13 Write Cx reports; 14 Create systems manuals; 15 Develop end of warranty review process
- **C. Conducting Commissioning Activities** (24%): 1 Plan Cx construction activities; 2 Monitor Cx construction activities; 3 Facilitate completion of construction checklists; 4 Facilitate the acceptance phase
- **D. Managing Training Activities** (4%): 1 Develop training plan; 2 Facilitate training coordination meeting; 3 Facilitate training activities; 4 Conduct training follow-up
- **E. Completing Warranty Phase Activities** (5%): 1 Facilitate off-season testing; 2 Troubleshoot facility issues; 3 Measure energy performance; 4 Facilitate end of warranty meeting
- **F. Conducting Existing Building Commissioning** (23%): 1 Determine scope; 2 Conduct building performance assessment; 3 Prepare a CFR; 4 Conduct systems assessment; 5 Conduct site investigation; 6 Recommend corrections and improvements; 7 Oversee implementation of corrective measures; 8 Conduct performance verifications
- **G. Conducting On-Going Commissioning** (7%): 1 Measure IEQ performance; 2 Evaluate building systems performance; 3 Review building operating plan; 4 Review maintenance activities; 5 Accommodate space/function changes; 6 Implement corrective actions; 7 Publish measurement and performance results to stakeholders

### BBWG JTA: Building Operations Journey-worker (technician level)

- **Owner:** NIBS CWCC  
- **URL:** https://nibs.org/wp-content/uploads/2025/04/AT03e_BldgOperationsJrnyWkr_.pdf  
- **Landing:** https://nibs.org/bbwg/
- **Date:** c. 2015-2016
- **License:** Prepared under NREL Subcontract AXL-4-42107-01 for DOE Better Buildings Workforce Guidelines; 'Copyright of completed Job Task Analysis transferred to National Institute of Building Sciences Commercial Workforce Credentialing Council in February 2015' and '©National Institute of Building Sciences 2015. All rights reserved.' Free download, but NIBS BBWG page requires registration and acceptance of Terms of Use. NOT public domain despite federal funding.
- **Use in corpus:** PDF is AES-encrypted; text not extracted here. Per NIBS it is derived from the Building Operations Professional JTA. Extract manually (open in a PDF viewer) if technician-level granularity is needed.
- **Verified:** False


### O*NET 31.0 Database (USDOL/ETA)

- **Owner:** U.S. Department of Labor / ETA  
- **URL:** https://www.onetcenter.org/database.html  
- **Download:** https://www.onetcenter.org/dl_files/database/db_31_0_text.zip (also excel/mysql/jsonld/etc.)
- **Date:** O*NET 31.0, August 2026 release
- **License:** CC BY 4.0. Quote (onetcenter.org/license_db.html): 'the content of the O*NET 31.0 Database is licensed under a Creative Commons Attribution 4.0 International License.' Required attribution: 'This page includes information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.' If modified add: '[name] has modified all or some of this information. USDOL/ETA has not approved, endorsed, or tested these modifications.'
- **Use in corpus:** Fully redistributable with attribution: task statements can be copied verbatim into the public corpus/taxonomy. Relevant files: Task Statements.txt, Tasks to DWAs.txt, GWAs to IWAs to DWAs.txt, Knowledge.txt, Essential Skills.txt (renamed from Skills in 31.0), Technology/Software Skills.txt, Emerging Tasks.txt, Work Context.txt.
- **Verified:** True


#### O*NET 11-3013.00 Facilities Managers (11 tasks)

_Plan, direct, or coordinate operations and functionalities of facilities and buildings. May include surrounding grounds or multiple facilities of an organization's campus._

- Monitor the facility to ensure that it remains safe, secure, and well-maintained.
- Oversee the maintenance and repair of machinery, equipment, and electrical and mechanical systems.
- Oversee construction and renovation projects to improve efficiency and to ensure that facilities meet environmental, health, and security standards, and comply with government regulations.
- Plan, administer, and control budgets for contracts, equipment, and supplies.
- Participate in architectural and engineering planning and design, including space and installation management.
- Set goals and deadlines for the department.
- Conduct classes to teach procedures to staff.
- Prepare and review operational reports and schedules to ensure accuracy and efficiency.
- Acquire, distribute and store supplies.
- Dispose of, or oversee the disposal of, surplus or unclaimed property.
- Manage leasing of facility space.

Top knowledge (importance): Customer and Personal Service (4.37), Administration and Management (4.21), English Language (3.77), Public Safety and Security (3.47), Personnel and Human Resources (3.41), Mechanical (3.36), Building and Construction (3.32), Administrative (3.31), Psychology (3.29), Education and Training (3.27)  
Top skills: Speaking (3.88), Reading Comprehension (3.75), Monitoring (3.75), Critical Thinking (3.75), Active Listening (3.75), Writing (3.25), Active Learning (3.12), Learning Strategies (3.00)

#### O*NET 51-8021.00 Stationary Engineers and Boiler Operators (25 tasks)

_Operate or maintain stationary engines, boilers, or other mechanical equipment to provide utilities for buildings or industrial processes. Operate equipment such as steam engines, generators, motors, turbines, and steam boilers._

- Operate or tend stationary engines, boilers, and auxiliary equipment, such as pumps, compressors, or air-conditioning equipment, to supply and maintain steam or heat for buildings, marine vessels, or pneumatic tools.
- Activate valves to maintain required amounts of water in boilers, to adjust supplies of combustion air, and to control the flow of fuel into burners.
- Monitor boiler water, chemical, and fuel levels, and make adjustments to maintain required levels.
- Analyze problems and take appropriate action to ensure continuous and reliable operation of equipment and systems.
- Observe and interpret readings on gauges, meters, and charts registering various aspects of boiler operation to ensure that boilers are operating properly.
- Maintain daily logs of operation, maintenance, and safety activities, including test results, instrument readings, and details of equipment malfunctions and maintenance work.
- Test boiler water quality or arrange for testing and take necessary corrective action, such as adding chemicals to prevent corrosion and harmful deposits.
- Monitor and inspect equipment, computer terminals, switches, valves, gauges, alarms, safety devices, and meters to detect leaks or malfunctions and to ensure that equipment is operating efficiently and safely.
- Switch from automatic to manual controls and isolate equipment mechanically and electrically to allow for safe inspection and repair work.
- Perform or arrange for repairs, such as complete overhauls, replacement of defective valves, gaskets, or bearings, or fabrication of new parts.
- Adjust controls and/or valves on equipment to provide power, and to regulate and set operations of system or industrial processes.
- Clean and lubricate boilers and auxiliary equipment and make minor adjustments as needed, using hand tools.
- Develop operation, safety, and maintenance procedures or assist in their development.
- Test electrical systems to determine voltages, using voltage meters.
- Contact equipment manufacturers or appropriate specialists when necessary to resolve equipment problems.
- Weigh, measure, and record fuel used.
- Receive instructions from steam engineers regarding steam plant and air compressor operations.
- Install burners and auxiliary equipment, using hand tools.
- Check the air quality of ventilation systems and make adjustments to ensure compliance with mandated safety codes.
- Provide assistance to plumbers in repairing or replacing water, sewer, or waste lines, and in daily maintenance activities.
- Fire coal furnaces by hand or with stokers and gas- or oil-fed boilers, using automatic gas feeds or oil pumps.
- Supervise the work of assistant stationary engineers, turbine operators, boiler tenders, or air conditioning and refrigeration operators and mechanics.
- Investigate and report on accidents.
- Operate mechanical hoppers and provide assistance in their adjustment and repair.
- Ignite fuel in burners, using torches or flames.

Top knowledge (importance): Mechanical (4.06), Chemistry (3.40), Public Safety and Security (3.32), Physics (3.18), Engineering and Technology (3.16), English Language (3.10), Computers and Electronics (3.08), Mathematics (3.07), Production and Processing (3.06), Building and Construction (2.97)  
Top skills: Critical Thinking (3.25), Active Listening (3.25), Reading Comprehension (3.12), Monitoring (3.12), Active Learning (3.12), Speaking (3.00), Writing (2.88), Science (2.25)

#### O*NET 49-9021.00 Heating, Air Conditioning, and Refrigeration Mechanics and Installers (30 tasks)

_Install or repair heating, central air conditioning, HVAC, or refrigeration systems, including oil burners, hot-air furnaces, and heating stoves._

- Discuss heating or cooling system malfunctions with users to isolate problems or to verify that repairs corrected malfunctions.
- Test electrical circuits or components for continuity, using electrical test equipment.
- Repair or replace defective equipment, components, or wiring.
- Lay out and connect electrical wiring between controls and equipment, according to wiring diagrams, using electrician's hand tools.
- Schedule work with customers and initiate work orders, house requisitions, and orders from stock.
- Estimate, order, pick up, deliver, and install materials and supplies needed to maintain equipment in good working condition.
- Install, connect, or adjust thermostats, humidistats, or timers.
- Comply with all applicable standards, policies, or procedures, such as safety procedures or the maintenance of a clean work area.
- Repair or service heating, ventilating, and air conditioning (HVAC) systems to improve efficiency, such as by changing filters, cleaning ducts, and refilling non-toxic refrigerants.
- Test pipes, lines, components, and connections for leaks.
- Braze or solder parts to repair defective joints and leaks.
- Recommend, develop, or perform preventive or general maintenance procedures, such as cleaning, power-washing, or vacuuming equipment, oiling parts, or changing filters.
- Keep records of repairs and replacements made and causes of malfunctions.
- Record and report time, materials, faults, deficiencies, or other unusual occurrences on work orders.
- Adjust system controls to settings recommended by manufacturer to balance system.
- Perform mechanical overhauls and refrigerant reclaiming.
- Install expansion and control valves, using acetylene torches and wrenches.
- Inspect and test systems to verify system compliance with plans and specifications or to detect and locate malfunctions.
- Connect heating or air conditioning equipment to fuel, water, or refrigerant source to form complete circuit.
- Mount compressor, condenser, and other components in specified locations on frames, using hand tools and acetylene welding equipment.
- Study blueprints, design specifications, or manufacturers' recommendations to ascertain the configuration of heating or cooling equipment components and to ensure the proper installation of components.
- Install auxiliary components to heating or cooling equipment, such as expansion or discharge valves, air ducts, pipes, blowers, dampers, flues, or stokers.
- Install or repair self-contained ground source heat pumps or hybrid ground or air source heat pumps to minimize carbon-based energy consumption and reduce carbon emissions.
- Install or repair air purification systems, such as specialized filters or ultraviolet (UV) light purification systems.
- Supervise and instruct assistants.
- Lay out reference points for installation of structural and functional components, using measuring instruments.
- Measure, cut, thread, or bend pipe or tubing, using pipe fitter's tools.
- Install dehumidifiers or related equipment for spaces that require cool, dry air to operate efficiently, such as computer rooms.
- Lift and align components into position, using hoist or block and tackle.
- Cut or drill holes in floors, walls, or roof to install equipment, using power saws or drills.

Top knowledge (importance): Building and Construction (4.53), Customer and Personal Service (4.37), Mechanical (4.29), Administration and Management (3.93), Education and Training (3.90), Mathematics (3.86), Public Safety and Security (3.77), Design (3.57), Administrative (3.57), Production and Processing (3.52)  
Top skills: Critical Thinking (3.62), Reading Comprehension (3.25), Speaking (3.00), Monitoring (3.00), Active Listening (3.00), Active Learning (3.00), Writing (2.88), Mathematics (2.62)

#### O*NET 17-2199.03 Energy Engineers, Except Wind and Solar (21 tasks)

_Design, develop, or evaluate energy-related projects or programs to reduce energy costs or improve energy efficiency during the designing, building, or remodeling stages of construction. May specialize in electrical systems; heating, ventilation, and air-conditioning (HVAC) systems; green buildings; lighting; air quality; or energy procurement._

- Identify and recommend energy savings strategies to achieve more energy-efficient operation.
- Collect data for energy conservation analyses, using jobsite observation, field inspections, or sub-metering.
- Monitor and analyze energy consumption.
- Prepare energy-related project reports or related documentation.
- Monitor energy related design or construction issues, such as energy engineering, energy management, or sustainable design.
- Conduct energy audits to evaluate energy use and to identify conservation and cost reduction measures.
- Analyze, interpret, or create graphical representations of energy data, using engineering software.
- Train personnel or clients on topics such as energy management.
- Advise clients or colleagues on topics such as climate control systems, energy modeling, data logging, sustainable design, or energy auditing.
- Perform energy modeling, measurement, verification, commissioning, or retro-commissioning.
- Verify energy bills and meter readings.
- Review architectural, mechanical, or electrical plans or specifications to evaluate energy efficiency.
- Inspect or monitor energy systems, including heating, ventilating, and air conditioning (HVAC) or daylighting systems to determine energy use or potential energy savings.
- Manage the development, design, or construction of energy conservation projects to ensure acceptability of budgets and time lines, conformance to federal and state laws, or adherence to approved specifications.
- Direct the implementation of energy management projects.
- Promote awareness or use of alternative or renewable energy sources.
- Recommend best fuel for specific sites or circumstances.
- Write or install energy management routines for building automation systems.
- Research renewable or alternative energy systems or technologies, such as solar thermal or photovoltaic energy.
- Review or negotiate energy purchase agreements.
- Consult with construction or renovation clients or other engineers on topics such as Leadership in Energy and Environmental Design (LEED) or Green Buildings.

Top knowledge (importance): Engineering and Technology (4.60), Mathematics (4.25), Mechanical (4.21), Building and Construction (4.10), Design (3.90), English Language (3.75), Customer and Personal Service (3.55), Physics (3.45), Computers and Electronics (3.25), Economics and Accounting (3.20)  
Top skills: Reading Comprehension (4.12), Writing (4.00), Critical Thinking (4.00), Active Listening (4.00), Active Learning (4.00), Speaking (3.88), Science (3.88), Monitoring (3.88)

#### O*NET 47-4011.01 Energy Auditors (21 tasks)

_Conduct energy audits of buildings, building systems, or process systems. May also conduct investment grade audits of buildings or systems._

- Identify and prioritize energy-saving measures.
- Prepare audit reports containing energy analysis results or recommendations for energy cost savings.
- Identify any health or safety issues related to planned weatherization projects.
- Identify opportunities to improve the operation, maintenance, or energy efficiency of building or process systems.
- Calculate potential for energy savings.
- Inspect or evaluate building envelopes, mechanical systems, electrical systems, or process systems to determine the energy consumption of each system.
- Analyze technical feasibility of energy-saving measures, using knowledge of engineering, energy production, energy use, construction, maintenance, system operation, or process systems.
- Examine commercial sites to determine the feasibility of installing equipment that allows building management systems to reduce electricity consumption during peak demand periods.
- Recommend energy-efficient technologies or alternate energy sources.
- Collect and analyze field data related to energy usage.
- Measure energy usage with devices such as data loggers, universal data recorders, light meters, sling psychrometers, psychrometric charts, flue gas analyzers, amp probes, watt meters, volt meters, thermometers, or utility meters.
- Educate customers on energy efficiency or answer questions on topics such as the costs of running household appliances or the selection of energy-efficient appliances.
- Perform tests such as blower-door tests to locate air leaks.
- Prepare job specification sheets for home energy improvements, such as attic insulation, window retrofits, or heating system upgrades.
- Inspect newly installed energy-efficient equipment to ensure that it was installed properly and is performing according to specifications.
- Analyze energy bills, including utility rates or tariffs, to gather historical energy usage data.
- Quantify energy consumption to establish baselines for energy use or need.
- Determine patterns of building use to show annual or monthly needs for heating, cooling, lighting, or other energy needs.
- Compare existing energy consumption levels to normative data.
- Oversee installation of equipment such as water heater wraps, pipe insulation, weatherstripping, door sweeps, or low-flow showerheads to improve energy efficiency.
- Verify income eligibility of participants in publicly financed weatherization programs.

Top knowledge (importance): Customer and Personal Service (4.17), Mathematics (4.00), Building and Construction (4.00), Engineering and Technology (3.79), Mechanical (3.71), Physics (3.64), English Language (3.38), Sales and Marketing (3.28), Design (3.21), Education and Training (3.17)  
Top skills: Speaking (3.88), Reading Comprehension (3.88), Critical Thinking (3.75), Active Listening (3.75), Writing (3.62), Monitoring (3.38), Mathematics (3.38), Active Learning (3.12)

#### O*NET 49-9071.00 Maintenance and Repair Workers, General (27 tasks)

_Perform work involving the skills of two or more maintenance or craft occupations to keep machines, mechanical equipment, or the structure of a building in repair. Duties may involve pipe fitting; HVAC maintenance; insulating; welding; machining; carpentry; repairing electrical or mechanical equipment; installing, aligning, and balancing new equipment; and repairing buildings, floors, or stairs._

- Perform routine maintenance, such as inspecting drives, motors, or belts, checking fluid levels, replacing filters, or doing other preventive maintenance actions.
- Inspect, operate, or test machinery or equipment to diagnose machine malfunctions.
- Adjust functional parts of devices or control instruments, using hand tools, levels, plumb bobs, or straightedges.
- Repair machines, equipment, or structures, using tools such as hammers, hoists, saws, drills, wrenches, or equipment such as precision measuring instruments or electrical or electronic testing devices.
- Order parts, supplies, or equipment from catalogs or suppliers.
- Diagnose mechanical problems and determine how to correct them, checking blueprints, repair manuals, or parts catalogs, as necessary.
- Design new equipment to aid in the repair or maintenance of machines, mechanical equipment, or building structures.
- Assemble, install, or repair wiring, electrical or electronic components, pipe systems, plumbing, machinery, or equipment.
- Clean or lubricate shafts, bearings, gears, or other parts of machinery.
- Estimate costs to repair machinery, equipment, or building structures.
- Align and balance new equipment after installation.
- Record type and cost of maintenance or repair work.
- Maintain or repair specialized equipment or machinery located in cafeterias, laundries, hospitals, stores, offices, or factories.
- Dismantle machines, equipment, or devices to access and remove defective parts, using hoists, cranes, hand tools, or power tools.
- Plan and lay out repair work, using diagrams, drawings, blueprints, maintenance manuals, or schematic diagrams.
- Install equipment to improve the energy or operational efficiency of residential or commercial buildings.
- Set up and operate machine tools to repair or fabricate machine parts, jigs, fixtures, or tools.
- Perform general cleaning of buildings or properties.
- Train or manage maintenance personnel or subcontractors.
- Fabricate or repair counters, benches, partitions, or other wooden structures, such as sheds or outbuildings.
- Paint or repair roofs, windows, doors, floors, woodwork, plaster, drywall, or other parts of building structures.
- Perform routine maintenance on boilers, such as replacing burners or hoses, installing replacement parts, or reinforcing structural weaknesses to ensure optimal boiler efficiency.
- Provide groundskeeping services, such as landscaping or snow removal.
- Operate cutting torches or welding equipment to cut or join metal parts.
- Inspect used parts to determine changes in dimensional requirements, using rules, calipers, micrometers, or other measuring instruments.
- Assemble boilers at installation sites, using tools such as levels, plumb bobs, hammers, torches, or other hand tools.
- Position, attach, or blow insulating materials to prevent energy losses from buildings, pipes, or other structures or objects.

Top knowledge (importance): Mechanical (4.03), English Language (3.69), Building and Construction (3.68), Mathematics (3.35), Production and Processing (3.07), Customer and Personal Service (2.92), Public Safety and Security (2.62), Engineering and Technology (2.52), Education and Training (2.37), Design (2.35)  
Top skills: Critical Thinking (3.25), Monitoring (3.12), Active Learning (3.12), Speaking (3.00), Reading Comprehension (3.00), Active Listening (3.00), Writing (2.88), Mathematics (2.38)

#### O*NET 13-1199.05 Sustainability Specialists (14 tasks)

_Address organizational sustainability issues, such as waste stream management, green building practices, and green procurement plans._

- Develop sustainability project goals, objectives, initiatives, or strategies in collaboration with other sustainability professionals.
- Monitor or track sustainability indicators, such as energy usage, natural resource usage, waste generation, and recycling.
- Assess or propose sustainability initiatives, considering factors such as cost effectiveness, technical feasibility, and acceptance.
- Provide technical or administrative support for sustainability programs or issues.
- Review and revise sustainability proposals or policies.
- Develop reports or presentations to communicate the effectiveness of sustainability initiatives.
- Create or maintain plans or other documents related to sustainability projects.
- Collect information about waste stream management or green building practices to inform decision makers.
- Research or review regulatory, technical, or market issues related to sustainability.
- Identify or investigate violations of natural resources, waste management, recycling, or other environmental policies.
- Identify or create new sustainability indicators.
- Create marketing or outreach media, such as brochures or Web sites, to communicate sustainability issues, procedures, or objectives.
- Identify or procure needed resources to implement sustainability programs or projects.
- Write grant applications, rebate applications, or project proposals to secure funding for sustainability projects.

Top knowledge (importance): Administration and Management (3.74), Law and Government (3.55), English Language (3.48), Education and Training (3.48), Building and Construction (3.39), Customer and Personal Service (3.17), Communications and Media (3.09), Engineering and Technology (3.04), Design (2.96), Sales and Marketing (2.91)  
Top skills: Writing (4.00), Speaking (4.00), Reading Comprehension (4.00), Critical Thinking (3.88), Active Listening (3.88), Monitoring (3.50), Active Learning (3.25), Learning Strategies (3.12)

#### O*NET 11-9141.00 Property, Real Estate, and Community Association Managers (26 tasks)

_Plan, direct, or coordinate the selling, buying, leasing, or governance activities of commercial, industrial, or residential real estate properties. Includes managers of homeowner and condominium associations, rented or leased housing units, buildings, or land (including rights-of-way)._

- Manage and oversee operations, maintenance, administration, and improvement of commercial, industrial, or residential properties.
- Direct collection of monthly assessments, rental fees, and deposits and payment of insurance premiums, mortgage, taxes, and incurred operating expenses.
- Plan, schedule, and coordinate general maintenance, major repairs, and remodeling or construction projects for commercial or residential properties.
- Prepare detailed budgets and financial reports for properties.
- Act as liaisons between on-site managers or tenants and owners.
- Solicit and analyze bids from contractors for repairs, renovations, and maintenance.
- Meet with clients to negotiate management and service contracts, determine priorities, and discuss the financial and operational status of properties.
- Clean common areas, change light bulbs, and make minor property repairs.
- Inspect grounds, facilities, and equipment routinely to determine necessity of repairs or maintenance.
- Direct and coordinate the activities of staff and contract personnel and evaluate their performance.
- Meet with boards of directors and committees to discuss and resolve legal and environmental issues or disputes between neighbors.
- Investigate complaints, disturbances, and violations and resolve problems, following management rules and regulations.
- Prepare and administer contracts for provision of property services, such as cleaning, maintenance, and security services.
- Meet with prospective tenants to show properties, explain terms of occupancy, and provide information about local areas.
- Market vacant space to prospective tenants through leasing agents, advertising, or other methods.
- Review rents to ensure that they are in line with rental markets.
- Maintain contact with insurance carriers, fire and police departments, and other agencies to ensure protection and compliance with codes and regulations.
- Confer regularly with community association members to ensure their needs are being met.
- Purchase building and maintenance supplies, equipment, or furniture.
- Maintain records of sales, rental or usage activity, special permits issued, maintenance and operating costs, or property availability.
- Confer with legal authorities to ensure that renting and advertising practices are not discriminatory and that properties comply with state and federal regulations.
- Negotiate the sale, lease, or development of property and complete or review appropriate documents and forms.
- Contract with architectural firms to draw up detailed plans for new structures.
- Determine and certify the eligibility of prospective tenants, following government regulations.
- Negotiate with government leaders, businesses, special interest representatives, and utility companies to gain support for new projects and to eliminate potential obstacles.
- Analyze information on property values, taxes, zoning, population growth, and traffic volume and patterns to determine if properties should be acquired.

Top knowledge (importance): Customer and Personal Service (4.41), English Language (4.04), Administration and Management (4.04), Economics and Accounting (3.93), Public Safety and Security (3.70), Administrative (3.48), Mathematics (3.19), Building and Construction (3.15), Personnel and Human Resources (3.08), Law and Government (3.07)  
Top skills: Speaking (4.00), Reading Comprehension (4.00), Critical Thinking (3.88), Active Listening (3.88), Writing (3.75), Monitoring (3.38), Active Learning (3.12), Mathematics (3.00)

> This section includes information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA. Modified (selected/reordered) by the project; USDOL/ETA has not approved, endorsed, or tested these modifications.

_Notes:_ Brief listed 13-1199.01 for Energy Auditors; in current O*NET-SOC 2019 taxonomy Energy Auditors = 47-4011.01. Added 13-1199.05 Sustainability Specialists and 11-9141.00 Property Managers as adjacent roles.

### IFMA 11 Core Competencies of Facility Management (CFM basis; Global JTA)

- **Owner:** IFMA  
- **URL:** https://www.ifma.org/media/zzohpitv/11-core-competencies_oct2020.pdf
- **Date:** Oct 2020
- **License:** Copyrighted (IFMA). Use competency names as taxonomy labels; do not copy definitions.
- **Verified:** True

- **Project Management** - CFM items: 11: planning and design; execution and delivery; evaluation
- **Leadership & Strategy** - CFM items: 28: strategic planning and alignment with the demand organization; policies, procedures and compliance; individual and team management; leadership; relationship and conflict management; change management; corporate social responsibility; political, social, economic and industry factors affecting FM
- **Operations & Maintenance** - CFM items: 25: buildings; building systems; infrastructure and grounds; furniture, fixtures and equipment (FF&E); physical safety and security; operations and maintenance processes; work management support systems; renewals and renovations
- **Finance & Business** - CFM items: 18: operational and capital budgeting; evidence-based decision-making process; procurement; contracting; financial analysis; reporting
- **Sustainability** - CFM items: 16: energy management; water management; materials and consumables management; waste management; workplace and site management
- **Communications** - CFM items: 6: planning; delivery; evaluation
- **Occupancy & Human Factors** - CFM items: 14: workplace environment; occupant services; occupant health, safety and security
- **Performance & Quality** - CFM items: 8: performance management; quality management
- **Facility Information Management & Technology Management** - CFM items: 9: technology needs assessment and implementation; data collection and information management; maintenance and upgrade of technology systems; information protection and cyber-security
- **Real Estate** - CFM items: 14: real estate strategies; assessment, acquisition and disposal; real estate asset management; space management; major projects and new construction
- **Risk Management** - CFM items: 11: risk management planning; emergency preparedness, response and recovery; facility resilience and business continuity

_Notes:_ CFM item counts from IFMA CFM Exam Preparation Resource (sum 160 scored items). IFMA FMP = 4 courses: Leadership & Strategy; Finance & Business; Operations & Maintenance; Project Management.

### Building Operator Certification (BOC) Level I / Level II

- **Owner:** Northwest Energy Efficiency Council (NEEC), national BOC administrator  
- **URL:** https://www.theboc.info/building-operator-training/course-descriptions/
- **Date:** current catalog (accessed 2026-11-11)
- **License:** Copyrighted curriculum; course titles used as labels only.
- **Verified:** True

- **Level I core**: BOC 1001 Energy Efficient Operation of Building HVAC Systems; BOC 1002 Measuring and Benchmarking Energy Performance; BOC 1003 Efficient Lighting Fundamentals; BOC 1004 HVAC Controls Fundamentals; BOC 1005 Indoor Environmental Quality; BOC 1006 Common Opportunities for Low-Cost Operational Improvement
- **Level I electives/supplemental**: BOC 1007 Facility Electrical Systems; BOC 1008 Operation & Maintenance Practices for Sustainable Buildings; BOC 1010 Energy Efficient Ventilation Strategies and High Performance Heating and Cooling Equipment; BOC 1011 Energy Efficient Ventilation Strategies and Energy Savings through Energy Recovery; BOC 1012 High Performance Heating and Cooling Equipment and Energy Savings through Energy Recovery; BOC 1013 Smart Buildings Fundamentals; BOC 1014 Electrification and Building Operations
- **Level II core**: BOC 2001 Building Scoping for Operational Improvements; BOC 2002 Optimizing HVAC Controls for Energy Efficiency; BOC 2003 Introduction to Building Commissioning; BOC 2004 Water Efficiency for Building Operators; BOC 2005 Project Peer Exchange: Present Your Final Report
- **Level II electives**: BOC 2010 Preventive Maintenance & Troubleshooting Principles; BOC 2011 Motors in Facilities; BOC 2012 Advanced Electrical Systems Diagnostics; BOC 2013 Mastering Electric Control Circuits; BOC 2014 Enhanced Automation and Demand Reduction

_Notes:_ Credential: Certified Building Operator (CBO) exam scheduled through NEEC.

### BOMI International SMT / SMA designations (now under BOMA International)

- **Owner:** BOMI/BOMA  
- **URL:** https://boma.org/education/designations/systems-maintenance-technician-designation/
- **License:** Copyrighted courses; titles as labels.
- **Verified:** True

- **SMT required courses (5)**: Air Handling, Water Treatment, and Plumbing Systems; Boilers, Heating Systems, and Applied Mathematics; Electrical Systems and Illumination; Energy Management and Controls; Refrigeration Systems and Accessories
- **SMA**: SMT five + three additional courses (titles not verified on boma.org page; commonly reported as Building Design and Maintenance, Environmental Health and Safety Issues, and a supervision/management course)

_Notes:_ Other BOMI designations (RPA, FMA, HPx) are property/facility-management oriented; not extracted.

### AEE Certified Energy Manager (CEM) Body of Knowledge 2.0 (v1.8 study guide)

- **Owner:** Association of Energy Engineers  
- **URL:** https://www.aeecenter.org/wp-content/uploads/2024/03/CEM-BodyofKnowledge_StudyGuide_1.8.pdf
- **Date:** BoK effective May 2024; PDF footer '©2026 AEE. All rights reserved.'
- **License:** Copyrighted; domain names as labels only.
- **Verified:** True

- **Energy and Sustainability Policies, Codes and Standards** (6-8%)
- **Energy Rates, Tariffs and Supply Options** (5-7%)
- **Energy Audits and Instrumentation** (7-11%)
- **Energy Accounting and Economics** (6-10%)
- **Electrical Power Systems and Motors** (7-11%)
- **Lighting Systems** (5-7%)
- **HVAC Systems and Building Envelope** (10-16%)
- **Building Automation, Controls and Artificial Intelligence Systems** (6-10%)
- **Energy Storage Systems** (3-5%)
- **Boiler and Steam Systems** (4-6%)
- **Distributed Generation & Renewable Energy Systems** (4-6%)
- **Industrial Systems** (6-8%)
- **Operations, Maintenance and Commissioning** (7-11%)
- **Energy Savings Performance Contracting and Measurement & Verification** (3-5%)

_Notes:_ Exam: 130 questions (120 scored), 4 h, open book. Contains sample questions (copyrighted - do not ingest).

### ASHRAE OPMP - Operations & Performance Management Professional

- **Owner:** ASHRAE  
- **URL:** https://dod-civ-cool-review.s3.amazonaws.com/search/CERT_OPMP6471.htm (DoD COOL listing of exam outline); ASHRAE sample Qs: https://www.ashrae.org/File%20Library/Professional%20Development/ASHRAE%20Certification/Certification%20Types/OPMP/OPMP-Sample-Exam-Questions.pdf
- **License:** Copyrighted; domain names as labels.
- **Verified:** partial - outline from DoD COOL mirror (older); current Candidate Guidebook Appendix A (DCO) not retrievable (ashrae.org behind Cloudflare 403).

- **Facility Life Cycle** (16%): Process; Costing for Building Components
- **Management Aspects** (61%): Creation and Implementation of an O&M Program; Supervision of O&M; Manage Building Performance; Building Automation Systems; Documentation Preparation; Procurement Management; Training; Quality Management; Resource Management
- **Communications** (10%): Management; Occupants; Staff
- **Environmental, Health, and Safety** (13%): Legal Requirements; Voluntary Steps; Security

_Notes:_ IMPORTANT: per search snippet of ASHRAE OPMP page, 'As the OPMP program is being sunsetted, all OPMP certifications will expire Dec. 31, 2027' (verify on ashrae.org). Sample Qs tag Objective/Task and cognitive level (Recall/Application/Analysis) - a useful item-format model.

### ASHRAE BCxP Exam Blueprint (Oct 12, 2026)

- **Owner:** ASHRAE  
- **URL:** https://www.ashrae.org/file%20library/professional%20development/ashrae%20certification/bcxp-certification-exam-blueprint.pdf
- **License:** Copyrighted; labels only.
- **Verified:** True

- **Managing Commissioning Projects** (15%)
- **Preparing Commissioning Documentation** (20%)
- **Conducting Commissioning Activities** (23%)
- **Support Closeout Activities** (6%)
- **Post-Occupancy Operation Phase Activities** (6%)
- **Conducting Existing Building Commissioning (EBCx)** (23%)
- **Conducting Ongoing Commissioning** (7%)

_Notes:_ Domain 5/6/7 tasks are the operations-relevant ones: evaluate building performance (utilities, IEQ, trend data); seasonal/deferred testing; troubleshooting; support staff operating major equipment; EBCx site investigation, system testing, corrective measures, performance verification; ongoing Cx plan/evaluation/corrective actions. Blueprint is DOE-BBWG aligned (mirrors the NIBS Cx JTA).

### ASHRAE BEMP Exam Content Domains (eff. June 1, 2025)

- **Owner:** ASHRAE  
- **URL:** https://www.ashrae.org/file%20library/professional%20development/ashrae%20certification/certification%20types/bemp/2025-06-01-ashrae-bemp-exam-content-domains-and-subdomains.pdf
- **License:** Copyrighted; labels only.
- **Verified:** True

- **Establishing the Modeling Scope** (17%): Modeling Objectives; Analysis Methodologies; Software and Tool Selection; Project Scheduling and Budget
- **Components of Building and Energy Systems** (29%): Location and Climate; Envelope and Partitions; HVAC and DHW Systems; Lighting; Other Internal and Process Loads; District Energy; Renewable Energy; Controls
- **Applications of Energy Models for Buildings** (27%): Defining KPIs; Simulation Comparisons; Evolution of Simulation Techniques; Baseline Building Models
- **Interpretations of Energy Model Results** (27%): Verification and Troubleshooting of the Simulation; Analyzing and Comparing Results; GHG Emissions Analyses (NEW); Economic Analyses; Sensitivity Analyses; Project Deliverables

### ASHRAE HBDP Exam Content Outline (eff. June 1, 2025)

- **Owner:** ASHRAE  
- **URL:** https://ashrae.org/file%20library/professional%20development/ashrae%20certification/certification%20types/hbdp/2025-06-01-ashrae-hbdp-exam-content-domains-and-subdomains.docx
- **License:** Copyrighted; labels only.
- **Verified:** True

- **General Information** (11%)
- **Energy Analysis** (22%)
- **Indoor and Site Environment** (16%)
- **Controls and Monitoring** (15%)
- **Benchmarking with Performance Metrics** (13%)
- **Water Conservation** (11%)
- **Commissioning** (12%)
- **Energy and Materials Use and Management** (0% (new weights; was 7%))

_Notes:_ Design-oriented; lower priority for an operator corpus except Controls & Monitoring, Benchmarking, Commissioning.

### NEBB individual certification disciplines

- **Owner:** NEBB  
- **URL:** https://nebb.org/individuals
- **License:** Copyrighted procedural standards; discipline names as labels.
- **Verified:** via search snippet

- **TAB - Testing, Adjusting & Balancing (CT, CP)**
- **Cx - Building Systems Commissioning (CT, CP)**
- **RCx - Retro-Commissioning of Existing Buildings (CP)**
- **CPT - Cleanroom Performance Testing (CT, CP)**
- **FHT - Fume Hood Testing (CP)**
- **SM / VM - Sound and Vibration Measurement (CT, CP)**
- **BET - Building Enclosure Testing (CP)**

_Notes:_ NEBB CxPP and Cx credentials recognized under DOE BBWG (per WSU 2019 summary).

### ACG (AABC Commissioning Group) Certified Commissioning Authority (CxA)

- **Owner:** ACG  
- **URL:** https://www.commissioning.org/membershiprequirements/cxa-candidate-handbook-6-26-2019
- **License:** Copyrighted.
- **Verified:** partial


_Notes:_ Exam built on a JTA aligned with DOE BBWG; ANSI-accredited and DOE-recognized (2017). Study reference: ACG Building Systems Commissioning Guideline (updated 2025). Official domain list in Candidate Handbook not extracted; third-party sources claim 5 domains incl. Pre-Design (~5%). Mostly duplicative of BBWG Cx JTA.

### Stationary engineer licensing (NIULPE + state/city boards)

- **Owner:** NIULPE; e.g., Maryland State Board of Stationary Engineers (PSI exams)  
- **URL:** https://niulpe.org/images/pdf/cert-outline.pdf
- **License:** Varies; outline titles only.
- **Verified:** partial


_Notes:_ NIULPE offers graded stationary engineer certifications (e.g., 2nd/3rd Class); licensing is set by states/cities (e.g., MD grades 1-5 with PSI exams). Use O*NET 51-8021 tasks (CC BY) as the license-clean taxonomy for this role.

### Proposed top-level taxonomy (original wording; crosswalk targets in brackets)

- T1 Building systems knowledge (HVAC air/water side, central plant, steam/boilers, refrigeration, electrical & motors/VFDs, lighting, plumbing/DHW, envelope, life-safety, conveyance, renewables/storage)  
  [BOP Table 3; CEM 5-11; BOMI SMT; BOC 1001/1003/1007/1010-1012; O*NET 49-9021, 51-8021]
- T2 Controls & BAS (sequences, PID/loop tuning, schedules/setpoints, trends, alarms, BACnet/Modbus, Brick/Haystack, cybersecurity)  
  [BOP D.5, knowledge 'remote system fluency'; BOC 1004/2002/2014; CEM 8; OPMP 'Building Automation Systems'; IFMA FIM&TM]
- T3 Daily operations & rounds (logs, equipment checks, start-up/shutdown, seasonal changeover, normal/abnormal operation)  
  [BOP C.11-C.14; O*NET 51-8021 tasks]
- T4 Maintenance management (PM/PdM schedules, work orders/CMMS, consumables, contractors, Std-180-style inspection)  
  [BOP B.3, C.15, C.18, C.19, C.22-23; IFMA O&M; BOC 2010; OPMP Mgmt Aspects]
- T5 Troubleshooting & FDD (symptom->cause, trend diagnosis, root cause analysis)  
  [BOP knowledge 'failure modes', 'RCA'; BCxP 5C; BOC 2010/2012/2013]
- T6 IEQ & occupant comfort (thermal comfort, ventilation, IAQ complaints, moisture/mold, infection control, lighting levels)  
  [BOP C.16, C.10, C.17; BOC 1005; IFMA Occupancy & Human Factors]
- T7 Energy management, utility analysis & M&V (benchmarking, baselines, tariffs/demand, EEMs, RCx/ongoing Cx, IPMVP)  
  [BOP D.1-D.6, C.21; Energy Manager JTA A-F; Auditor JTA E-F; CEM 1-4, 13-14; BOC 1002/1006/2001/2003]
- T8 Safety, health & environmental compliance (LOTO, PPE, confined space, hazard comm, refrigerant regs, permits, asbestos)  
  [BOP C.1-C.3, C.20; OPMP EHS; O*NET 51-8021]
- T9 Emergency, risk & resilience (emergency response, inclement weather, ICS/NIMS, fire watch, business continuity)  
  [BOP C.5, C.8, C.9; IFMA Risk Management]
- T10 Commissioning, retro-commissioning & documentation (OPR/CFR, FPTs, systems manuals, issues logs)  
  [Cx JTA A-G; BCxP 1-7; NEBB Cx/RCx/TAB]
- T11 Planning, budgeting & capital renewal (life-cycle cost, payback, budgets, asset inventory)  
  [BOP B.5, E.1-E.3; IFMA Finance & Business, Real Estate; OPMP Facility Life Cycle]
- T12 People, communication & tenant relations (supervision, training, tenant requests, reporting to management)  
  [BOP A.1-A.4, C.7, C.10, C.17; IFMA Leadership, Communications; OPMP Communications]
- T13 Sustainability & decarbonization (electrification, water efficiency, GHG accounting, certifications)  
  [BOP D.6; BOC 1014/2004; IFMA Sustainability; CEM 1]
- T14 Data, information & digital tools (CMMS, EMIS, metering, data quality, digital twins)  
  [BOP B.6; IFMA FIM&TM; BOC 1013]

## 2. Prior work (2023-2026) on LLMs for building operations / HVAC / FM

| Work | Venue | Data / what | Size | License / open | What's missing |
|---|---|---|---|---|---|
| [Lu et al. 2024, Evaluation of LLMs on HVAC knowledge (ASHRAE Certified HVAC Designer exam)](https://www.researchgate.net/publication/378169028) | Energy and Built Environment (2024) | 12 LLMs, closed-book on ASHRAE CHD exam questions; GPT-4 ~mid/high-70s (passing) | exam-scale (~100s Qs) | Exam content ASHRAE-copyrighted; not released (open: False) | Design-exam knowledge only; no operations tasks, not releasable |
| [JARVIS (LLM QA over sensor-driven HVAC)](https://arxiv.org/abs/2507.04748) | arXiv 2507.04748 (2025); ACM journal | Real commercial HVAC deployment; 80 expert QA pairs across 4 personas; LoRA on Llama-3.1-8B with 53 expert samples; LLM-as-judge + 22-person user study | 80 eval / 53 train | not released (as of check) (open: False) | Single site, tiny, sensor-QA only |
| [He & Jazizadeh, Context-aware LLM BEMS agents](https://arxiv.org/abs/2512.25055) | arXiv 2512.25055 (Dec 2025) | 120 user queries over 4 residential energy datasets (device control, scheduling, energy analysis, cost) | 120 | no data release stated (open: False) | Residential, agent prototype; no competency coverage |
| [Zhang et al. domain-specific LLM for HVAC FDD (post-pretraining + SFT)](https://research.tue.nl/en/publications/domain-specific-large-language-models-for-fault-diagnosis-of-heat/) | Applied Energy (2025); TU/e | Continued pretraining Llama-3-8B-Instruct on 28 professional documents; SFT on ASHRAE RP-1312 AHU fault data; VAV & chiller plant; GPT-3.5 fine-tune 29.5%->100% on RP-1312 | 28 docs + labeled fault sets | RP-1312 data public via ASHRAE/LBNL FDD datasets; corpus not released (open: partial) | Narrow FDD; documents likely copyrighted; no released corpus |
| [Other LLM-FDD papers (physics-informed rule generation; Hitachi simulated HVAC; Langer et al. time-series LLM; NeurIPS'25 workshop; Lu/Itard/Saelens RAG Bayesian nets)](https://arxiv.org/abs/2510.17146) | arXiv 2510.17146, 2509.23113; NeurIPS 2025 ws; TU Delft | AHU/chiller simulated or benchmark FDD data | varies | mostly unreleased (open: False) | FDD only; no knowledge/procedure/safety coverage |
| [Neubauer, Hong, Li et al. - LLMs for HVAC Operations: critical review](https://arxiv.org/abs/2609.05314) | arXiv 2609.05314 (Sep 2026) | Systematic review of 66 studies (2023-Mar 2026); BEM is 32/66; only 4 pilot-level, none sustained deployment; 63/66 research-only; calls for field-validated benchmarks | 66 papers | review (open: True) | Confirms absence of a standard operations benchmark; cite as the most recent landscape |
| [AECBench](https://github.com/ArchiAI-LAB/AECBench) | arXiv 2509.18776 (2025), Tongji Univ. | 4,800 Qs, 23 tasks, 5 cognitive levels; MCQ/extraction/open-ended; LLM-as-judge | 4,800 | GitHub release (check repo license) (open: True) | Chinese-language, AEC design/structural/code focus, Chinese standards; not O&M |
| [BuildingQA](https://eta-publications.lbl.gov/publications/buildingqa-benchmark-natural) | BuildSys '25 (LBNL/CMU/UCSD) | 188 NL questions over Brick KGs of 4 buildings; best zero-shot F1 0.38 | 188 | footnoted release; license unstated (open: partial) | Metadata/KG querying only |
| [BrickQA (Ko et al.) / Brick-DICL / BrickLLM / PNNL BACnet-to-Brick tagging / LBNL 'LLMs for semantic ontologies'](https://arxiv.org/abs/2606.17637) | BuildSys'26; arXiv 2606.17637 (CC BY 4.0 paper); PNNL 2025; LBNL | point-name -> Brick class mapping; NL->SPARQL | varies | mixed; some code open (open: partial) | Semantic-metadata tasks only - useful as one benchmark track |
| [LBNL: Extraction & analysis of BAS time-series with LLMs](https://eta-publications.lbl.gov/publications/extraction-and-analysis-time-series) | ASHRAE Annual Conf. 2025 | BAS trend extraction/analysis | n/a | paper (open: False) | No released benchmark |
| [EPlus-LLM (Jiang, Ma, Zhang, Chen)](https://huggingface.co/EPlus-LLM/EPlus-LLMv1) | Applied Energy 367 (2024); Univ. of Arizona | Fine-tuned flan-t5-large: NL description -> EnergyPlus IDF | model + training pairs | CC BY-NC 4.0 (HF model card) (open: True) | Design-stage BEM; likely the PI's own prior work - position the new corpus as the operations counterpart |
| [NREL: LLM-planning agent for error-free EnergyPlus models; 'Ten Questions Concerning LLMs for Building Applications'; Zhang et al. 2024 ChatGPT+EnergyPlus](https://research-hub.nrel.gov/en/publications/ten-questions-concerning-large-language-models-llms-for-building-) | Energy and Buildings 327 (2025); Building & Env. ten-questions | workflow/agents | n/a | papers (open: False) | BEM focus |
| [LBNL EnergyPlus-MCP; PNNL BEM-AI](https://www.osti.gov/biblio/3015372) | SoftwareX 32 (2025); PNNL news Mar 2026 | 35-tool MCP server for EnergyPlus; agentic BEM bot | tools | EnergyPlus-MCP open-source (open: True) | Tooling, not training data/benchmark |
| [Microsoft 'Pre-trained LLMs for Industrial Control' (GPT-4 as HVAC controller); ChatGPT+EnergyPlus control (Buildings 2023); LLM meta-policy for heat-pump RL (Demirel et al.); 'Office-in-the-loop' agentic HVAC (Cambridge DCE 2025); Verifier-RL for TES control (arXiv 2607.12856)](https://arxiv.org/abs/2308.03028) | arXiv 2308.03028 etc. | simulation testbeds | n/a | mostly unreleased (open: False) | Control in sim; no knowledge benchmark |
| [AssetOpsBench (IBM) / DiagnosticIQ](https://arxiv.org/abs/2605.08614) | KDD 2026; arXiv 2605.08614 | 141 agentic industrial asset-ops scenarios (chillers, AHUs, work orders, sensors); DiagnosticIQ = maintenance-action MCQs from symbolic rules incl. AHU/chiller | 141 scenarios; DiagnosticIQ ~ thousands of items (verify) | AssetOpsBench GitHub (verify license, reportedly Apache-2.0) (open: True) | Closest competitor for 'agentic O&M' but industrial-asset framed, not building-operations competency coverage; no IEQ/codes/safety/tenant/energy-management |
| [Building-code QA: HK-FSCode-LLM-Eval (LT4CPR 2026), Yang/Hou/Zhang IBC-2015 RAG (150 recs, CSCE 2025), CODE-ACCORD (862 annotated clauses), Danish regs QA, UpCodes Copilot study (43 Qs, proprietary)](https://aclanthology.org/2026.lt4cpr-1.1.pdf) | various | code-compliance QA | 43-862 | mixed; UpCodes closed; IBC text copyrighted (open: partial) | Design/permit compliance, not operations |
| [Hugging Face HVAC datasets: Mobiusi/Industrial-HVAC-Equipment-Specification-QA-Verification; LegionIntel/HVAC](https://huggingface.co/datasets/LegionIntel/HVAC) | HF Hub | <1K spec-verification rows (CC BY-NC-SA 4.0); PDF retrieval benchmark Qs->page | <1K | CC BY-NC-SA 4.0 / unstated (open: True) | Tiny, non-commercial, not competency-structured |
| [Maintenance work-order LLMs (GPT-3.5 failure-mode classification arXiv 2309.08181, F1 0.80 on 502 pairs; LLM fire-protection work orders MDPI Fire 2026; vendor POCs)](https://arxiv.org/abs/2309.08181) | various | CMMS text | ~500 | mostly closed (open: False) | No open FM work-order corpus |
| [NREL BuildingsBench (Buildings-900K)](https://github.com/NREL/BuildingsBench) | NeurIPS 2023 D&B | 900K simulated buildings load time series; STLF benchmark | 900K bldgs | CC BY 4.0 data (OEDI) (open: True) | Numeric forecasting, not language - note name collision; complementary to the PI's sim/BAS FM track |
| ['BuildingGPT' / 'HVACGPT'](https://theresanaiforthat.com/gpt/hvacgpt/) | none (HVACGPT is a 2023 ChatGPT custom GPT) | none | - | - (open: False) | No academic model/dataset by these names found - names essentially free but HVACGPT is taken informally |

### Gap analysis

No existing open resource combines (1) competency-structured coverage of the full building-operator/FM job (BBWG BOP duties A-E, O*NET 11-3013/51-8021/49-9021, IFMA O&M/Sustainability/Risk), (2) a license-clean, redistributable training corpus, and (3) a benchmark spanning knowledge recall, procedure/safety, diagnostics from BAS trends, energy/utility analysis, and agentic tool use. Existing work is either narrow (FDD on RP-1312, Brick/KG QA, EnergyPlus generation), tiny and single-site (JARVIS 80 QA; BEMS 120 queries), unreleased, design/code oriented (AECBench, code QA - and Chinese for AECBench), built on copyrighted exam content (ASHRAE CHD exam evaluation), or industrial-asset framed (AssetOpsBench). The Sept-2026 review of 66 HVAC-LLM studies finds 63 research-only and calls for field-validated benchmarks. Claim novelty as: first open, license-audited, competency-mapped building-operations corpus + benchmark with coverage metrics against federal job-task analyses; small-model-on-BAS-server focus. Avoid claiming 'first LLM for HVAC' or 'first HVAC benchmark'.

Suggested benchmark tracks to make the gap concrete: (a) competency knowledge MCQ/short-answer mapped to T1-T14 with coverage stats vs BBWG tasks; (b) procedure & safety reasoning (LOTO, refrigerant handling, emergency); (c) BAS trend diagnosis from simulated EnergyPlus/Modelica faults (license-clean, links to the sim data engine); (d) utility-bill/M&V calculations with verifiable numeric answers; (e) Brick/point-name and work-order NLP; (f) agentic tool-use against a mock BAS API; (g) refusal/escalation behavior (when to call a licensed professional). Report small-model results (1-8B) since deployment target is on-prem BAS servers.

## 3. Legal status: ASHRAE, codes, training

### BBWG JTAs are NOT public domain
- **Status:** Federally funded (NREL subcontract) but copyright transferred to NIBS CWCC in 2015: '©National Institute of Building Sciences 2015. All rights reserved.' Free download behind registration + Terms of Use.
- **Implication:** Cite and use duty/task names (short factual labels) as taxonomy; do not mirror PDFs or long tables in the release.
- **Source:** https://nibs.org/bbwg/ ; JTA PDFs front matter

### O*NET
- **Status:** CC BY 4.0 with prescribed attribution text (31.0).
- **Implication:** Safe to ship verbatim task/DWA text in public corpus + taxonomy with attribution and modification notice.
- **Source:** https://www.onetcenter.org/license_db.html

### Certification outlines (IFMA, BOC, BOMI, AEE CEM, ASHRAE BCxP/BEMP/HBDP/OPMP, NEBB, ACG)
- **Status:** Documents copyrighted (e.g., AEE '©2026 ... All rights reserved'). Domain/topic names are facts / short phrases (not copyrightable, 37 CFR 202.1(a)); selection+arrangement of an outline can be thin-copyright compilation.
- **Implication:** Use names as coverage labels in a crosswalk; write own definitions; never ingest sample/practice exam questions or prep-book text; avoid claims of 'exam prep' or trademarked credential names in a way implying endorsement.
- **Source:** see frameworks[]

### ASHRAE read-only standards
- **Status:** ASHRAE offers free read-only viewing of selected standards (incl. those referenced in codes: e.g., 62.1, 90.1 editions) only on ashrae.org after account registration and agreeing to terms; page blocked to automated fetch (403). Read-only = view only; no download/print/redistribute. Exact list not verified (login).
- **Implication:** Not a source for corpus text. Scraping would violate terms (contract claim independent of copyright).
- **Source:** https://www.ashrae.org/technical-resources/standards-and-guidelines/read-only-versions-of-ashrae-standards

### ASTM, NFPA & ASHRAE v. Public.Resource.Org
- **Status:** D.C. Cir. No. 22-7063, 82 F.4th 1262 (Sept 12, 2023): affirmed that PRO's non-commercial posting of standards incorporated by reference into law is fair use (district court: 184 fair use, 32 not, 1 partial; injunction properly denied). ASHRAE was a plaintiff. PRO hosts ASHRAE items on Internet Archive (gov.law.ashrae.*: 90.1-2004, 90.1-2007 + addenda, Std 15-1994, Fundamentals 1993).
- **Implication:** Holding is about non-commercial posting of the incorporated edition to inform the public about the law - not a license to train/redistribute derived content, and does not cover current non-incorporated editions or Handbooks.
- **Source:** https://law.justia.com/cases/federal/appellate-courts/cadc/22-7063/22-7063-2023-09-12.html ; https://archive.org/details/gov.law.ashrae.90.1.2007

### ASTM v. UpCodes (3d Cir., Apr 7, 2026) and ICC v. UpCodes (S.D.N.Y.)
- **Status:** 3d Cir. affirmed denial of preliminary injunction: UpCodes' commercial posting of 10 IBC-incorporated ASTM standards likely fair use (transformative purpose: conveying the law), market harm equivocal; ongoing. ICC v. UpCodes: 2020 cross-MSJ denied (fact issues re mixing adopted vs non-adopted code); later status unverified. Georgia v. PRO (2020) government-edicts doctrine covers works by legislators, not private SDO standards.
- **Implication:** Trend favors access to the law as enacted, but every holding is tied to the incorporated edition and to the purpose of informing about the law.
- **Source:** https://www.lawnext.com/2026/04/third-circuit-rules-that-upcodes-publication-of-incorporated-building-standards-is-likely-fair-use.html

### Training on copyrighted text (US)
- **Status:** Bartz v. Anthropic (N.D. Cal. June 2025): training on lawfully acquired books = fair use; pirated library copies not; settled ($1.5B; final approval reported July 2026). Kadrey v. Meta (June 2025): fair use on that record, market-dilution theory flagged; ongoing. Thomson Reuters v. ROSS (3d Cir. Sept 29, 2026, No. 25-2153): copying Westlaw headnotes to train a competing non-generative tool NOT fair use - first appellate ruling. USCO Part 3 report (May 2025 pre-pub): fact-specific; competing expressive outputs weigh against.
- **Implication:** Private training on lawfully obtained copies for non-commercial research is defensible but unsettled; distributing the text or a model that regurgitates/substitutes is high risk. Do not train an openly released model on ASHRAE standards/Handbook text.
- **Source:** https://patentlyo.com/patent/2026/10/ease-is-not-necessity-third-circuit-affirms-no-fair-use-in-thomson-reuters-v-ross.html

### ASHRAE free resources (position documents, ETF guidance, Terminology)
- **Status:** Free to download but copyrighted: position-document PDFs state further 'reproduction, distribution, or transmission in either print or digital form is not permitted without ASHRAE's prior written permission'; ASHRAE says they may not be posted on the Internet without permission; some marked personal use only. ASHRAE Terminology (3,700+ terms) free online, terms not located; treat as all-rights-reserved.
- **Implication:** Link/cite; may paraphrase facts in own words; don't redistribute or bulk-ingest into public corpus. Request written permission (ASHRAE permissions & licensing) if desired.
- **Source:** https://www.ashrae.org/about/position-documents ; https://www.ashrae.org/permissions/permissions-and-licensing

### Federal works and lab reports
- **Status:** Works of federal employees are public domain (17 U.S.C. 105) - e.g., many EPA, OSHA, GSA, DOE/FEMP, NIST docs. National-lab (contractor) reports may carry contractor copyright with a government license; check each notice. CC-licensed papers (arXiv CC BY) are usable with attribution.
- **Implication:** Primary license-clean sources for the public corpus: OSHA, EPA (Section 608 refrigerant, IAQ Tools for Schools, ENERGY STAR Portfolio Manager docs), DOE FEMP O&M Best Practices Guide, GSA facilities standards (P100), NIST, CDC/NIOSH, Wikipedia (CC BY-SA - viral), O*NET (CC BY).
- **Source:** 17 U.S.C. 105

### EU (for HF release reach)
- **Status:** DSM Directive Art. 4 TDM exception honors machine-readable opt-outs; EU AI Act GPAI obligations (copyright policy + training-data summary) apply to GPAI providers since Aug 2025.
- **Implication:** Publish a datasheet with per-source license and opt-out compliance; small task-specific model likely not GPAI, but documentation is cheap insurance.
- **Source:** Directive (EU) 2019/790; Regulation (EU) 2024/1689

## 4. Recommended policy

### (i) Public corpus (GitHub + Hugging Face)

- Allowed sources: public-domain federal works; CC0/CC BY/CC BY-SA (track share-alike separately); O*NET (CC BY 4.0); permissively licensed code/docs (EnergyPlus BSD-3 docs, Brick BSD-3, Haystack AFL/CC, OpenStudio); author-owned content and synthetic data generated from simulation (EnergyPlus/OpenStudio) and from license-clean seeds.
- Codes/standards: reference by number and section only (e.g., 'ASHRAE 62.1-2022 Sec. 6.2'), paraphrase underlying facts/engineering principles in own words, include short factual values (e.g., numeric limits) only where needed and cited; no verbatim clauses, tables or figures; no ASHRAE Handbook text; no exam/sample questions from any certifying body.
- Taxonomy: build an original 'Building Operator Competency Framework' whose nodes are original wording, with a crosswalk table mapping each node to BBWG JTA task IDs (e.g., BOP C.12 'Conduct daily rounds'), O*NET task IDs, IFMA competency, BOC course, CEM domain, BCxP domain - labels only.
- LLM-generated content: if generated by a teacher model, generate from license-clean seeds only (never prompt with copyrighted text to 'rewrite' it); record generator model + terms (some APIs restrict training competing models).
- Provenance per record: source URL, license SPDX id, retrieval date, transformation; publish datasheet; run n-gram overlap/regurgitation checks against any privately held copyrighted reference set before release.

### (ii) Private research-only extension

- Lawfully acquired copies only (purchased/institutional subscriptions of ASHRAE Handbooks/standards; PRO-posted incorporated editions); never scraped read-only viewers (ToS breach).
- Use for RAG at inference over locally licensed documents (each site's own licensed copy) rather than baking text into released weights - this is the cleanest route for code/standard grounding in a deployed BAS assistant.
- If used for training: keep weights and data internal (non-distributed), non-commercial research, access-controlled; evaluate memorization; do not release model, adapters or generated QA that reproduce protected text. Benchmark items derived from it stay private (held-out 'licensed track').
- Consult University of Arizona Tech Launch Arizona / Office of General Counsel and, ideally, request ASHRAE written permission or a research data license (ASHRAE permissions & licensing) - ASHRAE is an obvious partner (TC 7.5 Smart Building Systems, TC 1.5 Computer Applications).

## 5. Open items / to verify

- OPMP current DCO (Candidate Guidebook App. A) and sunset notice: ashrae.org blocks automated fetch - check manually in a browser.
- Exact list of ASHRAE read-only standards (login required) and the registration terms text.
- BBWG Journey-worker JTA (encrypted PDF) duty list; BBWG Terms of Use text (shown after registration).
- BOMI SMA additional course titles; ACG CxA Candidate Handbook domains.
- Licenses of AECBench, AssetOpsBench, BuildingQA repos; whether JARVIS data was released.
- ICC v. UpCodes post-2020 status; Kadrey interlocutory appeal; any 9th Cir. ruling.
