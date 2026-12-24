"""Structured job-title recognition.

classify(title) returns {"decision", "family", "group", "early_career", "level", "reason"}
  accept  the title clearly names one of the target career families at an entry or early level
  review  the title could be one of them; keep it and read the job description before deciding
  reject  clearly another occupation, or clearly a senior / people-manager role
Nothing here says the candidate has the skills for a role; it only names the kind of work.
"""
import re

_ABBR = [(r"\bsr\b\.?", "senior"), (r"\bjr\b\.?", "junior"), (r"\bmgr\b\.?", "manager"), (r"\beng\b\.?|\bengr\b\.?", "engineer"),
         (r"\bspec\b\.?|\bspclst\b", "specialist"), (r"\btechn?\b\.?(?=$|\s*(i{1,3}|[1-4]|[-,(/]))", "technician"), (r"\badmin\b\.?|\badm\b\.?", "administrator"),
         (r"\banlyst\b|\banl\b\.?|\banalysts\b", "analyst"), (r"\bsys\b\.?", "systems"), (r"\bsupp\b\.?|\bsprt\b", "support"), (r"\binfo\b\.? ?tech\b", "information technology"),
         (r"\bi\.t\.", "it"), (r"\bassoc\b\.?", "associate"), (r"\bmgmt\b\.?", "management"), (r"\bops\b\.?", "operations"), (r"\bcyber[- ]security\b", "cybersecurity"),
         (r"\bhelp[- ]desk\b", "helpdesk"), (r"\bservice[- ]desk\b", "servicedesk"), (r"\bend[- ]user\b", "enduser"), (r"\bservice[- ]now\b", "servicenow"),
         (r"\bco[- ]op\b", "coop"), (r"\bon[- ]?site\b", "onsite"), (r"\bdata[- ]?cent(er|re)\b", "datacenter"), (r"\bintl\b", "international"),
         (r"\btechnicians\b", "technician"), (r"\bspecialists\b", "specialist"), (r"\bengineers\b", "engineer"), (r"\bconsultants\b", "consultant"), (r"\binternships?\b|\binterns\b", "intern")]


def normalize(title):
    t = " " + re.sub(r"[\u2010-\u2015|•·]", " - ", (title or "")).lower() + " "
    t = re.sub(r"(?<=[a-z])\.(?=[a-z]{3})", ". ", t.replace("_", " ")).replace("&amp;", "&").replace("\u00a0", " ")
    for pat, rep in _ABBR:
        t = re.sub(pat, rep, t)
    return re.sub(r"\s+", " ", t).strip()


SENIOR = re.compile(r"\b(senior|principal|staff (?!accountant|aug)|director|head of|vice president|vp|avp|svp|evp|chief|cto|cio|ciso|architect|supervisor|distinguished|"
                    r"fellow|president|partner(?! (support|operations|technical))|(?:account|chief|sales|managing|advertising|marketing) executive|executive (director|producer|chef|officer|vice)|(level|tier|l|t) ?(3|4|5|iii|iv)|iii|iv|(?<!support )expert)\b")
LEAD = re.compile(r"\b(lead|leader|team lead|manager|foreman|captain)\b")
LEAD_OK = re.compile(r"leadership (development|program|rotation)|development program|rotation|trainee|lead gen|(junior|associate|assistant) .*manager in training")
# "manager" titles that are individual-contributor technical-customer roles: read the description
IC_MANAGER = re.compile(r"\b(technical (account|customer success|success|support account)|implementation|customer success|onboarding|technical program) manager\b")

IT = r"(it|information technology|information systems|information services|tech|technology|technical|computer|pc|desktop|laptop|systems?|network|software|application|app|saas|cloud|hardware|digital|workplace technology)"
F = []  # (family, group, decision, pattern)


def fam(family, group, decision, pattern):
    F.append((family, group, decision, re.compile(pattern)))


