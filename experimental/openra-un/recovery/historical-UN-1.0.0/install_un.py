#!/usr/bin/env python3
"""Generate a UN overlay in a COPY of an extracted CA mod. No assets included."""
import argparse, pathlib, re, shutil, hashlib, json, sys
from collections import OrderedDict
P=pathlib.Path
def parse(s):
    out=OrderedDict(); a=None; t=None
    for line in s.splitlines():
        if not line.strip() or line.lstrip().startswith('#'): continue
        m=re.match(r'^([^\s][^:]*):\s*(.*)$',line)
        if m: a=m[1]; out[a]=OrderedDict(); t=None; continue
        m=re.match(r'^\t([^\t:][^:]*):\s*(.*)$',line)
        if m and a is not None: t=m[1]; out[a][t]=[m[2]]; continue
        if a is not None and t is not None and line.startswith('\t\t'): out[a][t].append(line)
    return out
def fields(d,k): return {x.strip().split(':',1)[0]:x.strip().split(':',1)[1].strip() for x in d.get(k,[])[1:] if x.count(':') and x.startswith('\t\t') and not x.startswith('\t\t\t')}
def emit(a,t):
    return a+':\n'+''.join('\t'+k+':'+(' '+v[0] if v[0] else '')+'\n'+''.join(l+'\n' for l in v[1:]) for k,v in t.items())+'\n'
