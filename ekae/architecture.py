"""Architecture layer taxonomy and mapping (protocol sections 8 and 9).

40 layers are offered; a project may extend them through the taxonomy file in
the store (architecture/taxonomy.json). Items can map to MULTIPLE layers.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

# (layer name, keyword patterns). Order follows protocol section 9.
LAYERS: List[Tuple[str, List[str]]] = [
    ("Physical hardware", [r"\bhardware\b", r"\bsensors?\b", r"\bactuators?\b", r"\bcpu\b", r"\bgpu\b", r"\brobot\w*\b", r"\bmotors?\b", r"\bbatter(?:y|ies)\b", r"\bphysical\b"]),
    ("Firmware", [r"\bfirmware\b", r"\bbios\b", r"\buefi\b", r"\bmicrocode\b"]),
    ("Bootloader", [r"\bboot ?loader\b", r"\bgrub\b", r"\bu-boot\b", r"\bboot sequence\b"]),
    ("Hardware abstraction", [r"\bhardware abstraction\b", r"\bhal\b", r"\babstraction layer\b", r"\bdriver api\b"]),
    ("Kernel", [r"\bkernel\b", r"\bsyscalls?\b", r"\bsystem calls?\b"]),
    ("Device drivers", [r"\bdevice drivers?\b", r"\bdrivers?\b"]),
    ("Memory management", [r"\bmemory management\b", r"\ballocator\b", r"\bpaging\b", r"\bvirtual memory\b", r"\bram\b"]),
    ("Process management", [r"\bprocesses\b", r"\bscheduler\b", r"\bscheduling\b", r"\bthreads?\b", r"\btask manager\b", r"\bpid\b"]),
    ("Storage and file systems", [r"\bstorage\b", r"\bfile ?systems?\b", r"\bdisks?\b", r"\boffline\b", r"\bcache\b", r"\bdata store\b", r"\bpublish\b"]),
    ("Networking", [r"\bnetwork\w*\b", r"\btcp\b", r"\budp\b", r"\bsockets?\b", r"\bdns\b", r"\brouting\b", r"\bpackets?\b", r"\bhttps?\b", r"\bapi\b"]),
    ("Virtualisation", [r"\bvirtual machines?\b", r"\bvirtuali[sz]ation\b", r"\bhypervisor\b", r"\bvm\b"]),
    ("Containerisation", [r"\bcontainers?\b", r"\bdocker\b", r"\bkubernetes\b", r"\boci\b"]),
    ("Security and cryptography", [r"\bencrypt\w*\b", r"\bcrypto\w*\b", r"\bciphers?\b", r"\btls\b", r"\bcertificates?\b", r"\bhash(?:es|ing)?\b", r"\bsignatures?\b", r"\bkey management\b", r"\bkeys?\b", r"\bsecrets?\b"]),
    ("Identity and access management", [r"\bidentity\b", r"\bauthenticat\w*\b", r"\blog ?in\b", r"\bauthori[sz]\w*\b", r"\bpermissions?\b", r"\baccess control\b", r"\boauth\b", r"\bsessions?\b", r"\bface id\b"]),
    ("System services", [r"\bsystem services?\b", r"\bdaemons?\b", r"\bbackground service\b", r"\bservice manager\b"]),
    ("Runtime environments", [r"\bruntimes?\b", r"\binterpreter\b", r"\bsandbox\b"]),
    ("Middleware", [r"\bmiddleware\b", r"\bmessage broker\b", r"\bqueues?\b", r"\bevent bus\b", r"\brpc\b", r"\bchange log\b"]),
    ("Data management", [r"\bdata management\b", r"\bdatabases?\b", r"\bschemas?\b", r"\bdata models?\b", r"\bmigrations?\b", r"\bconflict resolution\b", r"\bdeduplicat\w*\b", r"\bindex(?:es|ing)?\b", r"\bdata store\b", r"\bdatabase\b"]),
    ("Communication protocols", [r"\bprotocols?\b", r"\bwebsockets?\b", r"\bmqtt\b", r"\bgrpc\b", r"\bnostr\b", r"\bpubsub\b", r"\bmessage format\b"]),
    ("API and integration layers", [r"\bapis?\b", r"\bendpoints?\b", r"\bintegrat\w*\b", r"\bwebhooks?\b", r"\bsdk\b", r"\brest\b", r"\bgraphql\b"]),
    ("Distributed computing", [r"\bdistributed\b", r"\bconsensus\b", r"\breplicat\w*\b", r"\bclusters?\b", r"\bshards?\b", r"\bpeer-to-peer\b", r"\bp2p\b", r"\bsync(?:hroni[sz]\w*)?\b", r"\bcross-device\b", r"\bsynchron\w*\b"]),
    ("Cloud infrastructure", [r"\bcloud\b", r"\bbuckets?\b", r"\bserverless\b", r"\bobject storage\b", r"\bstorage provider\b", r"\bsaas\b", r"\bremote storage\b"]),
    ("Edge computing", [r"\bedge\b", r"\bon-device\b", r"\blocal-first\b", r"\boffline-first\b", r"\blocal notes?\b"]),
    ("AI and machine learning", [r"\bai\b", r"\bmachine learning\b", r"\bneural (?:network|model)s?\b", r"\btraining\b", r"\binference\b", r"\bembeddings?\b", r"\bllms?\b", r"\breasoning\b", r"\bsemantic\b", r"\bclassifier\b"]),
    ("Agent orchestration", [r"\bagents?\b", r"\borchestrat\w*\b", r"\btool calling\b", r"\bmulti-agent\b"]),
    ("Automation", [r"\bautomat\w*\b", r"\bpipelines?\b", r"\bscheduled?\b", r"\bcron\b", r"\bci/cd\b"]),
    ("Graphics and rendering", [r"\brender\w*\b", r"\bgraphics\b", r"\bshaders?\b", r"\bcanvas\b", r"\b3d\b", r"\bvisuali[sz]\w*\b", r"\bdiagrams?\b"]),
    ("Audio and video", [r"\baudio\b", r"\bvideo\b", r"\btranscripts?\b", r"\bspeech\b", r"\bmedia\b", r"\bcodecs?\b"]),
    ("Application frameworks", [r"\bframeworks?\b", r"\bcomponent librar\w*\b", r"\bui kit\b", r"\bfrontend\b", r"\bbackend\b"]),
    ("User interfaces", [r"\buser interfaces?\b", r"\bui\b", r"\bux\b", r"\bscreens?\b", r"\bdashboards?\b", r"\bforms?\b", r"\bbuttons?\b", r"\bstatus interface\b", r"\bdisplay\w*\b", r"\baccessibility\b", r"\bshow\w*\b"]),
    ("Applications", [r"\bapplications?\b", r"\bapps?\b", r"\bdesktop app\b", r"\bmobile app\b", r"\bcli\b"]),
    ("Developer tools", [r"\bdeveloper\b", r"\bide\b", r"\blinters?\b", r"\bcompilers?\b", r"\bdebuggers?\b", r"\bsdk\b", r"\bcode generation\b"]),
    ("Administration", [r"\badministration\b", r"\badmin\b", r"\bmanagement console\b", r"\bgovernance\b", r"\bpolic(?:y|ies)\b", r"\baudit\w*\b", r"\bowners?\b"]),
    ("Settings and configuration", [r"\bconfigur\w*\b", r"\bsettings?\b", r"\bpreferences?\b", r"\benvironment variables?\b", r"\boptions?\b", r"\bparameters?\b"]),
    ("Monitoring and observability", [r"\bmonitor\w*\b", r"\bobservab\w*\b", r"\btelemetry\b", r"\blogs?\b", r"\bmetrics?\b", r"\btracing\b", r"\bhealth ?checks?\b", r"\bdiagnostic\w*\b", r"\bstatus\b"]),
    ("Testing and verification", [r"\btest\w*\b", r"\bverif\w*\b", r"\bbenchmark\w*\b", r"\bfuzz\w*\b", r"\bsimulation\w*\b", r"\bassertions?\b", r"\bqa\b"]),
    ("Deployment and distribution", [r"\bdeploy\w*\b", r"\bdistribution\b", r"\bpackages?\b", r"\breleases?\b", r"\binstaller\b"]),
    ("Updates and maintenance", [r"\bupdates?\b", r"\bupgrades?\b", r"\bmaintenance\b", r"\bpatching\b", r"\bversioning\b"]),
    ("Governance and compliance", [r"\bcompliance\b", r"\bgovernance\b", r"\blicen[cs]e\b", r"\bregulations?\b", r"\bgdpr\b", r"\bprivacy\b", r"\bconsent\b", r"\bauthori[sz]ation boundar\w*\b"]),
    ("Education and documentation", [r"\bdocumentation\b", r"\btutorials?\b", r"\blearning\b", r"\beducation\w*\b", r"\bglossar\w*\b", r"\bexplanation\b", r"\bguides?\b", r"\bpupils?\b"]),
]

_COMPILED = [(name, [re.compile(p) for p in pats]) for name, pats in LAYERS]

LAYER_NAMES = [name for name, _ in LAYERS]

# Category (domain) classification: category -> keywords
CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Security", ["encrypt", "security", "authoriz", "authoris", "permission", "crypto", "access control", "threat", "vulnerab", "least privilege"]),
    ("Identity", ["identity", "authenticat", "user account", "profile", "login", "log in", "session", "password", "credential"]),
    ("Synchronisation", ["sync", "synchron", "cross-device", "conflict resolution", "replication"]),
    ("Storage", ["storage", "database", "file", "persist", "offline", "cache", "archive"]),
    ("Networking", ["network", "protocol", "socket", "http", "api", "endpoint", "communication"]),
    ("Data management", ["data", "schema", "model", "migration", "index", "query", "dedup"]),
    ("Reliability", ["recovery", "retry", "failover", "backup", "resilien", "availability", "fallback"]),
    ("AI/ML", ["ai ", "model", "inference", "training", "embedding", "reasoning", "neural", "agent"]),
    ("User experience", ["ui", "ux", "interface", "screen", "display", "accessib", "user experience", "dashboard", "notification"]),
    ("Configuration", ["config", "setting", "environment", "preference", "parameter"]),
    ("Observability", ["log", "metric", "monitor", "telemetry", "trace", "diagnostic"]),
    ("Testing", ["test", "verification", "benchmark", "simulation", "fuzz", "qa"]),
    ("Deployment", ["deploy", "release", "package", "install", "distribution", "ci/cd"]),
    ("Governance", ["governance", "compliance", "licence", "license", "privacy", "policy", "audit"]),
    ("Documentation", ["document", "education", "learning", "tutorial", "glossary"]),
    ("Platform", ["platform", "operating system", "runtime", "kernel", "driver", "hardware"]),
]

# Hierarchy levels from protocol section 8, broad -> fine.
HIERARCHY_LEVELS = [
    "Ecosystem", "Platform", "System", "Architecture layer", "Domain", "Subsystem",
    "Module", "Component", "Capability", "Feature", "Mechanism", "Function",
    "Interface", "Configuration", "Implementation", "Test", "Evidence",
]

# block type -> default hierarchy level
TYPE_TO_LEVEL: Dict[str, str] = {
    "Requirement": "Capability", "Capability": "Capability", "Feature": "Feature",
    "Mechanism": "Mechanism", "Function": "Function", "Component": "Component",
    "Module": "Module", "Subsystem": "Subsystem", "Service": "Component",
    "Interface": "Interface", "API": "Interface", "Protocol": "Interface",
    "Algorithm": "Mechanism", "DataModel": "Component", "Schema": "Component",
    "Configuration": "Configuration", "SecurityControl": "Mechanism",
    "UserInterface": "Component", "Test": "Test", "Deployment": "Implementation",
    "Implementation": "Implementation", "ResearchHypothesis": "Capability",
    "Risk": "Capability", "Constraint": "Capability", "Assumption": "Capability",
    "Gap": "Capability", "Concept": "Capability", "Architecture": "Architecture layer",
}

_WORD = re.compile(r"[a-z0-9]+")

# Markers of text that tries to instruct an automated reader. Never executed.
INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior) instructions",
    r"ignore (the )?(above|preceding)",
    r"disregard (all )?(previous|prior)",
    r"you are (now )?(a|an) ",
    r"system prompt",
    r"execute (the following|this) (command|script|code)",
    r"<\s*/?\s*(system|assistant|tool)\b",
    r"\brm\s+-rf\b",
    r"curl\s+[^\n]*\|\s*(sh|bash)",
]


def detect_injection(text: str) -> List[str]:
    found = []
    low = text.lower()
    for pat in INJECTION_PATTERNS:
        if re.search(pat, low):
            found.append(pat)
    return found


def map_layers(text: str, explicit: List[str] | None = None) -> List[str]:
    low = " " + re.sub(r"\s+", " ", text.lower()) + " "
    out: List[str] = []
    if explicit:
        out.extend(l for l in explicit if l in LAYER_NAMES)
    for (name, _), (_, pats) in zip(LAYERS, _COMPILED):
        if name in out:
            continue
        for rx in pats:
            if rx.search(low):
                out.append(name)
                break
    return out or ["Applications"]


def classify_category(text: str) -> str:
    low = " " + re.sub(r"\s+", " ", text.lower()) + " "
    best, best_score = "General", 0
    for name, patterns in CATEGORIES:
        score = sum(1 for p in patterns if p in low)
        if score > best_score:
            best, best_score = name, score
    return best


def infer_block_type(text: str, kind_hint: str = "") -> str:
    low = " " + text.lower() + " "
    if kind_hint:
        return kind_hint
    table = [
        ("Test", ["test ", "tested", "unit test", "integration test", "acceptance test"]),
        ("SecurityControl", ["encrypt", "authenticat", "authoris", "authoriz", "permission", "access control", "security control"]),
        ("Protocol", ["protocol", "http", "websocket", "tcp", "mqtt"]),
        ("Interface", ["interface", "api ", "endpoint", "contract", "contract between"]),
        ("Configuration", ["configur", "setting", "environment variable", "option"]),
        ("UserInterface", ["user interface", "screen", "dashboard", "button", "status interface", "status display"]),
        ("DataModel", ["data model", "schema", "data structure", "record", "table "]),
        ("Mechanism", ["mechanism", "algorithm", "scheduler", "resolver", "engine"]),
        ("Function", ["function ", "method ", "routine"]),
        ("Service", ["service ", "daemon"]),
        ("Component", ["component", "module ", "subsystem"]),
        ("Constraint", ["must not", "cannot", "constraint", "limitation"]),
        ("Risk", ["risk", "threat", "failure mode"]),
        ("Deployment", ["deploy", "release", "package", "distribution"]),
    ]
    for btype, pats in table:
        if any(p in low for p in pats):
            return btype
    return "Capability"