P, A, E = "primary", "additional", "early_career"
# ---- primary: hands-on support ----
fam("Help desk / service desk", P, "accept", r"\b(helpdesk|servicedesk|it (service|support) cent(er|re)|genius bar)\b|\b(support|service) desk\b")
fam("Desktop support", P, "accept", r"\bdesk ?side\b|\bdesktop (support|technician|specialist|analyst|engineer|administrator|services|operations)|\b(pc|computer|laptop|workstation) (support|repair|technician|specialist|services)|\bpersonal computing\b")
fam("End user computing / endpoint", P, "accept", r"\benduser (support|services?|computing|technology|technician|specialist|experience|engineer|analyst|device)|\beuc\b|\bendpoint\b(?! sales)|\b(intune|sccm|mecm|jamf|autopilot|airwatch|workspace one)\b|\bmobile device\b|\b(modern|digital|smart|connected) workplace\b|\bworkplace (technology|technician|it|engineer|systems|support)|\bdevice (management|support|deployment)|\bcollaboration (engineer|support|technician|analyst|administrator)")
fam("Technical support engineer / agent", P, "accept", r"\b(technical|tech|technology|product|platform|software|saas|cloud|application|developer|api|solutions?) support\b(?! (sales|manager))|\bsupport engineer|\btechnical services? (engineer|specialist|analyst|representative|technician|associate)|\btechnical (customer|client) (support|service|success|care)|\bcustomer support engineer|\bcustomer technical\b|\bescalations? engineer")
fam("IT support", P, "accept", r"\bit (support|technician|specialist|services?|associate|assistant|coordinator|agent|representative|generalist|engineer|field|onsite|customer|user|helpline|deployment|asset|hardware|infrastructure|systems)\b|\binformation (technology|systems) (support|technician|specialist|associate|assistant|coordinator|services)|\b(user|client|enduser|computer|computing|systems?|hardware|onsite|campus|classroom|field|clinical it|store|restaurant|pos|branch) (technology |technical |systems )?(support|technician)\b.*\b(it|technology|technical|computer|desktop|systems?|pos)\b|\b(systems?|user|computer|computing|pos|point of sale|audio ?visual|av|a/v) support\b|\b(technology|computing|computer|systems?|instructional technology|classroom technology|campus technology) (technician|support|specialist|services)\b|\b(imaging|deployment|refresh|rollout) (technician|specialist)\b(?=.*\b(it|pc|computer|laptop|device|desktop|technology)\b|$)|\bfield (service|support|it)? ?(technician|engineer|specialist)\b.*\b(it|computer|network|pc|desktop|pos)\b|\bsmart hands\b|\bbreak[ /-]?fix\b|\bhardware technician\b|\bserver (build |support |repair )?technician\b|\bgeek squad\b|\b(pc|computer|laptop) configuration\b|\bmsp technician\b|\buser services\b|\btechnology (\w+ ){0,2}(specialist|technician)\b|\b(technical|tech) support expert\b|\bworkplace tech(nology|nician)? engineer\b|\b(software|hardware|it) asset (specialist|analyst|coordinator|administrator|technician|associate|management)")
fam("IT operations", P, "accept", r"\b(it|technology|tech|technical|systems?|computer|cloud|infrastructure|production|datacenter|platform) operations? (analyst|specialist|associate|technician|engineer|coordinator|administrator|center|intern|support)|\b(associate|analyst|specialist|engineer|intern),? (it|tech|technology|technical|systems|infrastructure) operations\b|\bit operations\b|\bcomputer operator\b|\bincident (management|response|manager)? ?(analyst|coordinator|specialist|associate)|\bmajor incident\b|\boperations technician\b.*\b(it|datacenter|network|cloud)\b")
fam("IT analyst", P, "accept", r"\bit(?: [a-z&/]+){0,2} analyst\b|\binformation (technology|systems|services)(?: [a-z&/]+){0,2} analyst\b|\b(technology|technical|digital|tech) analyst\b|\banalyst,? (it|information technology|technology|information systems)\b|\b(it|technology) (solutions|asset|procurement|vendor|project|change|release|compliance|governance) (analyst|coordinator|specialist|associate)")
fam("Application support", P, "accept", r"\b(siebel|sap|oracle|application|software|it) production support\b|\bapplications? (support|analyst|administrator|specialist|coordinator|systems)|\bproduction (support|services) (analyst|engineer|specialist|associate|technician)|\b(ehr|emr|epic|cerner|meditech|erp|crm|sap|oracle|netsuite|workday|salesforce|peoplesoft|dynamics|hris|sharepoint|m365|office 365|microsoft 365|o365|google workspace|okta)\b.*\b(support|analyst|administrator|specialist|associate|coordinator|trainer)\b|\b(clinical|business|enterprise|student information|financial|learning|library) (applications?|systems) (support|analyst|administrator|specialist|coordinator)")
fam("ITSM / ServiceNow", P, "accept", r"\bitsm\b|\bitil\b|\bservicenow\b|\b(it )?service management (analyst|specialist|coordinator|associate|intern)|\b(problem|change|incident|release|configuration|knowledge)( (?:&|and) \w+)? management (analyst|specialist|coordinator|associate|intern)|\bservice delivery (analyst|coordinator|specialist|associate)")
fam("Identity and access management", P, "accept", r"\biam\b|\bidentity\b(?=.*\b(analyst|specialist|administrator|engineer|associate|support|access|management|intern|operations|governance)\b)(?!.*brand)|\b(user|logical|system|systems|information|security|application) access (analyst|administrator|specialist|coordinator|associate|management)|\baccess (management|administration|administrator|provisioning|governance|certification)\b|\b(user |account )?provisioning (analyst|specialist|administrator|associate|coordinator)|\bactive directory\b|\bprivileged access\b")
# ---- additional ----
fam("Business / systems analyst", A, "accept", r"\bbusiness (systems?|technology|process|applications?|solutions?|intelligence|data|operations systems)? ?analyst\b|\bsystems? (business )?analyst\b|\b(functional|requirements|erp|crm|product) analyst\b|\banalyst,? business (systems?|analysis|technology)|\bbusiness systems? (specialist|associate|administrator|coordinator|support)|\bbusiness analysis\b|\bbsa\b(?! auditor)")
fam("Data / BI / reporting analyst", A, "accept", r"\b(data|bi|business intelligence|reporting|reports?|analytics|insights|dashboard|tableau|power bi|sql|database|data quality|data governance|data operations|data management|metrics)( [a-z&/]+){0,2} (analyst|developer(?=.*(bi|report|power|tableau))|specialist|associate|administrator|coordinator)\b|\banalyst,? (data|bi|business intelligence|reporting|analytics|insights)|\banalytics (associate|engineer|consultant|intern)|\bdata (steward|technician|analytics)|\b(junior|associate|entry[- ]level) data (engineer|scientist)")
fam("Cybersecurity / SOC", A, "accept", r"\b(soc|security operations( center)?|cybersecurity|cyber|information security|infosec|it security|network security|cloud security|security (monitoring|compliance|risk|awareness|engineering|response))\b.*\b(analyst|associate|specialist|technician|engineer i|administrator|intern|coordinator|operator|apprentice)\b|\b(security|threat|vulnerability|fraud technology)( intelligence| management| operations| assurance| risk)? analyst\b|\bservice management office\b|\banalyst,? (cyber|information security|security operations|cybersecurity)|\bcybersecurity\b|\b(cyber|threat) (hunter|defen[sc]e)\b|\bnetwork defen[sc]e analyst\b")
fam("Technology risk / IT audit", A, "accept", r"\b(technology|tech|it|cyber|cybersecurity|information|information security|digital|third[- ]party|vendor)( [a-z&/]+){0,2} (risk|audit|governance|grc|assurance|controls)\b|\bgrc\b|\brisk (?:&|and) security\b|\b(technology|it) auditor\b")
fam("Network / NOC / infrastructure", A, "accept", r"\bnetwork management (specialist|analyst|technician)\b|\bnoc\b|\bnetwork (support|technician|operations|analyst|administrator|specialist|associate|engineer( i| 1|,? (junior|associate|entry))\b|infrastructure|operator|coordinator)|\binfrastructure (analyst|support|technician|specialist|associate|administrator|operations)|\bdatacenter (hardware )?(technician|operations|operator|associate|engineer( i\b| 1\b|$)|specialist|analyst|intern|support)|\b(telecom|voip|wireless|lan|wan|unified communications?) (technician|analyst|specialist|support|administrator)|\bjunior network\b|\bnetwork engineer$")
fam("Systems / cloud administrator", A, "accept", r"\badministrator,? (salesforce|servicenow|systems?|network|database|cloud|microsoft|office 365|m365|epic)\b|\b(systems?|server|windows|linux|cloud|m365|office 365|azure|aws|vmware|platform|website|web|database|saas|it) administrator\b|\b(cloud|aws|azure) (support|operations|associate|analyst|technician|engineer (i|1)\b)|\bsysadmin\b|\b(junior|associate) (systems?|cloud|devops|site reliability|platform) (administrator|engineer|analyst)")
fam("Implementation / SaaS onboarding", A, "accept", r"\b(software|saas|technical|product|systems?|solutions?|client|customer|platform|application|digital|payroll|erp|crm|ehr) (implementation|onboarding|integration|deployment|activation)\b|\b(implementation|integration|deployment|onboarding) (specialist|consultant|analyst|engineer|associate|coordinator)\b")
fam("Technical / technology consulting", A, "accept", r"\b(technical|technology|it|software|solutions?|systems?|digital|functional|erp|crm|sap|salesforce|servicenow|workday|cloud|data|analytics|cyber|application|implementation|business technology)( [a-z&/]+){0,2} consult(ant|ing)\b|\bconsult(ant|ing)( [a-z&/,-]+){0,3} (technology|technical|it|systems|digital|data|cyber|software)\b|\b(solutions?|sales|pre-?sales|technical solutions?) engineer\b(?=.*\b(associate|junior|graduate|entry|early|i|intern)\b)")
fam("Technical customer success", A, "accept", r"\b(technical|solutions?|product) (customer|client)? ?(success|account) (associate|specialist|engineer|analyst|representative|advocate|manager)|\bcustomer (success|solutions?|experience|support) engineer|\btechnical account (manager|specialist|associate)|\bcustomer (engineer|solutions engineer)\b")