def prop(**kw): return ['']+[f'\t\t{k}: {v}' for k,v in kw.items()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def generate(mod):
    rules=mod/'rules'; allactors={}; duplicate_actors=set()
    for p in sorted(rules.glob('*.yaml')):
        if p.name=='un.yaml' or ' ' in p.name: continue
        raw=p.read_text()
        allactors.update(parse(raw))
        for block in re.split(r'(?m)(?=^[^\s#][^:]*:\s*$)',raw):
            if not block.strip():continue
            keys=re.findall(r'(?m)^\t([^\t:]+):',block)
            if len(keys)!=len(set(keys)):duplicate_actors.add(block.split(':',1)[0])
    def resolve(a,stack=()):
        if a in stack or a not in allactors: return {}
        t=OrderedDict()
        for k,v in allactors[a].items():
            if k.startswith('Inherits'): t.update(resolve(v[0],stack+(a,)))
        for k,v in allactors[a].items():
            if k.startswith('Inherits'):continue
            if k.startswith('-'):t.pop(k[1:],None)
            elif k in t:
                f=fields(t,k); f.update(fields({k:v},k)); t[k]=prop(**f)
            else:t[k]=v
        return t
    generated=OrderedDict(); inventory=[]; weapons=OrderedDict()
    weapon_text='\n'.join(p.read_text() for p in (mod/'weapons').glob('*.yaml'))
    grenade='CA.GDI.Grenade' if re.search(r'(?m)^CA\.GDI\.Grenade:',weapon_text) else 'GrenadeJJ'
    def clone(base,aid,prereq=None, *, charge=0, name=None, noextra=False, tweaks=None, remove=(), drone=False, building=False, strip_power=False, limit=None, queue=None):
        if base not in allactors: raise ValueError('Missing actor '+base)
        r=resolve(base); t=OrderedDict(Inherits=[base])
        picture=fields(r,'RenderSprites').get('Image',base.lower())
        t['RenderSprites']=prop(Image=picture)
        if 'ValidFactions' in r:t['ValidFactions']=prop(Factions='un')
        if 'TracksCapturedFaction' in r:t['-TracksCapturedFaction']=['']
        if prereq is not None:
            limits=[x.strip() for x in fields(r,'Buildable').get('Prerequisites','').split(',') if x.strip().startswith('~techlevel.')] if base!='NUK2' else []
            b={'Prerequisites':', '.join(['~player.un']+prereq+limits)}
            if queue:b['Queue']=queue
            if base=='DOG':b.update(Queue='InfantrySQ, InfantryMQ',BuildAtProductionType='Soldier')
            if drone and 'un.heavyfactory' in prereq:b['BuildAtProductionType']='UNHeavy'
            elif drone and 'un.lightfactory' in prereq:b['BuildAtProductionType']='UNLight'
            if limit is not None:b['BuildLimit']=str(limit)
            t['Buildable']=prop(**b)
        elif 'Buildable' in r:t['-Buildable']=['']
        if name:t['Tooltip']=prop(Name=name)
        if drone:
            if 'AttachableTo@MINIDRONE' not in r:raise ValueError(f'{base} cannot attach drone')
            t['AttachOnCreation']=prop(Actor='mdrn.attached')
            charge+=225
        if charge:
            val=fields(r,'Valued').get('Cost')
            if val is None:raise ValueError('No price '+base)
            t['Valued']=prop(Cost=int(val)+charge)
        # Prevent tech-route transforms and production replacement from donor branches.
        for k in r:
            if k.startswith(('Upgradeable@','ReplacedInQueue','WithDecoration@UpgradeOverlay')): t['-'+k]=['']
            if strip_power and ('Power' in k.split('@')[0] and ('Power' in k.split('@')[0] and ('OrderPower' in k or 'ActorPower' in k or k.split('@')[0].endswith('Power') or 'SupportPower' in k.split('@')[0])) and k.split('@')[0] not in ('Power','ScalePowerWithHealth','DisabledByPowerOutage')):
                t['-'+k]=['']
            if building and k.startswith(('ProvidesPrerequisite@','ProvidesPrerequisiteValidatedFaction@')):
                if fields(r,k).get('Prerequisite','').startswith(('structures.','vehicles.','infantry.','aircraft.','ships.')):t['-'+k]=['']
        for k in remove:
            if k in r:t['-'+k]=['']
        if tweaks:t.update(tweaks)
        generated[aid]=t; inventory.append({'actor':aid,'source':base,'prerequisites':prereq,'mini_drone':drone,'added_cost':charge})
        return t
    if 'YF23' not in allactors or not re.search(r'(?m)^CA\.HornetASW:',weapon_text):
        raise ValueError('0.8.3 requires the supplied Dec 18 full CA rules + weapons archive; the standalone AppImage/Nov rules are not compatible with the air and naval designs.')
    # Standalone faction, not the broad unf faction already present in the Dec build.
    generated['Player']=OrderedDict({'ProvidesPrerequisite@UN':prop(Prerequisite='player.un',Factions='un')})
    generated['^BaseWorld']=OrderedDict({'Faction@UN':prop(Name='faction-un-peace.name',InternalName='un',Side='Earth',Description='faction-un-peace.description')})
    generated['World']=OrderedDict()
    for cls,support in [('none',''),('light','un.e1,un.e1,un.e1,un.e3,un.e3'),('heavy','un.e1,un.e1,un.e1,un.e3,un.e3,un.e3,un.gtnk,un.gtnk')]:
        label={'none':'mcv-only','light':'light-support','heavy':'heavy-support'}[cls]
        v=dict(Class=cls,ClassName='options-starting-units.'+label,Factions='un',BaseActor='un.mcv')
        if support:v.update(SupportActors=support,InnerSupportRadius=3,OuterSupportRadius=5)
        generated['World']['StartingUnits@UN'+cls]=prop(**v)
    # explicit faction whitelist: exclude original catalog only for UN, not other factions.
    for a,t in allactors.items():
        if a.startswith('^') or a in duplicate_actors or 'Buildable' not in t:continue
        if 'Prerequisites' in fields(t,'Buildable'):
            old=fields(t,'Buildable')['Prerequisites']
            generated[a]=OrderedDict(Buildable=prop(Prerequisites=(old+', ' if old else '')+'~!player.un'))
    clone('FACT','un.fact',building=True,strip_power=True, tweaks={'Transforms':prop(IntoActor='un.mcv'),'ProvidesPrerequisite@UNYard':prop(Prerequisite='un.yard')})
    clone('MCV','un.mcv',['un.heavyfactory'],drone=True,tweaks={'Transforms':prop(IntoActor='un.fact')})
    def b(base,aid,req,**kw):
        t=clone(base,aid,['un.yard']+req,building=True,strip_power=True,**kw)
        t['ProvidesPrerequisite@UNSelf']=prop(Prerequisite=aid)
        return t
    b('NUK2','un.power',[],name='UN Advanced Power Plant')
    # Functional ore unloading uses PROC. Neutral OILR is separate discount facility.
    b('PROC','un.refinery',['un.power'],name='UN Resource Refinery',tweaks={'FreeActor':prop(Actor='un.harvester')})
    b('PYLE','un.barracks',['un.power'],name='UN Barracks')
    b('SILO','un.silo',['un.refinery'])
    b('AIRS','un.airstrip',['un.refinery'],limit=1,name='UN Air-delivery Depot',tweaks={'ProvidesPrerequisite@UNLight':prop(Prerequisite='un.lightfactory')})
    b('WEAP','un.forwardfactory',['un.refinery'],name='UN Forward Factory',tweaks={'ProvidesPrerequisite@UNLight':prop(Prerequisite='un.lightfactory')})
    b('HQ','un.radar',['un.refinery'],name='UN Radar')
    b('WEAP.TD','un.heavyfactory',['un.radar'],name='UN Heavy Weapons Factory',tweaks={'ProvidesPrerequisite@UNLight':prop(Prerequisite='un.lightfactory'),'Production@SQVEH':prop(Produces='VehicleSQ, ParadropVehicle, UNLight, UNHeavy'),'Production@MQVEH':prop(Produces='VehicleMQ, ParadropVehicle, UNLight, UNHeavy')})
    for key in ('un.airstrip','un.forwardfactory'):
        for prod in ('SQVEH','MQVEH'):
            typ='ProductionAirdropCA' if key=='un.airstrip' else 'Production'
            generated[key][typ+'@'+prod]=prop(Produces=('VehicleSQ' if prod=='SQVEH' else 'VehicleMQ')+', ParadropVehicle, UNLight')
    b('FIX','un.repair',['un.radar'],name='UN Nanite Repair Facility')
    b('HPAD','un.helipad',['un.radar'],name='UN Helipad')
    b('AFLD.GDI','un.airfield',['un.radar'],name='UN Airfield')
    for base,aid in [('ATEK','allied'),('STEK','soviet'),('GTEK','gdi'),('GTEK','arc')]:
        b(base,'un.research.'+aid,['un.radar','un.heavyfactory'],name='UN '+aid.upper()+' Research Center')
    for base,aid in [('SYRD','allied'),('SPEN','soviet'),('SYRD.gdi','gdi')]:
        b(base,'un.shipyard.'+aid,['un.radar'],name='UN '+aid.upper()+' Shipyard')
    for base,aid,req in [('GTWR','guard',['un.barracks']),('BRIK','wall',['un.power']),('CRAM','aa',['un.radar']),('ATWR','advancedguard',['un.research.gdi'])]:
        b(base,'un.'+aid,req)
    # Neutral capture is a separate channel; all infantry retain original vehicle capture.
    for a,r in allactors.items():
        if not a.startswith('^') and any(k.startswith('Inherits') and v[0]=='^TechBuilding' for k,v in r.items()) and 'Capturable' in resolve(a):
            generated.setdefault(a,OrderedDict())['Capturable@UNNeutral']=prop(Types='un-neutral')
    capture=prop(CaptureTypes='un-neutral',CaptureDelay=0,ConsumedByCapture='False',ValidRelationships='Neutral')
    for base in ['E1','E2','E3','MEDI','MECH','E6','DOG','SPY','CMSR','E7']:
        req=['un.barracks']
        if base in ('SPY','E7'):req+=['un.research.allied']
        if base=='CMSR':req+=['un.research.soviet']
        tweaks=OrderedDict({'CaptureManager':prop(),'Captures@UNNeutral':capture})
        remove=[]
        if base=='E6':tweaks['Captures']=prop(CaptureTypes='building',CaptureDelay=0,ConsumedByCapture='False',SabotageThreshold=0,ValidRelationships='Enemy, Neutral')
        if base=='CMSR':
            remove=['ProximityExternalCondition@Inspiration','WithRadiatingCircle','WithDecoration@CMSRPIP']
            tweaks['TooltipExtras']=prop(Attributes='Detects cloaked units and spies')
        if base=='SPY':
            remove=[k for k in resolve(base) if k.startswith(('Disguise','WithDisguis','WithDecoration@disguise','WithDecoration@CommandoSkull','WithDecoration@SealIcon','WithDecoration@CommissarStar','WithIdleOverlay@Inspiration','Targetable@Disguised','WithColoredSelectionBox@Disguised'))]
            tweaks.update(Tooltip=prop(Name='UN Spy'),WithInfantryBody=prop(DefaultAttackSequence='shoot',IdleSequences='idle1,idle2',StandSequences='stand,stand2'),TooltipExtras=prop(Attributes='Infiltrates buildings; no disguise'),Infiltrates=prop(Types='ResetSupportPowerInfiltrate, PowerOutageInfiltrate, VetInfiltrate, ResetShroudInfiltrate'))
        clone(base,'un.'+base.lower(),req,tweaks=tweaks,remove=remove)
    # RC7: explicit map-authored local militia, never a constructible or recruited unit.
    # Only these actors and UN liaison actors carry the bilateral weapon exclusion markers.
    militia=clone('E1','un.local.militia',name='Local Militia',remove=['Encyclopedia','MustBeDestroyed','Convertible','ProducibleWithLevel','WithProductionIconOverlay']+[k for k in resolve('E1') if k.startswith('Captures')])
    militia['Targetable@UNMilitia']=prop(TargetTypes='UNLocalMilitia',RequiresCondition='un-militia-identity')
    militia['TooltipExtras']=prop(Attributes='Neutral local militia; accepts UN liaison destination orders without ownership transfer.')
    for aid in ('un.spy','un.cmsr'):
        generated[aid]['GrantConditionOnPrerequisite@UNLiaison']=prop(Condition='un-liaison',Prerequisites='player.un')
        generated[aid]['Targetable@UNLiaison']=prop(TargetTypes='UNLiaison',RequiresCondition='un-liaison')
    for donor,dest,exclude in [('M1Carbine','UN.MilitiaRifle','UNLiaison'),('M1CarbineBATF','UN.MilitiaRifleBATF','UNLiaison'),('CommissarPistol','UN.LiaisonPistol','UNLocalMilitia')]:
        # Preserve inherited invalid target lists at both weapon and damage warhead level.
        weapons[dest]=OrderedDict(Inherits=[donor],InvalidTargets=[exclude],**{'Warhead@1Dam':prop(InvalidTargets=exclude)})
    generated['un.cmsr']['Armament@PRIMARY']=prop(Weapon='UN.LiaisonPistol')
    generated['un.cmsr']['Armament@BATF']=prop(Weapon='UN.LiaisonPistol')
    # Ordinary authored E1 / E2 / E3 can opt into militia identity, but only
    # a named noncombatant Militia owner receives this condition from Lua.
    # Original armaments remain active everywhere else, including UN clones.
    donor_weapon_defs=parse(weapon_text)
    weapon_names={k.lower():k for k in donor_weapon_defs}
    def weapon_field(name,key,child=None,seen=()):
        if name in seen or name not in donor_weapon_defs:return ''
        t=donor_weapon_defs[name]
        val=''
        for k,v in t.items():
            if k.startswith('Inherits'):
                prior=weapon_field(v[0],key,child,seen+(name,))
                if prior:val=prior
        if key in t:
            found=fields(t,key).get(child) if child else t[key][0]
            if found is not None:val=found
        return val
    def exclude_liaison(name):
        name=weapon_names.get(name.lower(),name)
        alias='UN.Militia.'+name
        if alias in weapons:return alias
        def append(value):return ', '.join(dict.fromkeys([x.strip() for x in (value+', UNLiaison').split(',') if x.strip()]))
        w=OrderedDict(Inherits=[name],InvalidTargets=[append(weapon_field(name,'InvalidTargets'))])
        # Cover active damage warheads, including inherited ones.
        def warheads(n,seen=()):
            if n in seen or n not in donor_weapon_defs:return {}
            out={}
            for k,v in donor_weapon_defs[n].items():
                if k.startswith('Inherits'):out.update(warheads(v[0],seen+(n,)))
                elif k.startswith('-Warhead'):out.pop(k[1:],None)
                elif k.startswith('Warhead') and v[0]:out[k]=v[0]
            return out
        for k,typ in warheads(name).items():
            if 'Damage' in typ or 'Condition' in typ:
                w[k]=prop(InvalidTargets=append(weapon_field(name,k,'InvalidTargets')))
        weapons[alias]=w
        return alias
    for original in ('E1','E2','E3'):
        t=generated.setdefault(original,OrderedDict())
        t['ExternalCondition@UNMilitiaIdentity']=prop(Condition='un-militia-identity',TotalCap=1)
        t['Targetable@UNMilitiaIdentity']=prop(TargetTypes='UNLocalMilitia',RequiresCondition='un-militia-identity')
        t['ExternalCondition@UNMilitiaProtection']=prop(Condition='un-liaison-protected',TotalCap=1)
        t['DamageMultiplier@UNMilitiaProtection']=prop(Modifier=75,RequiresCondition='un-militia-identity && un-liaison-protected')
        for k in resolve(original):
            if not k.startswith('Armament'):continue
            f=fields(resolve(original),k)
            if not f.get('Weapon'):continue
            cond=f.get('RequiresCondition')
            alt=dict(f)
            alt['Weapon']=exclude_liaison(f['Weapon'])
            alt['RequiresCondition']='un-militia-identity'+(' && ('+cond+')' if cond else '')
            t[k]=prop(RequiresCondition='!un-militia-identity'+(' && ('+cond+')' if cond else ''))
            t[k+'UNMilitia']=prop(**alt)
    # UN clones inherit donor identities but cannot be assigned the role by Lua.
    # Dedicated militia uses its own unconditional role; avoid duplicate protection.
    # Explicit destination support order, using the existing support-power UI.
    # The marker has no damage, production, ownership-transfer or combat behavior.
    for aid in ('un.spy','un.cmsr'):
        generated[aid]['DetonateWeaponPower@UNMilitiaOrder']=prop(OrderName='unmilitiaorder',Icon='spyplane',Cursor='ability',
            ChargeInterval=1,StartFullyCharged='true',Name='Direct Local Militia',
            Description='Orders nearby neutral infantry to move to the selected destination. Does not recruit or change diplomacy.',
            Weapon='UN.MilitiaOrder',AirburstAltitude='0c0',ActivationDelay=1,AllowMultiple='false',Sequence='stand',
            CameraActor='un.militia.order',CameraRemoveDelay=-1,DisplayBeacon='false',
            Prerequisites='player.un',PauseOnCondition='being-warped',SelectTargetSpeechNotification='SelectTarget',
            SelectTargetTextNotification='Select destination.')
    weapons['UN.MilitiaOrder']=OrderedDict(ValidTargets=['Ground, Water'],Projectile=['InstantHit'],
        **{'Warhead@Dummy':['Dummy']})
    generated['un.militia.order']=OrderedDict(Inherits=['^InvisibleDummy'],Immobile=prop(OccupiesSpace='false'),Health=prop(HP=1),ClassicFacingBodyOrientation=prop(QuantizedFacings=1),HitShape=prop(),
        KillsSelf=prop(Delay=75,RemoveInstead='true'))
    def v(base,aid,req,**kw):return clone(base,'un.'+aid,req,drone=True,**kw)
    v('HARV','harvester',['un.lightfactory','un.refinery'],remove=['GrantConditionOnPrerequisite@OREPUPGRADE','PeriodicExplosion@WARPOUT','TransformOnCondition','RejectsOrders@Transforming'],tweaks={'WithDockingAnimationCA':prop(RefineryTypes='un.refinery'),'SpawnActorOnDeath':prop(RequiresCondition='!being-warped')})
    v('GTNK','gtnk',['un.lightfactory'],queue='VehicleSQ, VehicleMQ')
    v('APC','apc',['un.lightfactory'],remove=['Armament','AttackFrontal','WithMuzzleOverlay','AttackMove']+[k for k in resolve('APC') if k.startswith('AutoTarget') or any(x in ' '.join(resolve('APC')[k]) for x in ('stance-attackanything','assault-move'))],tweaks={'TooltipExtras':prop(Strengths='Unarmed transport',Weaknesses='No weapons')})
    v('GDRN','guardian',['un.lightfactory'])
    v('GDRN.TOW','guardian.tow',['un.lightfactory','un.research.arc'])
    v('BTR','btr',['un.heavyfactory','un.research.soviet'])
    v('KATY','katyusha',['un.heavyfactory','un.research.soviet'])
    v('V2RL','v2',['un.heavyfactory','un.research.soviet'])
    v('RTNK','mirage',['un.heavyfactory','un.research.allied'])
    if 'HSAM.Hammerhead' in allactors:
        v('HSAM.Hammerhead','hovermlrs',['un.heavyfactory','un.research.gdi'])
    else:
        r=resolve('HSAM')
        v('HSAM','hovermlrs',['un.heavyfactory','un.research.gdi'],
           remove=[k for k in r if k.startswith(('Armament@PRIMARY','Armament@SECONDARY')) or k in ('GrantConditionOnPrerequisite@HSONIC','GrantConditionOnPrerequisite@PERCUS','GrantConditionOnPrerequisite@HAILST')],
           tweaks={'Armament@FIXEDPRIMARY':prop(Weapon='227mmH.Hammerhead',LocalOffset='213,128,0, 213,-128,0',LocalYaw='100, -100',PauseOnCondition='reloading-secondary',ReloadingCondition='reloading-primary'),
                   'Armament@FIXEDSECONDARY':prop(Name='secondary',Weapon='227mmAA.Hammerhead',LocalOffset='213,-128,0, 213,128,0',LocalYaw='100, -100',PauseOnCondition='reloading-primary',ReloadingCondition='reloading-secondary')})
    # Battle Drone retains original grenade and point-defense hardware, no strategic selection.
    v('MTNK.Drone','battledrone',['un.heavyfactory','un.research.arc','un.research.gdi'],
      tweaks={'GrantCondition@UNPD':prop(Condition='pointdef-upgrade')})
    if 'Armament@GRENADE' not in resolve('MTNK.Drone'):
        generated['un.battledrone']['Armament@GRENADE']=prop(Name='grenade',Weapon=grenade,LocalOffset='0,0,250')
        generated['un.battledrone']['AttackTurreted']=prop(Armaments='primary, secondary, grenade')
    # Soviet 4TNK platform, remote operation without native atomic weapon export.
    v('4TNK','mammoth',['un.heavyfactory','un.research.soviet','un.research.gdi'],
      remove=['Armament@ATOMICAMMO','Targetable@DRIVERKILL','Targetable@DRIVERKILLLOWHP'],
      tweaks={'Armament@PRIMARY':prop(PauseOnCondition='empdisable || being-warped'),
        'Voiced':prop(VoiceSet='DroneVoice'),'Targetable@MindControlImmune':prop(TargetTypes='MindControlImmune'),
        'Targetable@ChaosImmune':prop(TargetTypes='ChaosImmune'),
        'Tooltip':prop(Name='UN Unmanned Mammoth Tank')})
    # Chrono chassis without chrono or German disguise; original missile and GDI grenade.
    rr=resolve('CTNK')
    v('CTNK','chronotank',['un.heavyfactory','un.research.allied'],
      remove=[k for k in rr if k.startswith(('PortableChrono','WithChronoshiftCharge','WithColoredOverlay@PreCharge','WithIdleOverlay@PreCharge','AmbientSoundCA@Prep','Mirage','WithMirage','Cloak@NORMAL','GrantConditionOnPrerequisite@GermanMirage','GrantConditionOnPrerequisite@TEMPORALFLUX','TooltipExtras@GermanMirage'))],
      tweaks={'Armament@GRENADE':prop(Name='secondary',Weapon=grenade,LocalOffset='0,0,250'),
        'WithFacingSpriteBody':prop(RequiresCondition='!being-warped'),
        'Cloak@CRATE-CLOAK':prop(RequiresCondition='crate-cloak && !(cloak-force-disabled || invisibility || driver-dead)'),
        'WithColoredSelectionBox@INVIS':prop(RequiresCondition='invisibility'),
        'GrantConditionToAttached@Cloak':prop(Condition='inherited-cloak',RequiresCondition='invisibility'),
        'TooltipExtras':prop(Attributes='No teleport or optical disguise'),
        'Buildable':prop(Prerequisites='~player.un, un.heavyfactory, un.research.allied, ~techlevel.high',BuildAtProductionType='UNHeavy',Description='Missile and grenade support tank; no teleport.'),
        'Tooltip':prop(Name='UN Chrono Tank (non-chrono)')})
    # Mobile radar, using the mobile-sensor range/target fields from host rules.
    rr=resolve('MGG'); ms=resolve('MSAR')
    radar={}
    for k in ('DetectCloaked@Deployed','ProvidesRadar','RangedGpsRadarProvider','WithDetectionCircle','ProvidesPrerequisite@radar-active'):
        if k in ms:
            f=fields(ms,k);f['RequiresCondition']='!(empdisable || being-warped)';radar[k]=prop(**f)
    radar['WithIdleOverlay@SPINNER']=prop(PauseOnCondition='empdisable || being-warped')
    radar['TooltipExtras']=prop(Attributes='Always-on mobile sensor; no Gap')
    v('MGG','mobile.radar',['un.heavyfactory','un.research.allied','un.research.gdi'],
       remove=['CreatesShroud','RenderShroudCircleCA','GrantConditionOnDeploy','Armament@PRIMARY','WithMuzzleOverlay','AttackTurreted','Turreted','AttackMove']+[k for k in rr if k.startswith('AutoTarget') or any(x in ' '.join(rr[k]) for x in ('stance-attackanything','assault-move'))],tweaks=radar)
    # Mini Drone itself does not recursively attach to itself.
    clone('MDRN','un.minidrone',['un.lightfactory','un.research.arc'])
    # X-O: remove leap and leap-only rendering; other armament/armor unchanged.
    rr=resolve('XO')
    v('XO','xo',['un.heavyfactory','un.research.gdi'],remove=[k for k in rr if k in ('TargetedLeapAbility','WithFacingSpriteBody@Jump','Contrail@Jumping','WithShadow@Jump','Targetable@Jump','DamageMultiplier@Jumping')],tweaks={'TooltipExtras':prop(Attributes='No jump capability'),'WithFacingSpriteBody':prop(RequiresCondition='!being-warped'),'Targetable@TEMPORAL':prop(RequiresCondition='!being-warped')})
    # Fixed crews: retain original IFV condition declarations, but no infantry can
    # enter these variants. Only the selected support armament remains.
    ifv=resolve('IFV')
    for aid,mode,arm in [('ifv.medical','medturr','Armament@Heal'),('ifv.repair','mechturr','Armament@Repair')]:
        remove=[k for k in ifv if (k.startswith('Armament@') and k!=arm) or k.startswith(('Tooltip@','TooltipExtras@')) or k in ('GrantConditionOnPrerequisite@APB','GrantConditionOnPrerequisite@CRYO','GrantConditionOnPrerequisite@TibCore')]
        # Keep the original sequence/overlay and support behavior, but no combat passenger can activate.
        t=v('IFV',aid,['un.heavyfactory','un.research.allied'],charge=int(fields(resolve('MEDI' if mode=='medturr' else 'MECH'),'Valued')['Cost']),name='UN '+('Medical' if mode=='medturr' else 'Repair')+' IFV',
            remove=remove,tweaks={'Cargo':prop(Types='UNFixedCrewOnly'),
                'GrantCondition@UNCREW':prop(Condition=mode),
                'GrantCondition@UNFULL':prop(Condition='full'),
                'Tooltip':prop(Name='UN '+('Medical' if mode=='medturr' else 'Repair')+' IFV')+['\t\t-RequiresCondition:'],
                'Buildable':prop(Prerequisites='~player.un, un.heavyfactory, un.research.allied, ~techlevel.medium',BuildAtProductionType='UNHeavy',Description='Fixed support crew; cannot accept passengers.'),
                'TooltipExtras':prop(Attributes='Fixed support crew; cannot change configuration')+['\t\t-RequiresCondition:','\t\t-Strengths:','\t\t-Weaknesses:']})
    # Native timed deploy mechanism: inherit the MEMP's 450 tick recharge,
    # but hold the vehicle deployed for the native nanite shield lifetime.
    emp=resolve('MEMP'); shield=resolve('^NaniteShieldPower'); repair=resolve('^NaniteRepairPower')
    ns=fields(shield,'SpawnActorPowerCA@NSHIELD'); nr=fields(repair,'GrantExternalConditionPowerCA@NREPAIR')
    shield_range=ns['TargetCircleRange']; shield_duration=ns['LifeTime']
    repair_range=nr['Range']; repair_duration=nr['Duration']
    # Friendly-only condition weapon; no EMP, damage, or offensive warheads.
    weapons['UN.NaniteRepairField']=OrderedDict(Range=[repair_range],ReloadDelay=['25'],ValidTargets=['Vehicle, Ship'],Projectile=['InstantHit'],
        **{'Warhead@repair':['GrantExternalConditionCA','\t\tCondition: nrepair','\t\tDuration: '+repair_duration,'\t\tRange: '+repair_range,'\t\tValidTargets: Vehicle, Ship','\t\tValidRelationships: Ally']})
    # Repair field is independent of deployment / EMP cooldown, but normal EMP disable applies.
    t=v('MEMP','nanite.support',['un.heavyfactory','un.research.gdi'],name='UN Nanite Support Vehicle',
        remove=['PeriodicExplosion','DeployOnAttack','AmmoPool','WithAmmoPipsDecoration','ReloadAmmoPool','WithIdleOverlay@chargingpower'],
        tweaks={'GrantTimedConditionOnDeploy':prop(DeployedTicks=shield_duration),
            'Mobile':prop(PauseOnCondition='!radarenabled || being-captured || empdisable || being-warped || driver-dead || notmobile || triggered'),
            'AttackFrontal':prop(PauseOnCondition='empdisable || being-warped',Armaments='primary'),
            'Armament@PRIMARY':prop(Weapon='UN.NaniteRepairField',TargetRelationships='Ally',ForceTargetRelationships='None',Cursor='repair',OutsideRangeCursor='repair'),
            'AutoTargetPriority@DEFAULT':prop(ValidTargets='Repairable',ValidRelationships='Ally'),
            'ProximityExternalCondition@UNShield':prop(Range=shield_range,Condition='nshield',ValidRelationships='Ally',AffectsParent='true',RequiresCondition='triggered && !empdisable && !being-warped'),
            'WithRangeCircle':prop(Type='NaniteShield',Range=shield_range,Color='64a5dcbb'),
            'TooltipExtras':prop(Strengths='Friendly support',Weaknesses='No offensive EMP',Attributes='Deploys a temporary nanite shield; targets friendly vehicles for repair')})
    # Native AutoDeployer issues the real timed deploy order for AI only.
    # The original 450-tick recharge still governs the shield.
    t['GrantConditionOnBotOwner@UNSupportBot']=prop(Condition='un-support-bot',Bots='brutal, vhard, hard, normal, easy, naval')
    t['AutoDeployer@UNSupportBot']=prop(DeployTrigger='Periodically, Damage',DeployChance=100,DeployTicks=825,UndeployTicks=375,RequiresCondition='un-support-bot && radarenabled && !empdisable && !being-warped')
    # Fixed generator retains original G.A.P. radius and electricity draw;
    # expanded mode is a tentative 12 cells / double power, explicitly documented.
    gap=resolve('GAP'); gaprange=fields(gap,'CreatesShroud')['Range']
    t=b('GAP','un.nanite.generator',['un.research.allied','un.research.gdi'],name='UN Nanite Shield Generator',
        remove=['Armament','WithMuzzleOverlay','AttackTurreted','Turreted','CreatesShroud','RenderShroudCircle']+
            [k for k in gap if k.startswith('AutoTarget') or any(x in ' '.join(gap[k]) for x in ('stance-attackanything','assault-move'))],
        tweaks={'GrantConditionOnDeploy':prop(DeployedCondition='un-expanded',SkipMakeAnimation='true',RequiresCondition='!build-incomplete && !disabled && !empdisable && !being-warped'),
            'PowerMultiplier@UNExpand':prop(Modifier=200,RequiresCondition='un-expanded'),
            'ProximityExternalCondition@UNShield':prop(Range=gaprange,Condition='nshield',ValidRelationships='Ally',RequiresCondition='!un-expanded && !disabled && !empdisable && !being-warped && !build-incomplete'),
            'ProximityExternalCondition@UNExpandedShield':prop(Range='12c0',Condition='nshield',ValidRelationships='Ally',RequiresCondition='un-expanded && !disabled && !empdisable && !being-warped && !build-incomplete'),
            'WithRangeCircle@UNShield':prop(Type='NaniteShield',Color='64a5dcbb',Range=gaprange,RequiresCondition='!un-expanded'),
            'WithRangeCircle@UNExpandedShield':prop(Type='NaniteShield',Color='64a5dcbb',Range='12c0',RequiresCondition='un-expanded'),
            'TooltipExtras':prop(Attributes='Persistent allied nanite protection; deploy to expand at additional power cost')})
    # Use the existing FIX field radius, keeping landed aircraft repair intact.
    generated['un.repair']['ProximityExternalCondition@UNNanite']=prop(Condition='un-repair-near',Range=fields(resolve('FIX'),'ProximityExternalCondition@AIRCRAFTREPAIR')['Range'],ValidRelationships='Ally',RequiresCondition='!build-incomplete && !empdisable && !being-warped')
    # Keep the original GDI repair support power, alongside the local repair
    # priority aura. Only its UN prerequisite and allied target domain change.
    repair_power=dict(nr)
    repair_power.update(OrderName='unrepairfield',Prerequisites='player.un',ValidRelationships='Ally',
        ValidTargets='Vehicle, Ship, Air, AirSmall',PauseOnCondition='build-incomplete || empdisable || being-warped')
    generated['un.repair']['GrantExternalConditionPowerCA@NREPAIR']=prop(**repair_power)
    # Permanent milestones are native CA counters, not timers or repeatedly stackable grants.
    # Two simultaneously owned centers are required for the second permanent tier.
    for tag,typ,permanent,prereqs in [
        ('UNIntegration','UNIntegration','true',[(1,'un.integration.one'),(2,'un.integration.two')]),
        ('UNEinstein','UNEinstein','true',[(1,'un.einstein.trained')])]:
        generated['Player']['ProvidesPrerequisitesOnCount@'+tag]=prop(Type=typ,Factions='un',PermanentWhenReached=permanent,DummyActor='QueueUpdaterDummy')+['\t\tPrerequisites:']+[f'\t\t\t{n}: {key}' for n,key in prereqs]
    # Buildable versions of civilian technology buildings retain native physical and support traits.
    # ^Building gives them normal construction and upkeep instead of neutral-map behavior.
    # Costs have no original Valued counterpart and are provisional.
    def neutral(base,aid,req,price,name,limit=None):
        t=b(base,aid,req,name=name,limit=limit,queue='BuildingSQ, BuildingMQ')
        t['Buildable']+=['\t\tBuildPaletteOrder: 195','\t\tDescription: UN-operated civilian technology facility.','\t\tIconPalette: chrome']
        t['Buildable'][1]='\t\tPrerequisites: '+fields(t,'Buildable')['Prerequisites']+', ~techlevel.high'
        t['Valued']=prop(Cost=price)
        t['Inherits@UNConstructible']=['^Building'];t.move_to_end('Inherits@UNConstructible',last=False)
        t['OwnerLostAction']=prop(Action='Kill')
        t['Selectable']=prop(Priority=3)
        # Overwrite inherited help instead of removing it (campaign maps can remove these fields).
        t['TooltipDescription@ally']=prop(Description='UN-operated technology facility.',ValidRelationships='Ally')
        t['TooltipDescription@other']=prop(Description='UN-operated technology facility.',ValidRelationships='Neutral, Enemy')
        t['Tooltip']=prop(Name=name,ShowOwnerRow='true')
        # Remove neutral-only capture cash bonuses; preserve husks.
        for k in resolve(base):
            if k.startswith('GivesCashOnCapture') or k=='GrantDelayedCondition':
                t['-'+k]=['']
        return t
    cc=neutral('MISS','un.communication',['un.radar','un.heavyfactory'],1800,'UN Communication Center',2)
    cc['Power']=prop(Amount=100,RequiresCondition='!build-incomplete && !being-warped')
    cc['UpdatesCount@UNIntegration']=prop(Type='UNIntegration',UpdateOn='Owned',RequiresCondition='!build-incomplete')
    for source in ('allied','soviet','gdi','arc'):
        cc['ProvidesPrerequisite@UNAccess'+source]=prop(Prerequisite='un.research.'+source,RequiresCondition='!build-incomplete && !being-warped',Factions='un')
    cc['TooltipExtras']=prop(Description='Integrates authorized technology and permanently reduces production cost; maximum two.')
    # Separate research enabling alias: paid early research does not itself unlock equipment.
    e=clone('EINSTEIN','un.einstein',['un.barracks','un.radar','!un.einstein.trained','~techlevel.medium'],name='Professor Einstein',limit=1,queue='InfantrySQ, InfantryMQ',
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.barracks, un.radar, !un.einstein.trained, ~techlevel.medium',Queue='InfantrySQ, InfantryMQ',BuildAtProductionType='Soldier',BuildLimit=1,BuildPaletteOrder=201,Description='One lifetime training; unlocks advance research while alive.'),
        'Valued':prop(Cost=1000),'UpdatesCount@UNEinstein':prop(Type='UNEinstein',UpdateOn='Owned'),
        'ProvidesPrerequisite@UNEarlyResearch':prop(Prerequisite='un.research.advance',Factions='un'),
        'TooltipExtras':prop(Attributes='Unarmed researcher; can only be recruited once per match')})
    # T2 advance research can also authorize construction of the dedicated research institutes,
    # but does not turn a barracks or light factory into a heavy production facility.
    generated['un.heavyfactory']['ProvidesPrerequisite@UNResearchAccess']=prop(Prerequisite='un.research.facilityaccess')
    e['ProvidesPrerequisite@UNResearchAccess']=prop(Prerequisite='un.research.facilityaccess',Factions='un')
    for source in ('allied','soviet','gdi','arc'):
        a='un.research.'+source
        t=generated[a]
        t['Buildable'][1]=t['Buildable'][1].replace('un.heavyfactory','un.research.facilityaccess').replace('~techlevel.high','~techlevel.medium')
    # Funding station: native GDI air-delivered money, no Firestorm, radar scan, or shield power.
    ug=resolve('UPGC')
    remove=[k for k in ug if k.startswith(('GrantConditionOnBotOwner@RADAR','WithSpriteTurret','WithIdleOverlay@RADAR','WithIdleOverlay@SHIELD','DrainPrerequisitePower','UpdatesSupportPowerTimer','ExternalCondition@NSACTIVE','ExternalCondition@NSAUDIO','ProximityExternalCondition@NSHIELD-AUDIO','AmbientSound@NSHIELD-AUDIO','ProvidesPrerequisiteValidatedFaction@')) or k in ('GrantConditionOnPrerequisite@SCAN','GrantConditionOnPrerequisite@RADAR','GrantConditionOnPrerequisite@Bombard3','GrantConditionOnPrerequisite@Seek3','GrantConditionOnPrerequisite@Hold3','GrantConditionOnPrerequisite@Dropzone','GrantPrerequisiteChargeDrainPowerCA@RADAR','Turreted','AttackTurretedCharged','Armament@ROCKET','AmmoPool','ReloadAmmoPool','SupportPowerChargeBar','RejectsOrders','RejectsOrders@LOADED','GpsRadarProvider','GrantConditionOnPrerequisite','ProvidesPrerequisite@GDIORUPGC','ProvidesPrerequisite@Name')]
    funding=b('UPGC','un.funding',['un.heavyfactory','un.research.gdi'],name='UN GDI Funding Station',limit=0,remove=remove,
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.yard, un.heavyfactory, un.research.gdi, ~techlevel.high',BuildLimit=0,Description='Receives periodic GDI supplies; unlocks independent equipment improvement research.'),
        'GrantCondition@UNDrop':prop(Condition='tower-drop',RequiresCondition='!build-incomplete'),
        'ProvidesPrerequisite@UNResearch':prop(Prerequisite='un.research.advance',Factions='un',RequiresCondition='!build-incomplete'),
        'TooltipExtras':prop(Attributes='Periodic supply aircraft: $1250 per completed delivery, 1500 ticks recharge')})
    funding['ProvidesPrerequisite@UNSelf']=prop(Prerequisite='un.funding',RequiresCondition='!build-incomplete',Factions='un')
    # Three independent research series, using native GDI upgrade costs/buff strength.
    # Paid research may finish while Einstein is alive at T2; equipment buffs require a live funding station.
    buff_keys={'bombard':('FirepowerMultiplier','ReloadDelayMultiplier'),'hold':('DamageMultiplier',),'seek':('SpeedMultiplier','RangeMultiplier')}
    improvements=[]
    for series,title in [('bombard','Firepower'),('hold','Protection'),('seek','Mobility')]:
        for level in (1,2,3):
            source=series+('' if level==1 else str(level))+'.strat'
            aid='un.upgrade.'+series+str(level)
            req=['un.research.advance','un.radar','~techlevel.medium']
            if level>1:req+=['un.upgrade.'+series+str(level-1)]
            t=clone(source,aid,req,name='UN '+title+' '+str(level),limit=1,
                remove=['UpdatesCount','AnnounceOnCreation','ProvidesPrerequisite@OriginalExclusive'],
                tweaks={'Buildable':prop(Prerequisites=', '.join(['~player.un']+req),Description='Independent authorized GDI equipment research; active with a funding station.',BuildLimit=1),
                'TooltipExtras':prop(Attributes='No strategic route or support power')+['\t\t-Strengths:'],
                'WithProductionIconOverlay':prop(Prerequisites=aid)})
            improvements.append((series,level,aid))
    # Civilian logistical infrastructure is owned, never spawned as a neutral map actor.
    # OILR authorizes the native single 10% global unit reduction; not an ore unload point.
    oilr=neutral('OILR','un.oil.refinery',['un.communication'],1500,'UN Oil Refinery')
    oilr['ProvidesPrerequisite@UNOil']=prop(Prerequisite='oilr',Factions='un',RequiresCondition='!build-incomplete')
    oilr['RenderSprites']=prop(Image='un.oilr')
    oilb=neutral('OILB','un.oil.derrick',['un.communication'],1200,'UN Oil Derrick')
    oilb['RenderSprites']=prop(Image='un.oilb')
    oilb['CashTrickler']=prop(RequiresCondition='enabled && !build-incomplete')
    neutral('FCOM','un.forward.command',['un.communication'],1000,'UN Forward Command')
    hospital=neutral('HOSP','un.hospital',['un.communication'],1200,'UN Hospital')
    hospital['PeriodicProducerCA@MEDIC']=prop(Actors='un.medi, un.medi',InitialChargeDuration=-1,RequiresCondition='!is-neutral && !scrinplayer && !build-incomplete')
    machine=neutral('MACS','un.machine.shop',['un.communication'],1200,'UN Machine Shop')
    machine_source=fields(resolve('MACS'),'PeriodicProducerCA@MECHANIC')
    machine['GrantConditionOnPrerequisite@UNMachineOwner']=prop(Condition='un-machine-owner',Prerequisites='player.un')
    machine_source.update(Actors='un.mech, un.mech',InitialChargeDuration=-1,RequiresCondition='un-machine-owner && !build-incomplete')
    machine['PeriodicProducerCA@MECHANIC']=prop(**machine_source)
    # No BIO lab: would grant non-transferred toxin weapons.
    v('VULC','vulkan',['un.heavyfactory','un.research.gdi'])
    # Apply only the exact inherited GDI combat multipliers to authorized GDI platforms.
    buff=resolve('^GDIStrategyBuffs')
    for aid in ('un.guardian','un.guardian.tow','un.hovermlrs','un.battledrone','un.minidrone','un.xo','un.vulkan'):
        t=generated[aid]
        for series,level,upgrade in improvements:
            cond='un-'+series+str(level)
            t['GrantConditionOnPrerequisite@UN'+series+str(level)]=prop(Condition=cond,Prerequisites=upgrade+', un.funding')
            suffix=series.upper()+('' if level==1 else str(level))
            for key in buff_keys[series]:
                original=fields(buff,key+'@'+suffix)
                t[key+'@UN'+suffix]=prop(Modifier=original['Modifier'],RequiresCondition=cond)
    # Paid, reusable airlift. Donor planes are locally inherited, not bundled.
    # Dedicated airlift base has its own production lane, separate from normal combat aircraft.
    airbase=b('AFLD.GDI','un.airborne.base',['un.radar','un.research.gdi'],name='UN Airborne Base',
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.yard, un.radar, un.research.gdi, ~techlevel.medium',Description='Builds and services reusable transport aircraft. Purchase cargo separately.',BuildPaletteOrder=132),
        'Production@SQAIR':prop(Produces='AircraftSQ, UNTransport'),
        'Production@MQAIR':prop(Produces='AircraftMQ, UNTransport')})
    # Same actual cargo trait as original transport aircraft. GALX capacity is the user's 16 armored units.
    for base,aid,capacity,price in [('C17','un.c17',10,2000),('GALX','un.galaxy',16,3500)]:
        t=clone(base,aid,['un.airborne.base','un.research.gdi'],name='UN '+('C-17 Transport' if base=='C17' else 'Galaxy Heavy Transport'),queue='AircraftSQ, AircraftMQ',
            remove=['RejectsOrders','Interactable'],tweaks={'Buildable':prop(Prerequisites='~player.un, un.airborne.base, un.research.gdi, ~techlevel.medium',Queue='AircraftSQ, AircraftMQ',BuildAtProductionType='UNTransport',Description='Reusable transport; load separately purchased passengers, then force-fire on ground to paradrop.',IconPalette='chrometd'),
            'Valued':prop(Cost=price),'RenderSprites':prop(Image=aid),
            'Selectable':prop(Bounds='2048, 2048',Priority=8),
            'Voiced':prop(VoiceSet='CarryAllVoice'),
            'Aircraft':prop(IdleBehavior='Land',LandableTerrainTypes='Clear, Road',TakeOffOnCreation='false',TakeOffOnResupply='false',Repulsable='True',Voice='Move'),
            'Cargo':prop(Types='Infantry, Vehicle',MaxWeight=capacity,LoadedCondition='cargo',EjectOnDeath='false',UnloadTerrainTypes='Clear, Road'),
            'MassEnterableCargo':prop(),
            'WithCargoPipsDecoration':prop(Position='BottomLeft',Margin='4,3',RequiresSelection='true'),
            'Armament':prop(Weapon='DropDummy',Cursor='ability',OutsideRangeCursor='ability',TargetRelationships='None',ForceTargetRelationships='None',PauseOnCondition='dropcargo || empdisable'),
            'AmmoPool':prop(Ammo=1),
            'ReloadAmmoPool':prop(Delay=60,Count=1,ResetOnFire='true',RequiresCondition='!dropcargo'),
            'AttackAircraft':prop(FacingTolerance=20,AttackType='Strafe',StrafeRunLength=('20c0' if capacity==16 else '12c0'),OpportunityFire='false',PersistentTargeting='false',ForceFireIgnoresActors='true',RequiresCondition='cargo'),
            'GrantConditionOnAttack':prop(Condition='dropcargo',ArmamentNames='primary',RevokeDelay=capacity*2+20),
            'ParaDrop':prop(DropInterval=2,DropRange=('12c0' if capacity==16 else '7c0')),
            'ParachuteCargoOnCondition':prop(RequiresCondition='dropcargo && airborne && !empdisable',DropInterval=2,ReturnToBase='true',DropRange=('12c0' if capacity==16 else '7c0')),
            'GrantConditionOnActivity@UNReturning':prop(Activity='ReturnToBase',Condition='un-returning'),
            'Rearmable':prop(RearmActors='un.airborne.base'),
            'Repairable':prop(RepairActors='un.airborne.base, un.airfield, un.repair'),
            'RevealsShroud':prop(Range='8c0',MinRange='6c0',Type='GroundPosition',RevealGeneratedShroud='false'),
            'TooltipExtras':prop(Attributes='Aircraft is paid once; cargo must be bought and loaded again after each drop')})
    # Special forces are not a clone of unique Tanya. Native Navy SEAL with allied healing armament.
    seal=clone('SEAL','un.seal',['un.barracks','un.research.allied'],name='UN Special Forces',limit=0,
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.barracks, un.research.allied, ~techlevel.high',Queue='InfantrySQ, InfantryMQ',BuildAtProductionType='Soldier',BuildLimit=0,Description='Elite infantry with medical capability.'),
        'CaptureManager':prop(),
        'Captures@UNNeutral':capture,
        'Armament@UNHEAL':prop(Name='heal',Weapon='Heal',Cursor='heal',OutsideRangeCursor='heal',TargetRelationships='Ally',ForceTargetRelationships='None'),
        'AttackFrontal':prop(Armaments='primary, secondary, tertiary, heal'),
        'AutoTargetPriority@UNHEAL':prop(ValidTargets='Healable',ValidRelationships='Ally',Priority=2),
        'TooltipExtras':prop(Attributes='Special forces; heals allied infantry')})
    # Tanya is still unique; all special forces including her gain the same native medical weapon.
    generated['un.e7']['Armament@UNHEAL']=seal['Armament@UNHEAL']
    generated['un.e7']['AttackFrontal']=prop(Armaments='primary, secondary, heal')
    generated['un.e7']['AutoTargetPriority@UNHEAL']=seal['AutoTargetPriority@UNHEAL']
    # Explicit donations; never buy or spawn through ordinary UN manufacturing.
    clone('LTNK','un.aid.lighttank',name='UN Donated Light Tank',
        tweaks={'TooltipExtras':prop(Attributes='Donated amphibious tank; not a ship')})
    ov=resolve('OVLD')
    clone('OVLD','un.aid.overlord',name='UN Donated Overlord Tank',
        remove=['Armament@ATOMICAMMO','ProximityExternalCondition@InspirationOvld','WithRadiatingCircle','ProximityExternalCondition@CAMEDIC','ProximityExternalCondition@CAREPAIR'],
        tweaks={'Armament@PRIMARY':prop(PauseOnCondition='empdisable || being-warped'),
        'TooltipExtras':prop(Attributes='Donated tank without infantry enhancement or atomic ammunition')})
    # Foreign assistance is a truly separate donor flight; not part of the purchased reusable fleet.
    # Counts and cooldowns were not prescribed: use native infantry/tank drop cooldowns, provisional four light tanks / one Overlord.
    for tag,actor,count,cd,tech,icon in [('Light','un.aid.lighttank',4,7500,'allied','paratroopers'),('Soviet','un.aid.overlord',1,13500,'soviet','tankdrop')]:
        airbase['ParatroopersPowerCA@UNGift'+tag]=prop(OrderName='un-gift-'+tag.lower(),UnitType='c17',SquadSize=1,Icon=icon,
            ChargeInterval=cd,Name='Donated '+('Light Tanks' if tag=='Light' else 'Overlord Tank'),
            Description='Foreign donated equipment; no purchase cost. Separate donor flight.',DropItems=', '.join([actor]*count),
            Prerequisites='un.research.'+tech,PauseOnCondition='build-incomplete || empdisable || being-warped',
            Cost=0,AllowImpassableCells='false',QuantizedFacings=8,CameraActor='camera.paradrop',DisplayBeacon='true',BeaconPoster='pinficon',
            ArrowSequence='arrow',ClockSequence='clock',CircleSequence='circles',UseDirectionalTarget='true',DirectionArrowAnimation='paradirection')
    # Reuse native point-defense weapon and shield parameters.
    weapons['UN.PointLaser']=OrderedDict(Inherits=['PointLaser'],ValidTargets=['Missile'])
    weapons['UN.PointLaser.Fast']=OrderedDict(Inherits=['UN.PointLaser'],ReloadDelay=['25'])
    pd=resolve('MTNK')
    for aid in ('un.harvester','un.mammoth','un.mobile.radar','un.aa','un.vulkan','un.nanite.support','un.ifv.medical','un.ifv.repair'):
        t=generated[aid]
        if aid in ('un.harvester','un.mobile.radar'):
            t['AttackFrontal']=prop(Armaments='unpd',PauseOnCondition='empdisable || being-warped')
        if aid=='un.aa':
            t['PointDefense']=prop(Armament='builtinpd',PointDefenseTypes='Missile',ValidRelationships='Enemy',RequiresCondition='!(disabled || build-incomplete || empdisable || being-warped || gshield || gshield-charging)')
            t['Armament@BUILTINPD']=prop(Name='builtinpd',Weapon='UN.PointLaser.Fast',LocalOffset='0,0,450',ForceTargetRelationships='Enemy',PauseOnCondition='disabled || build-incomplete || empdisable || being-warped || pointlaser-charging')
        if aid!='un.aa':
            t['Armament@UNPD']=prop(Name='unpd',Weapon='UN.PointLaser.Fast' if aid=='un.vulkan' else 'UN.PointLaser',LocalOffset='0,0,250',ForceTargetRelationships='Enemy',PauseOnCondition='empdisable || being-warped || pointlaser-charging')
            t['PointDefense']=prop(Armament='unpd',PointDefenseTypes='Missile',ValidRelationships='Enemy',RequiresCondition='!gshield && !gshield-charging')
        f=fields(pd,'TimedDamageMultiplier@GSHIELD');f.pop('RequiresCondition',None)
        t['TimedDamageMultiplier@GSHIELD']=prop(**f)
        f=fields(pd,'GrantTimedConditionOnPointDefenseHit@POINTDEF');f.pop('RequiresCondition',None)
        if aid in ('un.aa','un.vulkan'):f['ScaleChargeTimeWithDamageAmount']='5'
        t['GrantTimedConditionOnPointDefenseHit@POINTDEF']=prop(**f)
        t['GrantTimedCondition@NSHIELDVISUAL']=pd['GrantTimedCondition@NSHIELDVISUAL']
        # Render the genuine point-defense shield flash, separate from nanite aura.
        t['WithIdleOverlay@NSHIELD']=prop(Sequence='idle',Image='nshield-overlay',Palette='effect',RequiresCondition='(nshield || gshieldvisual) && !(empdisable || invulnerability || invisibility)',IsDecoration='true') if aid!='un.aa' else prop(Sequence='idle',Image='nshield-overlay',Palette='effect',RequiresCondition='gshieldvisual && !empdisable && !being-warped',IsDecoration='true')
    # Buildings have the full point-defense package once GDI research exists.
    # Walls are excluded: wall segments have no powered/damageable building actor behavior.
    for i in inventory:
        aid=i['actor']; r=resolve(i['source'])
        if not aid.startswith('un.') or aid in ('un.wall','un.aa') or 'Building' not in r or 'Health' not in r:continue
        t=generated[aid]
        enable='un-building-pds && !build-incomplete && !empdisable && !being-warped'
        t['GrantConditionOnPrerequisite@UNPDS']=prop(Condition='un-building-pds',Prerequisites='un.research.gdi')
        t['Armament@UNPD']=prop(Name='unpd',Weapon='UN.PointLaser',LocalOffset='0,0,450',ForceTargetRelationships='None',PauseOnCondition='pointlaser-charging || empdisable || being-warped',RequiresCondition=enable)
        if not any(k.startswith('Attack') and k not in ('AttackMove','AttackSoundsCA') for k in r) or aid in ('un.nanite.generator','un.funding'):
            t['AttackOmni']=prop(Armaments='unpd',RequiresCondition=enable)
        t['PointDefense']=prop(Armament='unpd',PointDefenseTypes='Missile',ValidRelationships='Enemy',RequiresCondition=enable+' && !gshield && !gshield-charging')
        f=fields(pd,'TimedDamageMultiplier@GSHIELD');f['RequiresCondition']=enable
        t['TimedDamageMultiplier@GSHIELD']=prop(**f)
        f=fields(pd,'GrantTimedConditionOnPointDefenseHit@POINTDEF');f['RequiresCondition']=enable
        t['GrantTimedConditionOnPointDefenseHit@POINTDEF']=prop(**f)
        t['GrantTimedCondition@NSHIELDVISUAL']=pd['GrantTimedCondition@NSHIELDVISUAL']
        t['WithIdleOverlay@UNPDS']=prop(Sequence='idle',Image='nshield-overlay',Palette='effect',RequiresCondition='gshieldvisual && !empdisable && !being-warped',IsDecoration='true')
    clone('LST' ,'un.landingcraft',['un.shipyard.allied'],drone='AttachableTo@MINIDRONE' in resolve('LST'))
    # Confirmed legacy ground-support aircraft. No new armament or aircraft stat changes.
    clone('YAK','un.yak',['un.airfield','un.research.soviet'],name='UN Yak',tweaks={'EjectOnDeath':prop(PilotActor='un.e1'),
        'ChangesHealth@NREPAIR':resolve('^NaniteRepair')['ChangesHealth@NREPAIR'],
        'ExternalCondition@NREPAIR-AI':resolve('^NaniteRepair')['ExternalCondition@NREPAIR-AI']})
    # Keep the landing craft's MCV presence logic for the new actor ID.
    generated['un.landingcraft']['Cargo']=['','\t\tPassengerConditions:','\t\t\tun.mcv: contains-mcv']

    # 0.5 aircraft: donor platforms, independent UN armament.
    weapons['UN.AirEMP']=OrderedDict([
        ('Range',['13c0']),('MinRange',['1c0']),('ReloadDelay',['40']),('Burst',['2']),('BurstDelays',['2']),
        ('ValidTargets',['Air, AirSmall']),('Report',['missile6.aud']),
        ('Projectile',['MissileCA','\t\tImage: Dragon','\t\tSpeed: 570','\t\tRangeLimit: 20c0','\t\tLockOnProbability: 100','\t\tHorizontalRateOfTurn: 100','\t\tAllowSnapping: true','\t\tPointDefenseType: Missile']),
        ('Warhead@EMP',['GrantExternalConditionCA','\t\tRange: 0c768','\t\tDuration: 40','\t\tCondition: empdisable','\t\tValidTargets: Air, AirSmall','\t\tInvalidTargets: EmpImmune','\t\tValidRelationships: Enemy']),
        ('Warhead@Fx',['CreateEffect','\t\tExplosions: idle','\t\tImage: sparks_overlay','\t\tExplosionPalette: tseffect-ignore-lighting-alpha75','\t\tImpactSounds: expnew16.aud'])])
    clone('YF23','un.interceptor',['un.airfield','un.research.gdi'],name='UN EMP Interceptor',charge=800,
        tweaks={'Armament':prop(Weapon='UN.AirEMP'),'Buildable':prop(Description='Beyond visual range EMP rockets; no original dogfight missiles.',Prerequisites='~player.un, un.airfield, un.research.gdi, ~techlevel.high'),'TooltipExtras':prop(Strengths='Disables susceptible enemy aircraft',Weaknesses='No ground attack; EMP-immune targets unaffected')})
    aw=resolve('A10')
    remove=[k for k in aw if k.startswith(('Armament','AutoTarget','AmmoPool','WithAmmoPips','ReloadAmmoPool','TransformOnCondition','GrantCondition@Upgrade','ReturnsToBaseOnAmmo','MissileSpawnerMaster','AttackAircraft','GrantConditionOnDamage@AWACS','Rearmable','SpawnActorOnDeath@Empty','GrantConditionOnPrerequisite@Sidewinders','GrantConditionOnPrerequisite@Avenger','WithDecoration@UpgradeOverlay')) or k=='AttackMove']
    # AutoTarget condition consumers are removed together.
    remove += [k for k in aw if k not in ('AutoTarget',) and any(x in ' '.join(aw[k]) for x in ('stance-attackanything','assault-move','resupplied-for-upgrade','awacs-hit'))]
    clone('A10','un.awacs',['un.airfield','un.research.gdi'],name='UN Warthog AWACS',charge=500,remove=remove,
        tweaks={'SpawnActorOnDeath':prop(RequiresCondition='airborne && !empdisable && !being-warped'),'SpawnActorOnDeath@EMP':prop(RequiresCondition='airborne && empdisable && !being-warped'),
        'RevealsShroud':prop(Range='24c0',MinRange='16c0'),'RevealsShroud@GAPGEN':prop(Range='16c0'),'RangedGpsRadarProvider@AWACS':prop(Range='48c0',TargetTypes='Vehicle, Air, Structure, Ship',RequiresCondition='airborne && !empdisable && !being-warped'),
        'DetectCloaked@MSAR':prop(Range='20c0',DetectionTypes='Cloak, AirCloak',RequiresCondition='airborne && !empdisable && !being-warped'),
        'ProvidesRadar@AWACS':prop(RequiresCondition='airborne && !empdisable && !being-warped'),
        'ProximityExternalCondition@MSAR':prop(Condition='bino',Range='24c0',EnableSound='dsaping1.aud',AffectsParent='False',RequiresCondition='airborne && !empdisable && !being-warped'),
        'WithDetectionCircle':prop(Range='48c0',TrailCount=3,RequiresCondition='airborne && !empdisable && !being-warped'),
        'Buildable':prop(Prerequisites='~player.un, un.airfield, un.research.gdi, ~techlevel.medium',Description='Unarmed airborne early warning and radar aircraft.'),
        'TooltipExtras':prop(Strengths='48-cell radar; 20-cell stealth detection; 24-cell vision support',Weaknesses='Unarmed')})
    # Native cluster footprint, one immediately exploding mine projectile per selected cell.
    donor_weapons=parse(weapon_text)
    mine=OrderedDict(donor_weapons['MineSpawner'])
    mine.pop('Warhead@1Spa',None)
    mine.pop('Warhead@1Dam',None)
    mine.pop('Warhead@3Eff',None)
    for key,value in donor_weapons['ATMine'].items():
        mine[key]=value.copy()
    damage=fields(mine,'Warhead@1Dam')
    damage['ValidTargets']='Ground, Water, Underwater, Structure'
    mine['Warhead@1Dam']=['SpreadDamage']+prop(**damage)[1:]
    weapons['UN.Aurora.InstantMine']=mine
    # Exactly one mine per ring cell: independent single-cell native warheads.
    ring='__xxx__ _x___x_ x_____x x_____x x_____x _x___x_ __xxx__'
    ringcells=[i for i,c in enumerate(ring.replace(' ','')) if c=='x']
    payload=OrderedDict(Projectile=['InstantHit'])
    for i,cell in enumerate(ringcells):
        mask=['_']*49; mask[cell]='x'
        footprint=' '.join(''.join(mask[j:j+7]) for j in range(0,49,7))
        payload['Warhead@Mine'+str(i+1)]=['FireClusterCA','\t\tWeapon: UN.Aurora.InstantMine','\t\tRandomClusterCount: 1','\t\tDimensions: 7,7','\t\tFootprint: '+footprint,'\t\tValidTargets: Ground, Water, Air, Structure']
    weapons['UN.Aurora.Ring']=payload
    weapons['UN.Aurora.ScatterPayload']=OrderedDict(Projectile=['InstantHit'],
        **{'Warhead@Scatter':['FireClusterCA','\t\tWeapon: UN.Aurora.Ring','\t\tRandomClusterCount: 1','\t\tDimensions: 3,3','\t\tFootprint: xxx xxx xxx','\t\tValidTargets: Ground, Water, Air, Structure']})
    for tag,burst,tracking,payload_name in [('Accurate',1,'true','UN.Aurora.Ring'),('Scattered',3,'false','UN.Aurora.ScatterPayload')]:
        missile='un.aurora.missile.'+tag.lower()
        weapons['UN.Aurora.'+tag]=OrderedDict(Range=['14c0'],MinRange=['4c0'],ReloadDelay=['120'],Burst=[str(burst)],BurstDelays=['3'],
            ValidTargets=['Ground, Water, Structure'],Projectile=['InstantHit'])
        generated[missile]=OrderedDict(Inherits=['TH'],RenderSprites=prop(Image='th'),Tooltip=prop(Name='UN Aurora Cruise Payload'),
            CruiseMissile=prop(Speed=345,MaxAltitude='5c0',TrackTarget=tracking),
            SpawnedExplodes=prop(Weapon=payload_name,EmptyWeapon='VisualExplodeHusk'),
            FireWarheadsOnDeath=prop(Weapon='VisualExplodeHusk'))
    clone('AURO','un.aurora',['un.airfield','un.research.gdi'],name='UN Aurora Bomber',charge=1200,
        tweaks={'Armament':prop(Weapon='UN.Aurora.Accurate'),'Armament@Scatter':prop(Name='scatter',Weapon='UN.Aurora.Scattered',LocalOffset='2,0,-43',PauseOnCondition='!ammo-scatter || blinded'),
            'AttackAircraft':prop(Armaments='primary, scatter'),
            'AmmoPool':prop(Ammo=1,Armaments='primary'),
            'AmmoPool@Scatter':prop(Name='scatter',Ammo=3,Armaments='scatter',AmmoCondition='ammo-scatter',ReloadDelay=180),
            'ReturnsToBaseOnAmmoDepleted':prop(ArmamentNames='primary, scatter',AmmoPools='primary, scatter'),
            'MissileSpawnerMaster@Track':prop(Actors='un.aurora.missile.accurate',ArmamentNames='primary',RespawnTicks=50,SpawnOffset='0,0,-128',RequiresCondition='airborne && !empdisable && !being-warped'),
            'MissileSpawnerMaster@Scatter':prop(Actors=', '.join(['un.aurora.missile.scattered']*3),ArmamentNames='scatter',RespawnTicks=50,SpawnOffset='0,0,-128',RequiresCondition='airborne && !empdisable && !being-warped'),
            'Buildable':prop(Prerequisites='~player.un, un.airfield, un.research.gdi, ~techlevel.high',Description='One tracking and three non-tracking interceptable cruise payloads; each disperses 16 immediate mines.'),
            'TooltipExtras':prop(Strengths='Area bombing',Weaknesses='No air attack; expensive',Attributes='One tracking and three scatter payloads')})
    # Recon drone uses original UAV model/baseline; make selectable and buildable.
    clone('UAV','un.recon.drone',['un.airfield','un.research.gdi'],name='UN Recon Drone',remove=['RejectsOrders','Interactable','AttackBomber','AttackMove','Guard'],
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.airfield, un.research.gdi, ~techlevel.medium',Queue='AircraftSQ, AircraftMQ',BuildAtProductionType='Plane',IconPalette='chrometd',Description='Unarmed aerial reconnaissance.'),
          'Valued':prop(Cost=900),'RenderSprites':prop(Image='un.recon.drone'),'Selectable':prop(Bounds='1024, 1024'),'Voiced':prop(VoiceSet='GenericVoice'),
          'Aircraft':prop(IdleBehavior='Land',LandableTerrainTypes='Clear, Road',Repulsable='true')})
    # Eagle afterburner unchanged for armed aircraft; unarmed aircraft use movement order.
    eagle=resolve('AURO')
    for aid in ('un.yak','un.interceptor','un.aurora','un.awacs','un.recon.drone','un.c17','un.galaxy'):
        t=generated[aid]
        if aid not in ('un.awacs','un.recon.drone','un.c17','un.galaxy'):
            for key in ('GrantConditionOnOrders@AFTERBURNER','SpeedMultiplier@AFTERBURNER','DamageMultiplier@AFTERBURNER','GrantConditionOnAttack@AFTERBURNERFINAL','SpeedMultiplier@AFTERBURNERFINAL'):
                t[key]=eagle[key]
        else:
            t['GrantConditionOnOrders@AFTERBURNER']=prop(Condition='afterburner',OrderNames='Move',RequiresActorTarget='false',ActiveSound='cjetband.aud')
            t['SpeedMultiplier@AFTERBURNER']=eagle['SpeedMultiplier@AFTERBURNER']
        t['ChangesHealth@NREPAIR']=resolve('^NaniteRepair')['ChangesHealth@NREPAIR']
        t['ExternalCondition@NREPAIR-AI']=resolve('^NaniteRepair')['ExternalCondition@NREPAIR-AI']
        if aid in ('un.interceptor','un.aurora','un.awacs'):t['EjectOnDeath']=prop(PilotActor='un.e1')

    # 0.6 naval: all equipment self-built after corresponding shipyard and research.
    # 0.8.5: user-defined seven-system battleship. All variants inherit local donor
    # weapons; do not edit shared donor actors or weapons.
    weapons['UN.NavalTOW']=OrderedDict(Inherits=['TOW'],Range=['9c0'],ReloadDelay=['60'],Burst=['2'],BurstDelays=['6'],
        ValidTargets=['Vehicle, Structure, Ship'],InvalidTargets=['Underwater, Submarine'],
        **{'Warhead@1Dam':['SpreadDamage','\t\tValidTargets: Vehicle, Structure, Ship','\t\tInvalidTargets: Underwater, Submarine']})
    weapons['UN.NavalHammerhead']=OrderedDict(Inherits=['227mm.Hammerhead'],Range=['9c0'],
        **{'Warhead@UNReveal':['RevealShroud','\t\tRadius: 3c0','\t\tDuration: 100','\t\tValidTargets: Ground, Water, Ship, Structure, Trees']})
    # RC4: the native MissileCA projectile cannot carry an actor vision trait.
    # Separate trigger and actual payload; only the airborne recon actor detonates.
    weapons['UN.NavalHammerheadLaunch']=OrderedDict(Range=['9c0'],MinRange=['3c0'],ReloadDelay=['130'],Burst=['2'],BurstDelays=['12'],
        Report=['hammerheadmissile1.aud, hammerheadmissile2.aud'],ValidTargets=['Ground, Water'],Projectile=['InstantHit'])
    generated['un.naval.hammerhead.missile']=OrderedDict(Inherits=['CA.ReconMissile'],RenderSprites=prop(Image='th'),
        Tooltip=prop(Name='UN Hammerhead Recon Payload'),
        CruiseMissile=prop(Speed=250,MaxAltitude='5c0',TrackTarget='true',MaxTargetMovement='10c0'),
        RevealsShroud=prop(Range='3c0',Type='GroundPosition',RequiresCondition='airborne',RevealGeneratedShroud='False'),
        SpawnedExplodes=prop(Weapon='UN.NavalHammerhead',EmptyWeapon='VisualExplodeHusk'),
        FireWarheadsOnDeath=prop(Weapon='VisualExplodeHusk'),
        DamageMultiplier=prop(Modifier=0),**{'-Targetable':['']})
    weapons['UN.NavalKatyusha']=OrderedDict(Inherits=['KatyushaRockets'])
    # Extended range is provisional (original HonestJohn 12 cells).
    weapons['UN.NavalHonestJohn']=OrderedDict(Inherits=['HonestJohn'],Range=['16c0'],ValidTargets=['Ground, Water, Ship, Structure, Trees'],InvalidTargets=['Underwater'])
    weapons['UN.NavalAA']=OrderedDict(Inherits=['StingerAA'])
    weapons['UN.NavalWidowAA']=OrderedDict(Inherits=['CA.WidowAA'],
        **{'Warhead@UNEMP':['GrantExternalConditionCA','\t\tRange: 0c768','\t\tDuration: 40','\t\tCondition: empdisable',
            '\t\tValidTargets: Air, AirSmall','\t\tInvalidTargets: EmpImmune','\t\tValidRelationships: Enemy']})
    # Original Hornet only attacks Underwater. Preserve this separate target domain.
    weapons['UN.NavalASW']=OrderedDict(Inherits=['CA.HornetASW'],Range=['12c0'],
        Projectile=['MissileCA','\t\tRangeLimit: 16c0'])
    sonar=prop(DetectionTypes='Underwater',Range='8c0',RequiresCondition='!empdisable && !being-warped')
    for base,aid,req,charge in [('CA','un.battleship',['un.shipyard.allied','un.research.allied','un.research.soviet','un.research.gdi'],4500),
        ('DD2','un.frigate',['un.shipyard.gdi','un.research.gdi','un.research.soviet'],2200),
        ('CV','un.carrier',['un.shipyard.gdi','un.research.gdi','un.research.soviet'],3500)]:
        t=clone(base,aid,req,name={'CA':'UN Heavy Missile Battleship','DD2':'UN Frigate','CV':'UN Drone Carrier'}[base],charge=charge,drone=True,
            remove=['Armament@PRIMARY','Armament@SECONDARY','WithMuzzleOverlay','WithSpriteTurret@PRIMARY','WithSpriteTurret@SECONDARY'] if base=='CA' else [],
            tweaks={'DetectCloaked':sonar})
        if base=='CA':
            t['DetectCloaked']=prop(DetectionTypes='Underwater',Range='13c0',RequiresCondition='!empdisable && !being-warped')
            # Each armament has its own native reload/burst. The original turreted
            # attack activity selects compatible armaments for its current target.
            naval_arms=[('TOW','UN.NavalTOW','primary'),('HAMMER','UN.NavalHammerheadLaunch','secondary'),
                ('KATY','UN.NavalKatyusha','primary'),('HONEST','UN.NavalHonestJohn','secondary'),
                ('AA','UN.NavalAA','primary'),('WIDOW','UN.NavalWidowAA','secondary'),('ASW','UN.NavalASW','secondary')]
            for tag,w,turret in naval_arms:
                t['Armament@'+tag]=prop(Name=tag.lower(),Weapon=w,Turret=turret,LocalOffset='0,0,128',PauseOnCondition='under-bridge')
            t['AttackTurreted']=prop(Armaments=', '.join(tag.lower() for tag,_,_ in naval_arms))
            t['MissileSpawnerMaster@UNHammerhead']=prop(Actors='un.naval.hammerhead.missile, un.naval.hammerhead.missile',
                ArmamentNames='hammer',Turret='secondary',RespawnTicks=100,SpawnOffset='0,0,128',
                RequiresCondition='!empdisable && !being-warped',PauseOnCondition='under-bridge')

            t['DetectCloaked']=prop(DetectionTypes='Underwater',Range='13c0',RequiresCondition='!empdisable && !being-warped')
            # Mobile sensor radar, not global shroud revelation.
            for k in ('ProvidesRadar','RangedGpsRadarProvider','DetectCloaked@SENSORARRAY','WithDetectionCircle','ProximityExternalCondition@Bino','ExternalCondition@JAMMED','ProvidesPrerequisite@radar-active'):
                t[k]=resolve('DD2')[k]
            # Unlike the donor DD2 radar, recognize surface ships too; underwater detection stays sonar-only.
            t['RangedGpsRadarProvider']=prop(Range='24c0',TargetTypes='Vehicle, Air, Structure, Ship',RequiresCondition='!(empdisable || being-warped)')
            t['ProximityExternalCondition@UNNavalRepair']=prop(Condition='nrepair',Range=repair_range,ValidRelationships='Ally',
                AffectsParent='true',RequiresCondition='!empdisable && !being-warped')
            t['WithRangeCircle@UNNavalRepair']=prop(Type='UNNavalRepair',Range=repair_range,Color='64a5dcbb')
            t['TooltipExtras']=prop(Strengths='Seven missile systems; persistent allied nanite repair and long-range sonar',Weaknesses='Slow, expensive; anti-air and anti-submarine have specific target types')
            t['Buildable']+=['\t\tDescription: Seven missile systems; radar, sonar, nanite field and point defence.']
        elif base=='CV':
            t['CarrierMaster']=prop(Actors='un.hornet, un.hornet, un.hornet')
        elif base=='DD2':
            # Replace, do not duplicate, the donor's old research-gated point defence gun.
            t['-Armament@SECONDARY']=['']
            t['AttackTurreted']=prop(Armaments='primary, tertiary, aa')
        t['Armament@UNPD']=prop(Name='unpd',Weapon='UN.PointLaser',LocalOffset='0,0,250',ForceTargetRelationships='Enemy',PauseOnCondition='empdisable || being-warped || pointlaser-charging')
        if base in ('CA','DD2'):t['Armament@UNPD']+=['\t\tTurret: secondary']
        t['PointDefense']=prop(Armament='unpd',PointDefenseTypes='Missile',ValidRelationships='Enemy',RequiresCondition='!gshield && !gshield-charging')
        for k in ('TimedDamageMultiplier@GSHIELD','GrantTimedConditionOnPointDefenseHit@POINTDEF'):
            f=fields(pd,k);f.pop('RequiresCondition',None);t[k]=prop(**f)
        t['GrantTimedCondition@NSHIELDVISUAL']=pd['GrantTimedCondition@NSHIELDVISUAL']
        t['WithIdleOverlay@NSHIELD']=prop(Sequence='idle',Image='nshield-overlay',Palette='effect',RequiresCondition='gshieldvisual && !empdisable && !being-warped',IsDecoration='true')
    clone('HORN','un.hornet',name='UN Carrier Hornet',tweaks={'Rearmable':prop(RearmActors='un.carrier'),
        'RevealsShroud':prop(Range='8c0',MinRange='3c0',Type='GroundPosition',RevealGeneratedShroud='False'),
        'DetectCloaked':prop(DetectionTypes='Cloak, AirCloak',Range='8c0'),
        'DetectCloaked@UNSonar':prop(DetectionTypes='Underwater',Range='13c0',RequiresCondition='!empdisable'),
        'Armament@AA':prop(Weapon='CA.HornetAA'),
        'Armament@ASW':prop(Weapon='UN.NavalASW'),
        'ChangesHealth@NREPAIR':resolve('^NaniteRepair')['ChangesHealth@NREPAIR'],'ExternalCondition@NREPAIR-AI':resolve('^NaniteRepair')['ExternalCondition@NREPAIR-AI']})
    # Ship repair orders must recognize UN's own separately named shipyards.
    for aid in ('un.battleship','un.frigate','un.carrier','un.landingcraft'):
        generated[aid]['RepairableNear']=prop(RepairActors='un.shipyard.allied, un.shipyard.gdi, un.shipyard.soviet')
    # 0.7 shelter: manual entrance as a safe partial implementation; no nuclear power.
    shelter=b('MSLO','un.shelter',['un.research.soviet'],name='UN Civilian Shelter',limit=0,
        remove=['SupportPowerChargeBar','WithSupportPowerActivationAnimation','InfiltrateForSupportPowerReset','Targetable@INFILTRATION'],
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.yard, un.research.soviet, ~techlevel.high',BuildLimit=0,Description='Unarmed shelter. Infantry can enter manually.'),
        'Cargo':prop(Types='Infantry',MaxWeight=16,EjectOnDeath='true'),'MassEnterableCargo':prop(),'WithCargoPipsDecoration':prop(Position='BottomLeft',Margin='4,3',RequiresSelection='true'),
        'TooltipExtras':prop(Attributes='Shelter only; no nuclear weapon')})
    # RC3: narrowly scoped strategic interception. The original EMP launcher
    # is retained as a hull, but all offensive power/armament paths are removed.
    sword=b('PATR','un.shortsword',['un.research.gdi'],name='UN Short Sword',limit=0,
        remove=['SupportPowerChargeBar','WithIdleAnimation','AttackTurretedCharged','Armament','AmmoPool','ReloadAmmoPool','RejectsOrders','RejectsOrders@LOADED','InfiltrateForSupportPowerReset','Targetable@INFILTRATION','RenderRangeCircle'],
        tweaks={'Buildable':prop(Prerequisites='~player.un, un.yard, un.research.gdi, ~techlevel.high',BuildLimit=0,Description='Automatic defence against Black Sky, loaded Helios bomber and active Rift actors. No offensive EMP power.'),
            'TooltipExtras':prop(Attributes='Strategic missile interception; requires power'),
            'Targetable@UNShortSwordReady':prop(TargetTypes='UNShortSwordReady',RequiresCondition='!build-incomplete && !disabled && !empdisable && !being-warped'),
            'WithRangeCircle@UNShortSword':prop(Range='24c0',Color='C12900')})
    # One independent native projectile per committed target. The facility has
    # no weapon cooldown or ammo pool; the proxy is not selectable/buildable.
    # Original launcher sprite swaps to its empty sequence on dispatch.
    sword['ExternalCondition@UNLaunch']=prop(Condition='un-shortsword-launching')
    sword['WithIdleAnimation@UNLaunch']=prop(Sequences='empty',Interval=0,RequiresCondition='un-shortsword-launching')
    sword['Buildable']=prop(Prerequisites='~player.un, un.yard, un.research.gdi, ~techlevel.high',BuildLimit=0,Description='Unlimited automatic interception of released hostile strategic payloads within 24 cells. Requires power.')
    weapons['UN.ShortSwordEMP']=OrderedDict(Range=['32c0'],ReloadDelay=['1000'],ValidTargets=['UNStrategicReserved'],Report=['icbm1.aud'],
        Projectile=['MissileCA','\t\tSpeed: 12000','\t\tRangeLimit: 40c0','\t\tLockOnProbability: 100','\t\tAllowSnapping: true','\t\tHorizontalRateOfTurn: 100','\t\tVerticalRateOfTurn: 100','\t\tBlockable: false','\t\tJammable: false','\t\tCloseEnough: 0c512'])
    generated['un.shortsword.interceptor']=OrderedDict(Inherits=['^InvisibleDummy'],Immobile=prop(OccupiesSpace='false'),Health=prop(HP=1),HitShape=prop(),ClassicFacingBodyOrientation=prop(QuantizedFacings=1),
        AttackOmni=prop(Armaments='strategic'),**{'Armament@UNStrategic':prop(Name='strategic',Weapon='UN.ShortSwordEMP',TargetRelationships='Enemy',ForceTargetRelationships='Enemy'),
        'GrantConditionOnAttack@UNFired':prop(Condition='un-shortsword-fired',ArmamentNames='strategic',RevokeDelay=30),
        'Targetable@UNFired':prop(TargetTypes='UNShortSwordFired',RequiresCondition='un-shortsword-fired'),
        'KillsSelf':prop(Delay=12,RemoveInstead='true')})
    # Separate short vertical launch visual, using only the local original EMP
    # sprite. Its brief VTOL ascent never participates in the interception.
    generated['un.shortsword.launchvisual']=OrderedDict(Interactable=prop(),ScriptTriggers=prop(),
        Aircraft=prop(VTOL='true',CanHover='true',CanForceLand='false',Repulsable='false',TakeOffOnCreation='true',CruiseAltitude='5c0',AltitudeVelocity='0c512',Speed=1,InitialFacing=0),
        ClassicFacingBodyOrientation=prop(QuantizedFacings=32),RenderSprites=prop(Image='empmissile',PlayerPalette='playertd'),
        WithFacingSpriteBody=prop(),HiddenUnderFog=prop(Type='GroundPosition'),Health=prop(HP=1),HitShape=prop(),
        KillsSelf=prop(Delay=12,RemoveInstead='true'))
    # Only already-released entities. A bomber still holding its payload is
    # deliberately not a target; its released bomb is handled by the gate.
    for strategic in ('BSKY','cryostorm.init'):
        t=generated.setdefault(strategic,OrderedDict())
        t['Targetable@UNStrategic']=prop(TargetTypes='UNStrategicPayload',RequiresCondition='!un-strategic-reserved')
        t['Targetable@UNReserved']=prop(TargetTypes='UNStrategicReserved',RequiresCondition='un-strategic-reserved')
        t['ExternalCondition@UNReserved']=prop(Condition='un-strategic-reserved')
        t['ExternalCondition@UNStrategic']=prop(Condition='un-strategic-intercepted')
        t['KillsSelf@UNStrategic']=prop(RemoveInstead='true',RequiresCondition='un-strategic-intercepted')
        t['KillsSelf@UNReservedFallback']=prop(Delay=6,RemoveInstead='true',RequiresCondition='un-strategic-reserved')
        if strategic=='BSKY':
            t['FireWarheadsOnDeath']=prop(RequiresCondition='!un-strategic-reserved')
        else:
            t['SpawnActorOnDeath']=prop(RequiresCondition='!un-strategic-reserved')
            t['PeriodicExplosion']=prop(RequiresCondition='!un-strategic-reserved')
    from un_strategic import integrate as strategic_gates
    strategic_gates(generated,weapons,donor_weapon_defs,prop)
    # Active and fading cryostorms inherit the initializer: do not count the
    # same released payload twice or carry the reservation conditions over.
    for spent in ('cryostorm',):
        fade=generated.setdefault(spent,OrderedDict())
        for trait in ('Targetable@UNStrategic','Targetable@UNReserved','ExternalCondition@UNReserved','ExternalCondition@UNStrategic','KillsSelf@UNStrategic','KillsSelf@UNReservedFallback'):
            fade['-'+trait]=['']
        fade['SpawnActorOnDeath']=['','\t\t-RequiresCondition:']
        fade['PeriodicExplosion']=['','\t\t-RequiresCondition:']
    shelter['Targetable@UNShelterReady']=prop(TargetTypes='UNShelterReady',RequiresCondition='!build-incomplete && !disabled && !empdisable && !being-warped')
    shelter['Cargo']=prop(Types='Infantry',MaxWeight=16,EjectOnDeath='true',LoadingCondition='un-shelter-loading')
    # Original silo active animation on the cargo loading event. Native animation
    # timing and opening/closing behaviour still need a match with local sprites.
    shelter['WithIdleAnimation@UNHatch']=prop(Sequences='active',Interval=0,RequiresCondition='un-shelter-loading && !build-incomplete')
    # Separate physical shipyard production lanes; owning a GDI port does not permit
    # producing a battleship in it even when an allied port exists.
    for port,lane in [('allied','UNAlliedNaval'),('gdi','UNGdiNaval'),('soviet','UNSovietNaval')]:
        for suffix,queue in [('SQNAV','ShipSQ'),('MQNAV','ShipMQ')]:
            generated['un.shipyard.'+port]['Production@'+suffix]=prop(Produces=queue+', '+lane)
    for aid,lane in [('un.battleship','UNAlliedNaval'),('un.landingcraft','UNAlliedNaval'),('un.frigate','UNGdiNaval'),('un.carrier','UNGdiNaval')]:
        generated[aid]['Buildable']+=['\t\tBuildAtProductionType: '+lane]
    generated['un.battleship']['AutoTargetPriority@DEFAULT']=prop(ValidTargets='Vehicle, Infantry, Ship, Water, Underwater, Air, AirSmall, Defense',InvalidTargets='NoAutoTarget')
    # Shelter has same PDS package as other buildings; no nuclear weapon.
    for k in ('GrantConditionOnPrerequisite@UNPDS','Armament@UNPD','AttackOmni','PointDefense','TimedDamageMultiplier@GSHIELD','GrantTimedConditionOnPointDefenseHit@POINTDEF','GrantTimedCondition@NSHIELDVISUAL','WithIdleOverlay@UNPDS'):
        shelter[k]=generated['un.funding'][k]
    # Extend native GDI funding research to the newly authorized GDI aircraft and ships.
    for aid in ('un.interceptor','un.aurora','un.awacs','un.frigate','un.carrier','un.hornet','un.recon.drone','un.c17','un.galaxy'):
        t=generated[aid]
        for series,level,upgrade in improvements:
            cond='un-'+series+str(level)
            t['GrantConditionOnPrerequisite@UN'+series+str(level)]=prop(Condition=cond,Prerequisites=upgrade+', un.funding')
            suffix=series.upper()+('' if level==1 else str(level))
            for key in buff_keys[series]:
                original=fields(buff,key+'@'+suffix)
                t[key+'@UN'+suffix]=prop(Modifier=original['Modifier'],RequiresCondition=cond)
    # Include all previously-authorized infantry with original experience behavior; multiplier is independent of donor strategy.
    for i in inventory:
        aid=i['actor'];r=resolve(i['source'])
        if ('WithInfantryBody' in r or 'WithInfantryBody' in generated[aid]) and 'GainsExperience' in r and 'Buildable' in generated[aid]:
            generated[aid]['GainsExperienceMultiplier@UNVeteran']=prop(Modifier=200)

    # The higher factory covers light and heavy production; hide new lower-tier factories
    # once a completed higher one exists. Existing factories keep their production.
    for aid in ('un.forwardfactory','un.airstrip'):
        t=generated[aid]; t['Buildable']=[x.replace('~player.un,','~player.un, ~!un.heavyfactory,') if 'Prerequisites:' in x else x for x in t['Buildable']]
        t['TooltipExtras']=prop(Attributes='Light production remains available in existing facilities. Heavy factory covers this production lane.')
    # Native Repairable and Rearmable use explicit actor IDs, not faction aliases.
    # Translate those to the equivalent UN factories/airfields/depots for every clone.
    aliases={'fix':'un.repair','rep':'un.repair','srep':'un.repair','afld':'un.airfield','afld.gdi':'un.airfield',
             'hpad':'un.helipad','hpad.td':'un.helipad','syrd':'un.shipyard.allied','syrd.gdi':'un.shipyard.gdi','spen':'un.shipyard.soviet'}
    for i in inventory:
        t=generated[i['actor']]; r=resolve(i['source'])
        for k,fld in [('Repairable','RepairActors'),('Rearmable','RearmActors')]:
            original=fields(r,k).get(fld,'')
            if original and '-'+k not in t:
                mapped=list(dict.fromkeys(aliases[a.strip()] for a in original.split(',') if a.strip() in aliases))
                if mapped:t[k]=prop(**{fld:', '.join(mapped)})
    generated['un.aurora']['Rearmable']=prop(RearmActors='un.airfield',AmmoPools='primary, scatter')
    generated['un.aurora']['GrantConditionOnOrders@AFTERBURNER']=prop(**dict(fields(generated['un.aurora'],'GrantConditionOnOrders@AFTERBURNER'),RequiresCondition='ammo || ammo-scatter'))
    generated['un.aurora']['GrantConditionOnAttack@AFTERBURNERFINAL']=prop(**dict(fields(generated['un.aurora'],'GrantConditionOnAttack@AFTERBURNERFINAL'),ArmamentNames='primary, scatter'))
    # Native Vulkan cargo capacity is FIVE infantry, not ten.
    # Buy a full ground vehicle (including its Mini Drone and all five passengers), load onto reusable aircraft.
    # Neither crew nor vehicle is free; refilling a plane requires purchasing/loading new payload.
    payloads=[
        ('engineer','Engineer Vulcan',['un.e6']*4+['un.seal'],['un.research.allied','~techlevel.high']),
        ('rocket','Rocket Vulcan',['un.e3']*5,[]),
        ('mixed','Rifle-Rocket-Medic Vulcan',['un.e1']*2+['un.e3']*2+['un.medi'],[]),
        ('platoon','Independent Infantry Vulcan',['un.e1','un.e3','un.e2','un.medi','un.e6'],[]),
        ('elite','Elite Special Forces Vulcan',['un.seal']*5,['un.research.allied','~techlevel.high'])]
    def price(aid):
        t=generated[aid]
        if 'Valued' in t:return int(fields(t,'Valued')['Cost'])
        item=next(i for i in inventory if i['actor']==aid)
        return int(fields(resolve(item['source']),'Valued')['Cost'])
    for suffix,name,crew,extra in payloads:
        aid='un.vulkan.'+suffix
        req=['~player.un','un.heavyfactory','un.research.gdi','un.airborne.base','~techlevel.medium']+extra
        # Parent already supplies full point defence, Mini Drone and native 5-seat transport.
        total=price('un.vulkan')+sum(price(x) for x in crew)
        generated[aid]=OrderedDict(Inherits=['un.vulkan'],RenderSprites=prop(Image='vulc'),
            Buildable=prop(Prerequisites=', '.join(req),Queue='VehicleSQ, VehicleMQ',BuildAtProductionType='UNHeavy',Description='Fully loaded paid airlift payload; load into a reusable transport.',BuildPaletteOrder=142),
            Cargo=prop(InitialUnits=', '.join(crew),MaxWeight=5),
            Valued=prop(Cost=total),
            Tooltip=prop(Name='UN '+name),
            TooltipExtras=prop(Attributes='Five paid passengers, Mini Drone, full point defence'),
            Selectable=prop(Class='un.vulkan'),
            **{'-Encyclopedia':['']})
        inventory.append({'actor':aid,'source':'VULC','prerequisites':req,'mini_drone':True,'added_cost':225+sum(price(x) for x in crew),'payload':crew,'total_cost':total})
    # Paid batches: native GTNK.squad purchase -> native ProduceActorPowerCA stock ->
    # select an existing aircraft -> dispatch token -> Lua loads already-paid actual cargo.
    # ParatroopersPowerCA spawns planes (engine trait docs); retain it exclusively for gifts.
    # Add a separate non-queue production lane only on suitable aircraft.
    airbase['Production@SQAIR']=prop(Produces='AircraftSQ, UNTransport, UNBatchOrder')
    airbase['Production@MQAIR']=prop(Produces='AircraftMQ, UNTransport, UNBatchOrder')
    active_base='!build-incomplete && !empdisable && !being-warped'
    airbase['ProximityExternalCondition@UNLoading']=prop(Condition='un-loading-near',Range='10c0',ValidRelationships='Ally',RequiresCondition=active_base)
    airbase['Targetable@UNLoadingBase']=prop(TargetTypes='UNLoadingBase',RequiresCondition=active_base)
    for aid in ('un.c17','un.galaxy'):
        t=generated[aid]
        t['ExternalCondition@UNLoading']=prop(Condition='un-loading-near')
        ready='un-loading-near && !airborne && !cargo && !empdisable && !dropcargo && !un-returning'
        t['Targetable@UNBatchReady']=prop(TargetTypes='UNBatchReady',RequiresCondition=ready)
        t['Targetable@UNBotFlightReady']=prop(TargetTypes='UNBotFlightReady',RequiresCondition='!empdisable && !dropcargo && !un-returning')
        # Original Lua Paradrop removes its plane after the drop. The reusable
        # native CA cargo activity is also used by AI via the same dropcargo condition.
        t['ExternalCondition@UNBotDrop']=prop(Condition='dropcargo')
        t['Targetable@UNBotAirborne']=prop(TargetTypes='UNBotAirborne',RequiresCondition='airborne && !empdisable && !dropcargo && !un-returning')
        lane='UNBatchVulcan, UNBatchHeavy' if aid=='un.galaxy' else 'UNBatchVulcan'
        t['Production@UNBatchLoad']=prop(Produces=lane,RequiresCondition=ready)
        t['Exit@UNBatchLoad']=prop(ExitCell='0,0',ProductionTypes=lane)
        t['TooltipExtras']=prop(Attributes='Reusable aircraft; paid batch support order loads this aircraft when landed and empty near an airborne base.')
    # One click buys a full armored batch, or one individually fully manned Vulcan.
    layouts=[
        ('grizzly','Grizzly armor',[ 'un.gtnk']*16),
        ('battle','Battle Drone armor',['un.battledrone']*16),
        ('chrono','Chrono armor',['un.chronotank']*16),
        ('support','Mixed support armor',['un.mobile.radar']*2+['un.nanite.support']*4+['un.vulkan']*4+['un.ifv.medical']*2+['un.ifv.repair']*2+['un.chronotank']*2),
    ]+[(suffix,name,['un.vulkan.'+suffix]) for suffix,name,crew,extra in payloads]
    lua_spec={}
    for tag,name,cargo in layouts:
        order='un.airlift.order.'+tag
        stock='un.airlift.stock.'+tag
        dispatch='un.airlift.dispatch.'+tag
        heavy=len(cargo)>10
        lane='UNBatchHeavy' if heavy else 'UNBatchVulcan'
        # Explicit prerequisites of all vehicles bought, not merely the airbase.
        req=['~player.un','un.airborne.base','un.research.gdi','~techlevel.medium']
        for unit in dict.fromkeys(cargo):
            source=next(x['source'] for x in inventory if x['actor']==unit)
            passenger=fields(resolve(source),'Passenger')
            if passenger.get('CargoType')!='Vehicle' or int(passenger.get('Weight','1'))!=1:
                raise ValueError('Batch cargo must have native Vehicle weight one: '+unit)
            for r in fields(generated[unit],'Buildable')['Prerequisites'].split(','):
                r=r.strip()
                if r not in req:req.append(r)
        total=sum(price(unit) for unit in cargo)
        # Native paid order and multiple independently stored one-shot support powers.
        t=clone('GTNK.squad',order,req,name='Paid airlift: '+name,queue='AircraftSQ, AircraftMQ',
            tweaks={'Buildable':prop(Queue='AircraftSQ, AircraftMQ',BuildAtProductionType='UNBatchOrder',Prerequisites=', '.join(req),BuildPaletteOrder=210+len(lua_spec),Description='Pay for '+str(len(cargo))+' vehicles; store a one-shot cargo loading order. Requires own landed empty aircraft.',IconPalette='chrome'),
                'Valued':prop(Cost=total),'ProduceActorPowerCA':prop(Actors=stock,Type='UNBatchOrder',OrderName='un-buy-'+tag,OneShot='true',AutoFire='true',AllowMultiple='true',StartFullyCharged='true'),
                'TooltipExtras':prop(Attributes='Cargo only; no transport aircraft included'),
                '-ProductionTimeMultiplier':['']})
        inventory[-1].update(payload=cargo,total_cost=total,stock=stock,dispatch=dispatch)
        generated[stock]=OrderedDict(Inherits=['^InvisibleDummy'],Buildable=prop(Queue='PowerProxy'),Tooltip=prop(Name='Paid cargo: '+name),
            ProduceActorPowerCA=prop(Actors=dispatch,Type=lane,OrderName='un-load-'+tag,Icon='airdropicon',Name='Load: '+name,
            Description='Select a landed empty '+('Galaxy' if heavy else 'UN transport')+' near your airborne base. Aircraft is reused.',OneShot='true',AllowMultiple='true',SelectProducer='true',AutoFire='false',StartFullyCharged='true',Cost=0,SupportPowerPaletteOrder=70))
        generated[dispatch]=OrderedDict(Inherits=['^InvisibleDummy'],Buildable=prop(Queue='PowerProxy'),Tooltip=prop(Name='UN airlift dispatch '+tag))
        # Native bot queue fallback for engines whose Lua queue wrapper cached a disabled SQ queue.
        # Hidden request prerequisite is only granted to a bot by its deterministic logistics scheduler.
        ai_order='un.airlift.ai.order.'+tag
        ai_request='un.airlift.ai.request.'+tag
        generated[ai_order]=OrderedDict(Inherits=[order],Buildable=prop(Prerequisites=', '.join(req+['~'+ai_request]),BuildLimit=1))
        generated[ai_request]=OrderedDict(Inherits=['^InvisibleDummy'],ProvidesPrerequisite=prop(Prerequisite=ai_request))
        lua_spec[dispatch]={'stock':stock,'order':order,'aiOrder':ai_order,'aiRequest':ai_request,'cost':total,'heavy':heavy,'payload':cargo,'requirements':[r.lstrip('~') for r in req]}
    # Preserve committed unit cost and standard staged industrial discounts.
    # First stage applies to Grizzly cargo as it applies to ordinary Grizzly manufacture.
    # All nine batch orders receive stage two through the inventory loop.
    # Repair-site priority: a damaged grounded plane requests service from nearby depots.
    generated['un.repair']['ExternalCondition@UNAirDemand']=prop(Condition='un-depot-air-demand')
    generated['un.repair']['ProximityExternalCondition@UNAirBusy']=prop(Condition='un-depot-air-busy',Range='10c0',ValidRelationships='Ally',RequiresCondition='un-depot-air-demand && !build-incomplete && !empdisable && !being-warped')
    # Persistent repair eligibility; clear at full health.
    for item in inventory:
        aid=item['actor']; t=generated[aid]; r=resolve(item['source'])
        aircraft='Aircraft' in r or 'Aircraft' in t
        vehicle='Mobile' in r and 'WithInfantryBody' not in r and 'Repairable' in r
        if not (aircraft or vehicle) or aid.startswith('un.vulkan.'): continue
        if 'GrantConditionOnDamageState@DAMAGED' not in r:
            t['GrantConditionOnDamageState@UNDamaged']=prop(Condition='damaged',ValidDamageStates='Light, Medium, Heavy, Critical')
        if aircraft and not fields(r,'Aircraft').get('AirborneCondition'):
            f=fields(t,'Aircraft'); f['AirborneCondition']='airborne'; t['Aircraft']=prop(**f)
        t['ExternalCondition@UNRepairNear']=prop(Condition='un-repair-near')
        if aircraft:
            t['ProximityExternalCondition@UNAirDemand']=prop(Condition='un-depot-air-demand',Range='10c0',ValidRelationships='Ally',RequiresCondition='un-repair-near && damaged && !airborne')
        else:
            t['ExternalCondition@UNAirBusy']=prop(Condition='un-depot-air-busy')
        entry='un-repair-near && !airborne' if aircraft else 'un-repair-near && !un-depot-air-busy' 
        t['GrantCondition@UNRepairLatch']=prop(Condition='un-repair-latched',RequiresCondition='damaged && (un-repair-latched || ('+entry+'))')
        f=fields(resolve('^NaniteRepair'),'ChangesHealth@NREPAIR')
        f['RequiresCondition']='un-repair-latched && !nrepair' if 'ChangesHealth@NREPAIR' in r or 'ChangesHealth@NREPAIR' in t else 'un-repair-latched'
        if not aircraft:f['RequiresCondition']+=' && !un-depot-air-busy'
        t['ChangesHealth@UNDepotRepair']=prop(**f)
        t['WithIdleOverlay@UNDepotRepair']=prop(Image='nrepair-overlay',Sequence='idle',Palette='effect',RequiresCondition='un-repair-latched && damaged',IsDecoration='True')
    # Same native OILR integration strength (90% multiplier) for each milestone.
    # Stage 1: explicit straightforward technology transfers; Stage 2: all buildable UN catalog.
    integration_rate=fields(resolve('^OilRefCostReduction'),'ProductionCostMultiplier@OilRef')['Multiplier']
    cooperation={'un.airlift.order.grizzly','un.power','un.barracks','un.silo','un.radar','un.repair','un.helipad','un.airfield','un.gtnk','un.apc','un.guardian','un.guardian.tow','un.btr','un.katyusha','un.v2','un.mirage','un.hovermlrs','un.xo','un.vulkan','un.yak','un.landingcraft','un.guard','un.aa','un.advancedguard','un.wall','un.harvester','un.minidrone','un.e1','un.e2','un.e3','un.medi','un.mech','un.e6','un.dog','un.spy','un.cmsr'}
    for item in inventory:
        aid=item['actor'];t=generated[aid]
        if 'Buildable' not in t:continue
        if aid in cooperation:t['ProductionCostMultiplier@UNIntegration1']=prop(Multiplier=integration_rate,Prerequisites='un.integration.one')
        t['ProductionCostMultiplier@UNIntegration2']=prop(Multiplier=integration_rate,Prerequisites='un.integration.two')
    # Lua is attached to the existing CA global skirmish automation script, retaining its behavior.
    def lua(v):
        if isinstance(v,bool):return 'true' if v else 'false'
        if isinstance(v,(str,int,float)):return json.dumps(v)
        if isinstance(v,list):return '{'+','.join(lua(x) for x in v)+'}'
        return '{'+','.join('['+lua(k)+']='+lua(x) for k,x in v.items())+'}'
    script=mod/'scripts'/'ca-automation.lua'
    with script.open('a') as f:f.write('\n'+P(__file__).with_name('un_shelter.lua').read_text()+'\n')
    # Short Sword uses native targeting and impact conditions. Gate scheduler only releases unopposed payloads.
    with script.open('a') as f:f.write('\n'+P(__file__).with_name('un_strategic.lua').read_text()+'\n')
    runtime=P(__file__).with_name('un_airlift.lua')
    with script.open('a') as f:f.write('\n\n-- UN airlift (skirmish only)\nlocal UNBatchOrders = '+lua(lua_spec)+'\n'+runtime.read_text()+'\n')
    with script.open('a') as f:f.write('\n'+P(__file__).with_name('un_bot_airlift.lua').read_text()+'\n')
    with script.open('a') as f:f.write('\n'+P(__file__).with_name('un_bot_support.lua').read_text()+'\n')
    with script.open('a') as f:f.write('\n'+P(__file__).with_name('un_militia.lua').read_text()+'\n')
    # Add icons using locally available existing sequences, without packaging artwork.
    (mod/'sequences'/'un.yaml').write_text('un.oilr:\n\tInherits: oilr\n\ticon:\n\t\tFilename: procicon.shp\nun.oilb:\n\tInherits: oilb\n\ticon:\n\t\tFilename: procicon.shp\nun.c17:\n\tInherits: c17\n\ticon:\n\t\tFilename: orcacaicnh.shp\nun.galaxy:\n\tInherits: galx\n\ticon:\n\t\tFilename: orcacaicnh.shp\n')
    with (mod/'sequences'/'un.yaml').open('a') as f:f.write('un.recon.drone:\n\tInherits: uav\n\ticon:\n\t\tFilename: orcacaicnh.shp\n')
    # Ensure the explicitly buildable Mini Drone is produced via the light-factory lane.
    generated['un.minidrone']['Buildable']+=['\t\tBuildAtProductionType: UNLight']
    # Do not publish incomplete offensive aircraft/ships or unconverted heavy tanks as final.
    # Verify all generated actor IDs are unique and source definitions available.
    if 'un.yaml' in [p.name for p in rules.glob('*.yaml')]:raise ValueError('Already patched')
    from un_ai import integrate_ai
    integrate_ai(rules/'ai.yaml',inventory)
    (rules/'un.yaml').write_text(''.join(emit(a,t) for a,t in generated.items()))
    man=mod/'mod.content.yaml'; m=man.read_text(); anchor='\tca|rules/encyclopedia.yaml'
    if m.count(anchor)!=1:raise ValueError('Manifest anchor missing')
    man.write_text(m.replace(anchor,anchor+'\n\tca|rules/un.yaml').replace('\tca|sequences/upgrades.yaml','\tca|sequences/upgrades.yaml\n\tca|sequences/un.yaml').replace('\tca|weapons/other.yaml','\tca|weapons/other.yaml\n\tca|weapons/un.yaml'))
    (mod/'weapons'/'un.yaml').write_text(''.join(emit(a,t) for a,t in weapons.items()))
    f=mod/'fluent/un-peace.ftl'; f.write_text('faction-un-peace =\n    .name = United Nations\n    .description = Independent UN peacekeeping forces; restricted technology transfers.\n')
    man=mod/'mod.yaml'; m=man.read_text(); anchor='\tca|fluent/rules.ftl'
    if m.count(anchor)!=1:raise ValueError('Fluent anchor missing')
    # Preview is a skirmish-only game. Do not load campaign maps with campaign-specific actor overrides.
    m=m.replace('\tca|missions/main-campaign: System\n','').replace('\tca|missions/coop-campaign: System\n','')
    man.write_text(m.replace(anchor,anchor+'\n\tca|fluent/un-peace.ftl'))
    (mod/'missions.yaml').write_text('# UN skirmish preview: campaigns remain available in the untouched original installation.\n')
    chrome=mod/'chrome.yaml'
    c=chrome.read_text()
    # Reuse existing host flag rectangle if available; no artwork is redistributed.
    flag=re.search(r'(?m)^\t\tunf: (.*)$',c)
    if flag:c=c[:flag.end()]+'\n\t\tun: '+flag[1]+c[flag.end():]
    else:
        flag=re.search(r'(?m)^\t\tRandom: (.*)$',c) or re.search(r'(?m)^\t\trandom: (.*)$',c)
        if flag:c=c[:flag.end()]+'\n\t\tun: '+flag[1]+c[flag.end():]
    # Faction-themed native UI collections are selected by faction ID at runtime.
    # Reuse every GDI collection (including hover/pressed/disabled variants) via aliases.
    ui_keys=re.findall(r'^([^\s:#]+-gdi(?:-[^\s:#]+)?):\s*$',c,re.M)
    if 'player-ui-bits-gdi' not in ui_keys:raise ValueError('GDI chrome aliases missing')
    c+='\n# UN faction UI (local original CA chrome assets)\n'
    for old in ui_keys:
        new=re.sub(r'-gdi(?=-|$)','-un',old,count=1)
        c+=f'{new}:\n\tInherits: {old}\n'
    chrome.write_text(c)
    # This original special map contains three obsolete engine fields. Preserve
    # the upstream source archive and remove only the unsupported override keys.
    tournament=mod/'maps'/'ca-composition-tournament'/'rules.yaml'
    if tournament.exists():
        source=tournament.read_text()
        for key in ('SquadValueRandomBonus','SquadSize','SquadSizeRandomBonus'):
            source=re.sub(r'^\t\t'+key+r':[^\n]*\n','',source,flags=re.M)
        tournament.write_text(source)
    # Only conquest maps are within the supported scope. Preserve all other
    # originals in an unmounted generated directory rather than deleting them.
    import zipfile
    retained=mod/'maps-excluded'
    for map_path in sorted((mod/'maps').iterdir()):
        if map_path.is_dir() and (map_path/'map.yaml').exists():map_yaml=(map_path/'map.yaml').read_text()
        elif map_path.suffix=='.oramap':
            with zipfile.ZipFile(map_path) as arc:map_yaml=arc.read('map.yaml').decode()
        else:continue
        categories=re.search(r'^Categories: (.*)$',map_yaml,re.M)
        cat=categories[1] if categories else ''
        if any(x in cat for x in ('Minigame','Co-op Mission','Testing')):
            retained.mkdir(exist_ok=True)
            shutil.move(str(map_path),str(retained/map_path.name))
    return inventory

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=P,help='extracted CA mod folder (contains mod.yaml)');p.add_argument('destination',type=P,help='NEW output directory');args=p.parse_args()
    src=args.source.resolve();dst=args.destination.resolve()
    if dst.exists() or src==dst or src in dst.parents or not (src/'mod.yaml').is_file():p.error('Need valid source and new separate output directory')
    # fail atomically: staging directory next to destination
    tmp=dst.with_name(dst.name+'.un-staging')
    if tmp.exists():p.error('Staging already exists')
    try:
        shutil.copytree(src,tmp)
        inventory=generate(tmp)
        (tmp/'UN-implementation.json').write_text(json.dumps(inventory,indent=2))
        tmp.rename(dst)
        print(f'Created {dst}; {len(inventory)} UN actor definitions. Original untouched.')
    except Exception:
        if tmp.exists():shutil.rmtree(tmp)
        raise
if __name__=='__main__':main()
