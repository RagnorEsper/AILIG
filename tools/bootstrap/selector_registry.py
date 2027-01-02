"""Stable generated selector action IDs and link-only shard ownership."""

# IDs remain stable across module partitions; holes belong to the graph core.
SELECTORS = {
    25: "jsonplan",
    28: "fieldplan",
    29: "scopeplan",
    33: "lookupplan",
    35: "insertplan",
    39: "rowplan",
    40: "metaplan",
    41: "eventsize",
    42: "eventfill",
    44: "scheduleplan",
    51: "signatureplan",
    52: "paramplan",
    53: "payloadplan",
    57: "operationplan",
    60: "bodyplan",
    62: "flowplan",
    65: "emissionplan",
    67: "nameplan",
    72: "topologyplan",
    73: "loanplan",
    76: "loanentryplan",
    79: "loanedgeplan",
    83: "asmoperationplan",
    86: "asmtermplan",
    87: "memoryasmplan",
    89: "recordasmplan",
    90: "cirencodeplan",
    92: "cirblockplan",
    93: "recordencodeplan",
    94: "sourcescanplan",
    95: "sourcefindplan",
    96: "sourcenumberplan",
    99: "sourceindexplan",
    101: "memorycheckplan",
    102: "bytecheckplan",
    110: "memorylookupplan",
    112: "recordlayoutplan",
    115: "borrowedtypeplan",
    116: "borrowededgeplan",
    117: "borrowedinterfaceplan",
    118: "borrowedcallscan",
    119: "borrowedcfgplan",
    120: "borrowedframeplan",
    121: "borrowedmodulecsr",
    122: "descriptorfieldcopy",
    123: "sourcedelimiterplan",
    124: "sourceoperationplan",
    127: "sourceedgeplan",
    129: "sourceheaderplan",
    130: "sourceparametersplan",
    133: "sourcerouteplan",
    134: "borrowedsourceschedule",
    135: "outputeditplan",
    136: "jsontextplan",
    137: "recordsignatureplan",
    138: "recordvaluesplan",
    139: "memoryentryplan",
    140: "memorysourceschedule",
    141: "ciritemplan",
    142: "memorybufferplan",
    143: "recorddescriptorplan",
    144: "identifierplan",
    145: "formatscheduleplan",
    146: "textbankplan",
    148: "numbertextplan",
    149: "formatappendplan",
    150: "recordcirfieldsplan",
    151: "recordcirvaluesplan",
    152: "formatbindplan",
    153: "formatjoinplan",
    154: "formatownedappendplan",
    155: "formattypedrequestsplan",
    156: "cirarrayprojectionplan",
    157: "cirnumericmaterializeplan",
    158: "cirporthashplan",
    160: "cirschemaprojectionplan",
    161: "cirmnemonicplan",
    162: "cirnameclassplan",
    163: "cirsignaturetypesplan",
    164: "cirnamedportsplan",
    165: "cirparameterscopeplan",
    166: "cirreferencelookupplan",
    167: "cirargumentsplan",
    168: "cirentrysignatureplan",
    169: "cirobjectarrayplan",
    170: "cirblockframeplan",
    171: "cirexportsplan",
    172: "cirmixedreciperows",
    173: "cirrecipepreflight",
    174: "cirlocalindexplan",
    175: "cireffectcontinuation",
    176: "cirscalaroperands",
    177: "cirscalarliteral",
    178: "cirtargetsignature",
    179: "recordcsrappend",
    180: "recordcsroffsets",
    181: "ciramd64localschedule",
    182: "recordparameterappend",
    183: "recordsignatureappend",
    184: "cirverifiedframe",
    185: "cirverifiedtargets",
    186: "recorddeclarationappend",
    187: "scopegrowinsert",
    188: "recordfullpublication",
    189: "cirbodyschedule",
    190: "tokenpipelinecontrol",
    191: "cirdocumentcontrol",
    192: "freestandingcontrol",
    193: "memoryhashresolver",
    194: "memorycirroute",
    195: "memoryoperationsdecode",
    196: "memoryfunctionlookup",
    197: "memoryfunctionresult",
    198: "memorytypecatalogue",
    200: "memoryfunctionlayout",
    201: "memoryterminatordecode",
    202: "memorybodydecode",
    203: "memoryblockdecode",
    204: "memorysourceterminators",
    205: "memorysymbolresolution",
    206: "borrowedsemanticmetadata",
    207: "borrowedallocationpublish",
    208: "borrowedloanmetadata",
    209: "borrowedfreepublish",
    210: "memoryscalarmetadata",
    211: "memoryencodeshapes",
    212: "memoryasmrows",
    213: "borrowedasmrows",
    214: "memoryreferenceslots",
    215: "borrowededgerows",
    216: "borrowedtermrows",
    217: "memoryasmarguments",
    218: "tokenlayoutowned",
    219: "tokenlayoutrelease",
    220: "tokeneventowned",
    221: "tokensignatureowned",
    222: "scopeupsertplan",
    223: "recordscsrowned",
    224: "pendingcallappend",
    225: "cirparameterscopeowned",
    226: "cirlocalindexowned",
    227: "cirnamedportsowned",
    228: "cirsignaturetypesowned",
    229: "cirrecipeowned",
    230: "cirobjectarrayowned",
    231: "cirscalareffectverified",
    232: "cirentrytargetverified",
    233: "cirboundarguments",
    234: "cirpairedeffects",
    235: "cirrecordscopeowned",
    236: "cirentryarenaverified",
    237: "cirdocumentprojected",
    238: "cirretainedbodyschedule",
    239: "ciridentityplan",
    240: "cirbodybinding",
    241: "cirsignaturemark",
    242: "shadigestplan",
    243: "outputpublication",
    244: "documentbytesplan",
    245: "borrowedbinarymetadata",
    246: "borrowedbinarytype",
    247: "borrowedbinaryasm",
    248: "memorybinaryencode",
    249: "memorybinarymetadata",
    250: "memorybinaryasm",
    251: "borrowedpathcalls",
    252: "loanedgedirect",
    253: "borrowedloanrepeat",
    254: "borrowedpathprovenance",
    255: "borrowedarenaappend",
    256: "borrowedarenapartition",
    257: "borrowedmodulecalls",
    258: "borrowedmoduleprovenance",
    259: "borrowedmodulesignatures",
    260: "borrowedblocksemantics",
    261: "borrowedmodulesemantics",
    262: "memoryporttypes",
    263: "memorypathencode",
    264: "sourceeffects",
    265: "interfacetypes",
    266: "canonicalorder",
}