# ---- early career: a program or internship that names technology ----
fam("Early-career technology program", E, "accept", r"\b(it|information technology|information systems|technology|cybersecurity|cyber|digital (technology|solutions|workplace|transformation)|data (analytics?|analysis|operations|management|governance)|analytics|(business|corporate|enterprise) systems|enterprise technology|software support|technical (support|services|operations))\b(?=.*\b(rotation\w*|development program|leadership program|leadership development|new grad\w*|university grad\w*|college grad\w*|graduate|early career|ncg|2027|apprentice\w*|trainee|intern|coop|student (technician|assistant|worker))\b)|\b(rotation\w*|development program|leadership program|new grad\w*|university grad\w*|college grad\w*|graduate|early career|ncg|2027|apprentice\w*|intern|coop|student (technician|assistant|worker))\b(?=.*\b(it|information technology|information systems|technology|cybersecurity|cyber|digital (technology|solutions|workplace|transformation)|data (analytics?|analysis|operations|management|governance)|analytics|(business|corporate|enterprise) systems)\b)")
# Could be the right kind of work, but the title alone does not say. Never dropped: the description decides.
AMB = [
    ("Support role, subject unclear", r"^(customer |client |user |member |product |platform |operations |partner |global |bilingual |remote )*support (specialist|analyst|associate|representative|technician|agent|coordinator|consultant|engineer|advisor|expert)\b|\b(support|service) (analyst|technician|specialist)\b|\bclient (support|services|solutions) (analyst|specialist|associate|technician|engineer)|\bcustomer (support|solutions?) (analyst|specialist|associate|technician|representative)\b|\bcustomer experience (analyst|engineer|specialist)|\bfield (service|support|service support)? ?(technician|engineer|specialist)\b|\bsupport services\b|\b(client|customer|user|product|member) support\b|\btier (1|2|i|ii)\b.*\b(agent|representative|specialist|support|service)\b|\bgenius\b|\bonsite technician\b|\bcampus technician\b|\bassociate technician\b|\bfield (services? )?operations\b|\bpos solutions\b|\badministrator (l1|l2|i|1)\b|\bsecurenet\b|\beng(ineering)? tech(nician)? (i|1)\b|\bsecurity technician\b|\bworkplace services\b"),
    ("Analyst role, subject unclear", r"\b(associate|junior|graduate|entry[- ]level|early career|rotational|new grad\w*|staff|operations?|project|program|process|product|performance|solutions?|strategy|enterprise|compliance|risk|controls?|revenue operations|sales operations|business operations|procurement|configuration|release|implementation|integration|automation|asset) (?:[a-z&/]+ )?analyst\b|^analyst\b|\banalyst (i|ii|1|2)?$|\banalyst,"),
    ("Graduate or early-career program", r"\b(new|recent|university|college|campus|early)[- ](grad\w*|career\w*|talent|professionals?|hires?)\b|\bgraduate (program|scheme|analyst|associate|engineer|consultant|trainee|rotation\w*|development)|\bncg\b|\brotation\w*\b|\b(leadership|talent|career|professional|associate|analyst|management|emerging) (development|accelerator|leaders?) ?(program|associate|track)?|\bdevelopment program\b|\bapprentice\w*\b|\btrainee\b|\b2027\b|\bentry[- ]level\b|\bfull[- ]time analyst\b"),
    ("Intern or co-op, subject unclear", r"\b(intern|coop|student (worker|assistant|technician|employee|associate|analyst))\b"),
    ("Technician, subject unclear", r"^(field |service |lab |technology |installation |systems |repair |security systems |access control |low voltage |av |audio visual |electronics? )*(technician|installer)( i{1,2}| [12])?\b|\b(electronic|electronics|av|audio ?visual|low voltage|structured cabling|security systems|access control|telecommunications?|kiosk|atm|robotics?|automation|digital signage|deployment|installation|network|systems?) (technician|installer|specialist)"),
    ("Technical role, scope unclear", r"\b(solutions?|systems?|integration|automation|sales|customer|client|deployment|operations|cloud|security|network|infrastructure|field) engineer\b|\b(technical|product|project|program|scrum|digital|technology|tech|it|crm|web|database|content systems|training|enablement) (specialist|coordinator|associate|assistant|writer|trainer|administrator|project coordinator|liaison|advisor|advocate|representative)\b|\bsaas engineer\b|\bintegration and test support\b|\bconfiguration consultant\b|\bservice administrator\b|\bcampus associates?\b|\bsupport consultant\b|\bcustomer success (specialist|associate|representative|analyst)|\bimplementation\b|\bonboarding\b|\bit\b(?=.*\b(associate|staff|personnel|professional|member)\b)|\binformation technology\b|\btechnology\b(?=.*\b(associate|program|graduate|analyst|fellow|resident)\b)"),
]
AMB = [(n, re.compile(p)) for n, p in AMB]

