"""Extend native CA bot tables for authorized UN production.

Keep all original non-UN entries, append only known UN aliases or explicit role
entries, and queue-gated native paid airlift logistics.
"""
import re
STRUCTURES={
 'un.fact','un.power','un.refinery','un.barracks','un.silo','un.airstrip','un.forwardfactory',
 'un.radar','un.heavyfactory','un.repair','un.helipad','un.airfield','un.airborne.base',
 'un.research.allied','un.research.soviet','un.research.gdi','un.research.arc',
 'un.shipyard.allied','un.shipyard.soviet','un.shipyard.gdi',
 'un.guard','un.aa','un.advancedguard','un.wall','un.funding','un.nanite.generator','un.shortsword'
}
UNITS={
 'un.mcv','un.harvester','un.e1','un.e2','un.e3','un.e6','un.dog','un.gtnk',
 'un.guardian','un.guardian.tow','un.btr','un.katyusha','un.v2','un.mirage',
 'un.hovermlrs','un.battledrone','un.mammoth','un.chronotank','un.xo','un.vulkan',
 'un.yak','un.interceptor','un.aurora','un.battleship','un.frigate','un.carrier',
 'un.medi','un.mech','un.cmsr','un.seal','un.mobile.radar','un.ifv.medical','un.ifv.repair'
}
# Do not send unarmed/transport/helper/payload actors into attack squads or purchase
# them as ordinary army units. Their special transport orders lack a complete AI.
EXCLUDED={
 'un.c17','un.galaxy','un.awacs','un.recon.drone','un.hornet',
 'un.apc','un.landingcraft','un.minidrone','un.nanite.support',
 'un.mobile.radar','un.einstein','un.spy','un.naval.hammerhead.missile',
 'un.aurora.missile.accurate','un.aurora.missile.scattered'
}
AI_AIRLIFT_ORDERS={'un.airlift.ai.order.'+tag for tag in ('grizzly','battle','chrono','support','engineer','rocket','mixed','platoon','elite')}
LISTS=set('HarvesterTypes RefineryTypes McvTypes ConstructionYardTypes McvFactoryTypes PowerTypes BarracksTypes VehiclesFactoryTypes ProductionTypes NavalProductionTypes SiloTypes AntiAirTypes DefenseTypes CapturingActorTypes CapturableActorTypes AirUnitsTypes NavalUnitsTypes HarasserTypes StaticAntiAirTypes AirToAirUnits AirThreatUnits ExcludeFromSquadsTypes HighValueTargetTypes RepairActorTypes'.split())
DICT=set('BuildingIntervals BuildingDelays BuildingLimits BuildingFractions UnitIntervals UnitDelays UnitLimits UnitsToBuild AirSquadTargetArmorTypes'.split())
EXTRA_LISTS={
 'AirUnitsTypes':['un.interceptor'],
 'AirThreatUnits':['un.interceptor'],
 'AirToAirUnits':['un.interceptor'],
 'NavalUnitsTypes':['un.carrier'],
 'ExcludeFromSquadsTypes':sorted(EXCLUDED),
}
# Conservative explicit AI-only weights, not human build limits. All actual
# production is still subject to native Buildable and queue prerequisites.
BUILD_EXTRA={
 'BuildingFractions':{'un.airborne.base':'1','un.research.arc':'1','un.funding':'1','un.shortsword':'1','un.communication':'1','un.oil.derrick':'1','un.oil.refinery':'1'},
 'BuildingLimits':{'un.airborne.base':'1','un.research.arc':'1','un.funding':'1','un.shortsword':'1','un.communication':'2','un.oil.derrick':'2','un.oil.refinery':'1','un.airstrip':'1'},
 'BuildingDelays':{'un.airborne.base':'6375','un.research.arc':'6375','un.funding':'8000','un.shortsword':'8000','un.communication':'4500','un.oil.derrick':'7500','un.oil.refinery':'7500'},
}
UNIT_EXTRA={
 'UnitsToBuild':{**{a:'2' for a in sorted(AI_AIRLIFT_ORDERS)},'un.galaxy':'2','un.interceptor':'3','un.hovermlrs':'15','un.ifv.medical':'2','un.ifv.repair':'2','un.mobile.radar':'1','un.cmsr':'2','un.medi':'3','un.mech':'3','un.seal':'5'},
 'UnitLimits':{**{a:'1' for a in sorted(AI_AIRLIFT_ORDERS)},'un.galaxy':'1','un.interceptor':'2','un.hovermlrs':'6','un.ifv.medical':'2','un.ifv.repair':'2','un.mobile.radar':'1','un.cmsr':'1','un.medi':'3','un.mech':'3','un.seal':'3'},
 'UnitDelays':{'un.galaxy':'6375','un.interceptor':'3750','un.hovermlrs':'2250','un.ifv.medical':'2250','un.ifv.repair':'2250'},
 'AirSquadTargetArmorTypes':{'un.interceptor':'Aircraft'},
}