SHARDS = ("graphplans", "layoutplans", "controlplans", "decodeplans", "lifecycleplans")

def shard(action):
    if action in (263,264,265,266): return SHARDS[1]
    if action == 262: return SHARDS[3]
    if action in (258,259,260,261): return SHARDS[0]
    return SHARDS[0] if action < 100 else SHARDS[1] if action < 160 else SHARDS[2] if action < 195 else SHARDS[3] if action < 218 else SHARDS[4]


# Pure RULE and PAIR_PREFIX targets. Only the assembler sees local rule
# numbers. The machine has one fixed address space for fetch and evaluation.
# A module.main call uses 1024 + its actual action. Other targets have a
# stable ID even when an underlying body code or a shard changes.
MODULE_BASE = 1024
MODULE_ACTIONS = {
    23, 119, 127, 151, 183, 191, 199, 207, 215, 271, 319, 335, 343, 351,
    367, 375, 383, 391, 447, 407, 415, 439, 455, 463, 527, 535, 559, 599, 607, 615,
    743, 751, 759, 775, 799, 807, 815, 823, 831, 847, 855, 863,
}
MODULE_ALIASES = {
    68: 0, 69: 503, 70: 663, 71: 719, 113: 887, 144: 143, 145: 143,
    300: 911, 302: 919, 303: 879, 304: 519, 306: 903,
}
GRAPH_RULES = {
    24, 26, 27, 30, 31, 32, 34, 37, 38, 47, 49, 74, 75, 77, 78, 80, 81,
    84, 85, 88, 91, 100, 103, 104, 105, 111, 125, 126, 131, 132,
}
# The remaining rules unpack values inside the owning AILIG module.
SPECIAL = {
    147: 2001, 399: 2002, 431: 2003,
    43: 2101, 45: 2102, 46: 2103, 48: 2104, 50: 2105, 55: 2106,
    56: 2107, 58: 2108, 59: 2109, 97: 2110, 98: 2111, 106: 2112,
    107: 2113, 108: 2114, 109: 2115, 114: 2116, 115: 2117, 159: 2118,
    301: 2119, 305: 2120, 307: 2121, 900: 2122, 901: 2123, 902: 2124,
    63: 2200, 64: 2201, 54: 2300,
}
# Resolve overloaded local numbers at assembly time, before execution.
OVERRIDES = {
    ("jsonplan", 111): MODULE_BASE + 111,
    ("scheduleplan", 45): 2000,
    ("shadigestplan", 900): 2004,
    ("cirnameclassplan", 38): 2100,
    ("cirsignaturetypesplan", 38): 2100,
    ("cirsignaturetypesowned", 38): 2100,
    ("eventsize", 48): 2125,
    ("tokeneventowned", 48): 2125,
}
RULE_EXPORTS = {
    "module": {MODULE_BASE + a for a in MODULE_ACTIONS | set(MODULE_ALIASES.values()) | {111}}
              | set(range(2000, 2005)),
    "declaration": set(range(2100, 2126)),
    "flow": {2200, 2201},
    "value": {2300},
}


def rule_word(name, op, immediate):
    if op not in (9, 21):
        return immediate
    local = immediate & 65535 if op == 21 else immediate
    if (name, local) in OVERRIDES:
        target = OVERRIDES[name, local]
    elif local in GRAPH_RULES:
        return immediate
    elif local in MODULE_ACTIONS or local in MODULE_ALIASES:
        target = MODULE_BASE + MODULE_ALIASES.get(local, local)
    elif local in SPECIAL:
        target = SPECIAL[local]
    else:
        raise ValueError(f"{name}: unbound rule {local}")
    if not any(target in ids for ids in RULE_EXPORTS.values()):
        raise ValueError(f"{name}: missing AILIG target {target}")
    return (immediate & ~65535) | target if op == 21 else target