EARLY = re.compile(r"\b(new grad\w*|recent grad\w*|university grad\w*|college grad\w*|early career\w*|campus|entry[- ]level|graduate|2027|ncg|rotation\w*|development program|leadership (development )?program|apprentice\w*|trainee|intern|coop|junior|associate analyst|full[- ]time analyst)\b")
INTERN = re.compile(r"\b(intern|coop|student (worker|assistant|technician|employee|associate|analyst|intern))\b")
PROGRAM = re.compile(r"\b(rotation\w*|development program|leadership (development )?program|new grad\w*|university grad\w*|college grad\w*|graduate (program|scheme|analyst|associate)|early career|ncg|2027|launch graduate)\b")

# Clearly other occupations. Applied only when no IT anchor is present.
OTHER = re.compile(
    r"\b(nurse|rn|lpn|cna|physician|doctor|surgeon|surgical|pharmac\w*|dental|dentist|veterinar\w*|therap\w*|patholog\w*|radiolog\w*|x-?ray|sonograph\w*|phlebotom\w*|medical (assistant|coder|biller|technologist|scientist|receptionist)|"
    r"clinical (research|trial|nurse|lab|laboratory|scientist|specialist|pharmac\w*|coordinator|education|account)|patient|caregiver|home health|behavior\w*|counsel\w*|social work\w*|psycholog\w*|dietit\w*|"
    r"teacher|tutor|professor|faculty|lecturer|principal|coach|childcare|nanny|librarian|"
    r"driver|cdl|truck|forklift|warehouse|picker|packer|loader|dock|courier|delivery (driver|associate)|mechanic|mechanical|automotive|diesel|aircraft|aviation|avionics|airframe|welder|machinist|cnc|toolmaker|assembler|assembly|fabricat\w*|millwright|"
    r"hvac|refrigerat\w*|electrician|electrical|plumb\w*|carpent\w*|roof\w*|paint\w*|mason|concrete|constructi\w*|superintendent|estimator|surveyor|maintenance|facilit\w+|janitor\w*|custodian|housekeep\w*|landscap\w*|groundskeep\w*|pest|boiler|stationary engineer|operating engineer|"
    r"cook|chef|barista|server(?! (admin|support|engineer|technician|build|repair))|bartender|dishwasher|food|kitchen|baker|butcher|meat|restaurant (team|crew|manager)|cashier|store (associate|manager|clerk)|retail (associate|sales)|merchandis\w*|stocker|stylist|cosmetic\w*|beauty|hair|spa|"
    r"attorney|lawyer|paralegal|legal|counsel|litigation|judge|police|firefighter|guard|patrol|loss prevention|asset protection|security officer|armed|"
    r"accountant|accounting|accounts (payable|receivable)|bookkeep\w*|payroll (clerk|specialist|coordinator)|tax|treasury|actuar\w*|underwrit\w*|claims|adjuster|loan|mortgage|teller|banker|wealth|investment banking|equity research|trader|trading|private equity|portfolio|credit (analyst|risk)|insurance (agent|sales)|"
    r"sales (representative|associate|executive|consultant|specialist|manager|agent|advisor)|account (executive|manager|representative|coordinator|director)|business development|bdr|sdr|inside sales|outside sales|territory|real estate|leasing|property|realtor|"
    r"recruit\w*|talent (acquisition|sourcer|partner)|human resources|hr (generalist|business|coordinator|manager)|benefits|compensation|marketing|seo|social media|brand|copywriter|content (creator|writer|strategist)|graphic|creative|video (editor|producer|director|journalist)|videograph\w*|photograph\w*|animator|public relations|communications (specialist|manager|coordinator|associate)|events?|"
    r"chemist|biolog\w*|scientist(?!.*data)|laboratory|lab (technician|assistant|analyst)|technician \d?,? ?lab|research (associate|assistant|scientist)|toxicolog\w*|geolog\w*|environmental|agricultur\w*|agronom\w*|farm\w*|"
    r"civil|structural|chemical|process engineer|manufacturing|production (associate|operator|worker|technician|supervisor|planner|artist)|plant|industrial|petroleum|drilling|oilfield|pipeline|wind|solar|turbine|substation|transmission|lineman|line ?worker|utility|water|wastewater|meter reader|quality (inspector|control|technician)|inspector|materials|supply planner|"
    r"software (engineer|developer)|frontend|front[- ]end|backend|back[- ]end|full[- ]?stack|web developer|mobile (engineer|developer)|ios|android|firmware|embedded|asic|fpga|silicon|rf|hardware (design|engineer)|machine learning|ml engineer|ai (engineer|researcher|scientist)|research engineer|game|gameplay|3d|"
    r"administrative assistant|executive assistant|receptionist|office (manager|assistant|coordinator)|secretary|clerk|call cent(er|re)|telemarket\w*|collections?|dispatcher|concierge|front desk|travel (agent|consultant)|flight|cabin crew|pilot|translator|interpreter|linguist|crossing|lifeguard|"
    r"merchandise|fashion|apparel|jewel\w*|optic\w*|optometr\w*|floral|funeral|chaplain|clergy|athletic|sports|fitness|gym|massage)\b")