def integrate_ai(path,inventory):
    aliases={}
    known={i['actor'] for i in inventory}
    # Script payloads/auxiliary actors may not be listed in inventory, but are
    # generated explicitly by the rule generator. Only use named existing ones.
    known|=AI_AIRLIFT_ORDERS
    known|={'un.naval.hammerhead.missile','un.aurora.missile.accurate','un.aurora.missile.scattered'}
    for item in inventory:
        a=item['actor']
        if a in STRUCTURES|UNITS:
            aliases.setdefault(item['source'].lower(),[]).append(a)
    # A donor variant may never appear in native bot tables. Map the hover
    # launcher to its reference chassis too; cap/weight explicitly below.
    aliases.setdefault('hsam',[]).append('un.hovermlrs')
    source=path.read_text().splitlines()
    # Naval profile omits some optional dictionaries. Add only new UN entries
    # where the engine trait supports the field, without changing other actors.
    expanded=[]; start=0
    while start<len(source):
        line=source[start]
        if re.match(r'^\t(?:BaseBuilderBotModuleCA|UnitBuilderBotModuleCA)@[^:]+:',line):
            end=start+1
            while end<len(source) and (source[end].startswith('\t\t') or not source[end].strip() or source[end].lstrip().startswith('#')):
                end+=1
            block=source[start:end]
            expanded.extend(block)
            fields_to_add=('BuildingFractions','BuildingLimits','BuildingDelays') if 'BaseBuilder' in line else ('UnitLimits','UnitDelays')
            for field in fields_to_add:
                if not any(x.startswith('\t\t'+field+':') for x in block):
                    expanded.append('\t\t'+field+':')
            start=end
        else:
            expanded.append(line);start+=1
    source=expanded
    # Parse repeated nested dicts by block boundary. Keep original line ordering.
    out=[]; parents={}; i=0
    pat=re.compile(r'^(\t+)([^:\t]+):\s*(.*?)\s*$')
    while i<len(source):
        line=source[i];m=pat.match(line)
        if not m:
            out.append(line);i+=1
            if line and not line.startswith(('\t','#')):parents.clear()
            continue
        indent,key,value=m.groups();depth=len(indent)
        for level in list(parents):
            if level>=depth:del parents[level]
        trait=parents.get(1,'')
        comp=parents.get(2,'')
        if key in LISTS:
            entries=[v.strip() for v in value.split(',') if v.strip()]
            additions=[a for v in entries for a in aliases.get(v,[]) if a not in entries]
            if key=='McvFactoryTypes':
                additions=[a for a in additions if a=='un.heavyfactory']
            if key=='NavalUnitsTypes':
                additions=[a for a in additions if a!='un.landingcraft']
            additions+=EXTRA_LISTS.get(key,[])
            additions=list(dict.fromkeys(a for a in additions if a in known and a not in entries))
            if additions:line+=(', ' if value else ' ')+', '.join(additions)
        out.append(line)
        parents[depth]=key
        if key in DICT and not value:
            # original dictionary is a block of direct child scalar fields
            j=i+1; block=[]; present=set()
            while j<len(source):
                child=pat.match(source[j])
                if not child or len(child[1])!=depth+1:break
                block.append((source[j],child[2],child[3]));present.add(child[2]);j+=1
            additions={}
            if key in BUILD_EXTRA and trait.startswith('BaseBuilderBotModuleCA'):
                additions.update(BUILD_EXTRA[key])
            if key=='AirSquadTargetArmorTypes' and trait.startswith('SquadManagerBotModuleCA'):
                additions.update(UNIT_EXTRA[key])
            if trait.startswith('UnitBuilderBotModuleCA') and key in UNIT_EXTRA:
                additions.update(UNIT_EXTRA[key])
            if trait=='UnitCompositionsBotModule' and comp=='Composition@Baseline' and key=='UnitsToBuild':
                additions.update(UNIT_EXTRA[key])
            # Faction-gated non-UN compositions are not copied into UN.
            copy_aliases=not (trait=='UnitCompositionsBotModule' and comp.startswith('Composition@') and comp not in ('Composition@Baseline','Composition@InfantryRaid','Composition@VehicleRaid','Composition@StealthTankAssault'))
            for original,k,v in block:
                out.append(original)
                if copy_aliases:
                    for a in aliases.get(k,[]):
                        if a in known and a not in present and a not in additions:
                            out.append(indent+'\t'+a+': '+v);present.add(a)
            for a,v in additions.items():
                if a in known and a not in present:
                    out.append(indent+'\t'+a+': '+v);present.add(a)
            i=j;continue
        i+=1
    path.write_text('\n'.join(out)+'\n')