ANCHOR = re.compile(r"\b(it|information technology|information systems|helpdesk|servicedesk|desktop support|computer|technical support|tech support|network (support|technician|administrator|operations)|systems? administrator|software support|application support|enduser|endpoint|cybersecurity|servicenow|technology (intern|analyst|program|development|rotational|support|specialist)|data analyst|business (systems )?analyst|pos support|itsm|iam)\b")
IT_WORD_FALSE = re.compile(r"\b(make|get|see|love|be|own|do) it\b|\bit'?s\b")
# Phrases that look like a target family but are another job
TRAP = re.compile(r"\bdesktop publish\w*|\b(patient|building|gate|market|health ?care|managed|community|capital|equitable|language|disability|water|land|site|beneficiary|pharmacy|hospital|payer|reimbursement) access\b|\baccess (center|associate|coordinator|representative|services representative|control (guard|officer))\b(?!.*(iam|identity))|\btier (1|2|i|ii) (supplier|supply|automotive|vendor)|\bsystems? (assembler|furniture)|"
                  r"\b(supplier|vendor|manufacturing|product|food|drug|clinical|water) quality\b|\bidentity (theft|designer|brand)|\bbrand identity|\bnetwork (contract\w*|development|provider|pharmac\w*|adequacy|marketing|planning)|\b(provider|payer|physician|dealer|retail|carrier) network\b|\bdata entry\b|\bdata cent(er|re) (construction|electric\w*|mechanical|project|sales|real estate|controls)|\bsupport (staff|worker|broker|aide|coordinator, (family|housing))\b|\b(family|housing|peer|crisis|employment|living|independent living|residential|classroom|instructional|early childhood|direct|autism|disability|nutrition|lactation|sales|marketing|proposal|legal|loan|escrow|title|field sales|trade|dealer|event|warehouse|store|logistics|clinical|nursing|medical|surgical|patient|donor|reimbursement|pharmacy|copay|adherence|agent|broker|administrative|executive|program|case|grant|billing|claims|benefits|payroll|accounting|finance|order|retail|kitchen|housekeeping|fleet|flight|aircraft|mission|warfighter) support (specialist|associate|technician|representative|coordinator|analyst|assistant|agent)\b|"
                  r"\bintelligence (analyst|specialist)\b(?=.*\b(sigint|humint|geospatial|all[- ]source|ts/sci|military|open source)\b)|\b(all[- ]source|geospatial|sigint|imagery|targeting) analyst|\bcredit (risk )?analyst|\bbusiness analyst.*\b(actuarial|merchandis\w*)|\brisk adjustment|\bfield service (technician|engineer)\b.*\b(hvac|elevator|crane|generator|forklift|medical|biomedical|dialysis|pump|crane|compressor|chiller|printing press|turbine|water|appliance|fire|sprinkler)|\bsecurity (guard|officer|specialist,? (physical|personnel|industrial))|\bphysical security\b(?!.*(systems|technology))|\bindustrial security\b|\bpersonnel security\b|\bfood safety|\bdigital (marketing|media|content|advertising|sales|print\w*|design\w*)\b|\bproduct (analyst|specialist).*\b(insurance|mortgage|deposit|pricing|merchandis\w*)|\b(health|medical|clinical) informatics nurse")
# Never a target, whatever else the title says
HARD = re.compile(r"\b(software (engineer|engineering|developer|development|architecture)|full[- ]?stack|front[- ]?end|back[- ]?end|developer(?! (support|experience support))|research engineer|machine learning|ml engineer|(ai|ml) (research|scientist)|scientist|recruiter|recruiting coordinator|account executive|"
                  r"sales (specialist|representative|executive|associate|manager|development|trainee|engineer(?!.*\b(associate|junior|graduate|entry|early|intern)\b))|tech(nical)? (art|artist|animation|animator|writer|recruit\w*|sourcer)|animation|(ui|ux|ui/ux|product|graphic|game|level|visual|tech)( tech)? design\w*|press operator|rtl|(physical|asic|circuit|chip) design|water heater|"
                  r"autonomy|robotics software|firmware|embedded|asic|gpu(?! (cluster|infrastructure|platform)s?\b.*(support|weekend|shift))|kernel|(?<!analyst / )(?<!analyst/)product owner|reporter|researcher|chemistry|presales engineer|pre-sales engineer|radar|avionics|hvac|architect\w*|quality assurance|qa|sdet|test engineer\w*|devops|site reliability|sre|forward deployed|machine engineer)\b")
MID_ENG = re.compile(r"\b(solutions?|infrastructure|security|platform|cloud|data|automation) engineer\b")
JUNIOR = re.compile(r"\b(associate|junior|graduate|entry|early career|intern|i|1|analyst|new grad\w*)\b")
# Interns and graduates: a named subject that is not a target family
GENERIC = re.compile(r"\b(20\d\d|spring|summer|fall|winter|autumn|jan\w*|feb\w*|mar\w*|apr\w*|may|june?|july?|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*|intern|coop|program\w*|new|recent|university|college|campus|early|career\w*|graduat\w*|grads?|student\w*|talent|entry|level|full|part|time|rotation\w*|leadership|development|trainee|apprentice\w*|associate|analyst|assistant|worker|"
                     r"corporate|business|operations?|management|professional\w*|opportunit\w*|usa?|united states|remote|hybrid|onsite|texas|tx|dallas|the|and|of|for|in|at|to|a|or|general|future|leaders?|emerging|launch|i|ii|1|2|undergraduate|bachelor\w*|degree|hire\w*|class|cohort|consult\w*|strategy|project|process|procurement|revenue|implementation|automation|support|service\w*|client|customer|solutions?)\b")
TECHISH = re.compile(r"\b(it|information|technology|technical|tech|systems?|data|digital|cyber\w*|security|network\w*|cloud|computer|computing|analytics|application|applications|software support|saas|crm|erp|risk)\b")
LOW = re.compile(r"\b(cyber|network (management|services|solutions)|information security|technical (professional|services)|technology (risk|compliance|officer|guardian|operations)|(risk|compliance)\b.*\btechnology|application(s)? (development|programming)|e-?commerce support|cloud|saas|salesforce|servicenow|field support|field service)\b")
LANG_ONLY = re.compile(r"^(german|french|japanese|korean|mandarin|spanish|portuguese|italian|dutch|polish|arabic|hebrew)[- ]speaking")


def level_of(t):
    if INTERN.search(t): return "intern"
    if re.search(r"\b(ii|2|level 2|tier 2|mid[- ]level|intermediate)\b", t): return "ii"
    if PROGRAM.search(t) or re.search(r"\b(entry[- ]level|junior|associate|i|1|level 1|tier 1|graduate|apprentice\w*|trainee)\b", t): return "entry"
    return "unstated"


def classify(title):
    t = normalize(title)
    out = {"decision": "reject", "family": None, "group": None, "early_career": bool(EARLY.search(t)), "level": level_of(t), "reason": ""}
    if len(t) < 3:
        return dict(out, reason="empty title")
    prog = bool(PROGRAM.search(t))
    ic_mgr = bool(IC_MANAGER.search(t))
    if SENIOR.search(t) and not (prog and not re.search(r"\b(senior|principal|director|vice president|vp|chief)\b", t)):
        return dict(out, reason="senior title: " + SENIOR.search(t).group(0).strip())
    if LEAD.search(t) and not (LEAD_OK.search(t) or ic_mgr):
        return dict(out, reason="lead or manager title: " + LEAD.search(t).group(0))
    hard = HARD.search(t)
    if hard: return dict(out, reason="different occupation: " + hard.group(0))
    if MID_ENG.search(t) and not JUNIOR.search(t) and not re.search(r"\bidentity\b|\biam\b|\bendpoint\b|\bsupport\b", t): return dict(out, decision="review" if re.search(r"\b(security|solutions?|infrastructure|cloud)\b", t) else "reject", family="Possible, low priority", group=A, reason="engineering role, level not stated: " + MID_ENG.search(t).group(0))
    trap = TRAP.search(t)
    anchor = ANCHOR.search(IT_WORD_FALSE.sub(" ", t))
    if trap and not (anchor and anchor.group(0) not in trap.group(0)):
        return dict(out, reason="different occupation: " + trap.group(0).strip())
    other = OTHER.search(t)
    hits = [(f, g, d) for f, g, d, rx in F if rx.search(t)]
    if hits and other and not anchor:
        # e.g. "Manufacturing Systems Analyst", "Legal Technology Specialist": plausible, so read the description
        if re.search(r"\b(system|systems|technology|application|applications|software|digital|data|cyber|cloud|analyst|technical|platform|support engineer)\b", t) and not re.search(r"\b(software (engineer|developer)|front[- ]?end|back[- ]?end|full[- ]?stack|firmware|embedded|nurse|rn|physician|driver|mechanic|mechanical (engineer|technician|design)|electric\w*|hvac|construct\w*|sales (representative|executive|associate|manager)|account executive|business development|scientist|machine learning)\b", t):
            return dict(out, decision="review", family=hits[0][0], group=hits[0][1], reason="target family inside another field: " + other.group(0))
        return dict(out, reason="different occupation: " + other.group(0))
    if hits:
        f, g, d = hits[0]
        if ic_mgr and "manager" in t:
            return dict(out, decision="review", family=f, group=g, reason="'manager' title that is often an individual role")
        if (re.search(r"\b(solutions?|sales|integration|implementation|deployment|analytics|network and|collaboration|customer) engineer\b", t) and "intern" not in t) or (f in ("Implementation / SaaS onboarding", "Technical / technology consulting") and re.search(r"\b(kyc|vendor|driver|patient|registration|risk|money|provider|carrier|seller|partner|functional|enterprise|mid-market|advisory|sap|jde|s/4hana|workday|oracle)\b", t)) or re.search(r"\b(power generation|cad|plastics|equipment|partnerships|master data|sales data)\b", t):
            d = "review"
        return dict(out, decision=d, family=f, group=g, reason="title names the family")
    if other and not anchor:
        # software engineering interns / graduates and similar are not a target family
        if prog and re.search(r"\b(technology|it|digital|systems|data)\b", t):
            return dict(out, decision="review", family="Graduate or early-career program", group=E, reason="graduate program naming technology")
        if re.search(r"\b(technology|systems?|applications?|analytics) (administrator|specialist|coordinator|associate|analyst|support)|\banalytics\b.*\b(associate|2027)", t):
            return dict(out, decision="review", family="Technical role, scope unclear", group=A, reason="technology work inside another field: " + other.group(0))
        return dict(out, reason="different occupation: " + other.group(0))
    for name, rx in AMB:
        if rx.search(t):
            if name.startswith(("Graduate", "Intern")) and not TECHISH.search(t):
                rest = re.sub(r"[^a-z]+", " ", GENERIC.sub(" ", t)).split()
                if len([w for w in rest if len(w) > 2]) > 1 or (rest and re.search(r"engineer|marketing|sales|design|finance|legal|people|supply|quality|research|safety|manufactur|communicat|product|account|nurs|train|retail|store|market", " ".join(rest))):
                    return dict(out, reason="early-career role in another field: " + " ".join(rest)[:50])
            g = E if name.startswith(("Graduate", "Intern")) else A
            return dict(out, decision="review", family=name, group=g, reason="title alone is unclear")
    if anchor:
        return dict(out, decision="review", family="Technical role, scope unclear", group=P, reason="names IT but not the role")
    if LOW.search(t):  # names technology but not a clear role: keep it at the bottom of the queue instead of dropping it
        return dict(out, decision="review", family="Possible, low priority", group=A, reason="names technology, role unclear")
    return dict(out, reason="no target family in the title")
