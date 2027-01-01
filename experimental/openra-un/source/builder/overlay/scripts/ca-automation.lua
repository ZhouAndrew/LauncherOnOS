-- Optional deterministic map Lua automation for CA 1.08.2. No external I/O.
-- The native engine uses its ordinary repair charge and Carryall pickup activity.
local function charge(p, cost)
    if cost < 0 or p.Cash + p.Resources < cost then return false end
    local fromCash = math.min(cost, p.Cash)
    p.Cash = p.Cash - fromCash
    p.Resources = p.Resources - (cost - fromCash)
    return true
end
local function alive(a)
    return a and a.IsInWorld and not a.IsDead
end
local function has(a, prop)
    return alive(a) and a.HasProperty(prop)
end
local function near(a, actorType, radius)
    if not has(a, "CenterPosition") then return nil end
    local list = Map.ActorsInCircle(a.CenterPosition, WDist.FromCells(radius),
        function(other) return alive(other) and other.Owner == a.Owner and actorType[other.Type] == true end)
    return list[1]
end
local depots = { fix = true, rep = true, srep = true }
local fields = { afld = true, ["afld.gdi"] = true }
local eligible = { ltnk = true, mtnk = true, ["mtnk.drone"] = true,
    htnk = true, ["htnk.hover"] = true, ["htnk.ion"] = true, ["htnk.drone"] = true,
    thwk = true, msar = true, apc2 = true, vulc = true, pbul = true,
    msam = true, mlrs = true, titn = true, jugg = true, ["thwk.dronecarrier"] = true }
local liftStay, servicePending = {}, {}
local serviceStay = {}
local gdiSquad = { "n1", "n1", "n2", "n3", "n3" }
local gdiAirSquad = {"n1","n1","n1","n2","n2","n3","n3","n3"}
local alliedAirSquad = {"e1","e1","e1","e3","e3","e3","e1","e3"}
local sovietAirSquad = {"e1","e1","e1","e3","e3","e3","e1","e3"}
local caps = {apc2=5,vulc=5,tran=8,nhaw=8}
local function fill(p, a, names)
    -- Only fill known capacity transports. Infantry weights in this CA ruleset are one.
    local cap = caps[a.Type]
    if not cap or not has(a, "LoadPassenger") then return end
    local seen = {}
    for _, passenger in ipairs(a.Passengers) do
        seen[passenger.Type] = (seen[passenger.Type] or 0) + 1
    end
    local total = a.PassengerCount
    for _, name in ipairs(names) do
        if total >= cap then break end
        if (seen[name] or 0) > 0 then
            seen[name] = seen[name] - 1
        else
            local cost = Actor.Cost(name)
            if not charge(p, cost) then return end
            local infantry = Actor.Create(name, false, {Owner=p})
            a.LoadPassenger(infantry)
            total = total + 1
        end
    end
end
local function attachCandidate(a)
    return has(a, "HasTargetType") and a.HasTargetType("MiniDroneAttachable")
end
local ticks = 0
local function LogisticsTick()
    ticks = ticks + 1
    -- Engine player and actor lists are deterministic; use ipairs, never unordered pairs.
    for _, p in ipairs(Player.GetPlayers(function(x)
        return not x.IsNonCombatant
    end)) do
        local gdi = p.HasPrerequisites({"player.gdi"})
        local un = p.HasPrerequisites({"player.un"})
        local soviet = p.HasPrerequisites({"player.soviet"})
        local hold = gdi and p.HasPrerequisites({"hold3.strat"})
        local eagle = gdi and p.HasPrerequisites({"player.eagle"})
        local arc = gdi and p.HasPrerequisites({"player.arc"})
        for _, a in ipairs(p.GetActors()) do
            if alive(a) then
                if gdi and has(a, "StartBuildingRepairs") and has(a, "Health") then
                    if hold then
                        -- Native wrench is paid; do not spend money at level III.
                        a.StopBuildingRepairs(p)
                    elseif a.Health < a.MaxHealth then
                        -- This API starts rather than toggles repairs; repeat to recover manual stop.
                        a.StartBuildingRepairs(p)
                    end
                end
                if ((gdi and a.Type == "mdrn" and a.Stance == "AttackAnything") or (un and a.Type == "un.minidrone")) and a.IsIdle and has(a,"Infiltrate") then
                    local targets = Map.ActorsInCircle(a.CenterPosition, WDist.FromCells(4),
                        function(x) return x.Owner == p and attachCandidate(x) end)
                    if targets[1] then a.Infiltrate(targets[1]) end
                end
                -- One paid attempt per visit, even if the drone is destroyed.
                if serviceStay[a] and (serviceStay[a] ~= p or not near(a,depots,3)) then
                    serviceStay[a] = nil
                end
                if (eagle or arc) and not serviceStay[a] and not alive(servicePending[a])
                    and attachCandidate(a) and near(a,depots,3) and charge(p,Actor.Cost("mdrn")) then
                    local drone = Actor.Create("mdrn", true, {Owner=p, Location=a.Location})
                    serviceStay[a], servicePending[a] = p, drone
                    drone.Infiltrate(a)
                end
                if eagle and eligible[a.Type] and has(a,"IsMobile") then
                    if not near(a,fields,3) then liftStay[a] = nil
                    elseif a.IsMobile and a.IsIdle and liftStay[a] ~= p and charge(p,Actor.Cost("ocar")) then
                        local carrier = Actor.Create("ocar",true,{Owner=p, Location=a.Location})
                        liftStay[a] = p
                        carrier.PickupCarryable(a)
                    end
                end
                if caps[a.Type] and has(a,"Health") and a.Health == a.MaxHealth and
                   a.IsIdle and near(a,depots,2) then
                    if (a.Type=="apc2" or a.Type=="vulc") and (eagle or (gdi and a.Type=="vulc")) then
                        fill(p,a,gdiSquad)
                    elseif (a.Type=="tran" or a.Type=="nhaw") and
                        not (has(a,"HasTargetType") and a.HasTargetType("Air")) then
                        fill(p,a,gdi and gdiAirSquad or (soviet and sovietAirSquad or alliedAirSquad))
                    end
                end
            end
        end
    end
    for a, drone in pairs(servicePending) do if a.IsDead or drone.IsDead then servicePending[a] = nil end end
    for a in pairs(liftStay) do if a.IsDead then liftStay[a] = nil end end
    for a in pairs(serviceStay) do if a.IsDead then serviceStay[a] = nil end end
    Trigger.AfterDelay(25,LogisticsTick)
end
WorldLoaded = function()
    Trigger.AfterDelay(50,LogisticsTick)
end

-- Native RideTransport handles both neutral and owned civilians.
-- Never transfer ownership, clone civilians, or teleport across the search radius.
local unCivilianTypes={c1=true,c2=true,c3=true,c4=true,c5=true,c6=true,c7=true,c8=true,c9=true,c10=true,tecn=true}
local assignments, watched, cooldown={},{},{}
local function actorKey(a)
    return string.match(tostring(a),"^Actor %([^ ]+ (%d+)") or a
end
local function alive(a) return a and a.IsInWorld and not a.IsDead end
local function neutral(p) return p.IsNonCombatant and p.InternalName=="Neutral" end
local function eligible(a)
    return alive(a) and unCivilianTypes[a.Type] and (neutral(a.Owner) or a.Owner.HasPrerequisites({"player.un"}))
end
local function ready(s)
    return alive(s) and s.Type=="un.shelter" and s.Owner.HasPrerequisites({"player.un"})
        and s.HasProperty("PassengerCount") and s.HasProperty("HasTargetType") and s.HasTargetType("UNShelterReady")
end
local function valid(a,s)
    return eligible(a) and ready(s) and (s.Owner==a.Owner or neutral(a.Owner))
end
local function watch(s)
    local key=actorKey(s)
    if watched[key] then return end
    watched[key]=s
    Trigger.OnPassengerExited(s,function(_,a)
        local k=actorKey(a)
        assignments[k]=nil
        cooldown[k]={actor=a,n=10} -- ten 25-tick scans; allow intentional evacuation.
    end)
end
local function advance(a,entry)
    local s=entry.s
    if entry.moved or not a.IsIdle or not valid(a,s) or s.PassengerCount>=16 then return end
    if a.HasProperty("EnterTransport") then
        entry.moved=true
        -- Native scripted RideTransport bypasses UI relationship filtering,
        -- reserves capacity and removes the same actor from the world safely.
        a.EnterTransport(s)
    end
end
local function unShelterTick()
    local reserved={}
    for key,e in pairs(cooldown) do
        if e.n<=1 or e.actor.IsDead then cooldown[key]=nil else e.n=e.n-1 end
    end
    for key,s in pairs(watched) do if s.IsDead then watched[key]=nil end end
    for key,entry in pairs(assignments) do
        local a=entry.actor
        entry.ttl=entry.ttl-1
        if not valid(a,entry.s) or entry.ttl<=0 then assignments[key]=nil
        else local sk=actorKey(entry.s);reserved[sk]=(reserved[sk] or 0)+1 end
    end
    -- Stable order for actions: never issue orders in Lua table iteration order.
    for _,p in ipairs(Player.GetPlayers(function(p) return neutral(p) or p.HasPrerequisites({"player.un"}) end)) do
        for _,a in ipairs(p.GetActors()) do
            local key=actorKey(a)
            if eligible(a) and a.IsIdle and not cooldown[key] then
                local entry=assignments[key]
                if not entry then
                    local shelters=Map.ActorsInCircle(a.CenterPosition,WDist.FromCells(10),function(s)
                        return valid(a,s) and s.PassengerCount+(reserved[actorKey(s)] or 0)<16
                            and a.HasProperty("EnterTransport")
                    end)
                    local s=shelters[1]
                    if s then
                        watch(s)
                        entry={actor=a,s=s,ttl=10}
                        assignments[key]=entry
                        local sk=actorKey(s)
                        reserved[sk]=(reserved[sk] or 0)+1
                    end
                end
                if entry then advance(a,entry) end
            end
        end
    end
    Trigger.AfterDelay(25,unShelterTick)
end
local previous=WorldLoaded
WorldLoaded=function()
    if previous then previous() end
    Trigger.AfterDelay(50,unShelterTick)
end


-- Deterministic strategic dispatch. One reservation, one native invisible
-- projectile, one completion per released mother payload. No cooldown/stock.
local unGateTypes={"un.strategic.gate.atomic","un.strategic.gate.cluster","un.strategic.gate.chemical",
    "un.strategic.gate.weather","un.strategic.gate.ion","un.strategic.gate.rift","un.strategic.gate.meteor",
    "un.strategic.gate.surgical","un.strategic.gate.helios","un.strategic.gate.airatomic","un.strategic.gate.inferno",
    "un.strategic.gate.mutation","un.strategic.gate.mutationupg","un.strategic.gate.chaos","bsky","cryostorm.init"}
local function alive(a) return a and a.IsInWorld and not a.IsDead end
local function marked(a,t)
    return alive(a) and a.HasProperty("HasTargetType") and a.HasTargetType(t)
end
local function dispatch(a,s)
    -- Native condition changes immediately, also disabling the original fuse
    -- and death payload. No other facility may reserve this target.
    a.GrantCondition("un-strategic-reserved")
    if s.AcceptsCondition("un-shortsword-launching") then
        s.GrantCondition("un-shortsword-launching",12)
    end
    -- One independent unarmed projectile emitter per committed shot. It uses
    -- the native projectile engine but no damage warhead/area EMP.
    local shot=Actor.Create("un.shortsword.interceptor",true,{Owner=s.Owner,Location=s.Location})
    local launchCell=s.Location
    local visual=Actor.Create("un.shortsword.launchvisual",true,{Owner=s.Owner,Location=launchCell})
    Trigger.AfterDelay(1,function()
        if alive(visual) then visual.Move(launchCell+CVec.New(0,1),0) end
    end)
    Trigger.AfterDelay(1,function()
        if alive(shot) and alive(a) then shot.Attack(a,false,true) end
    end)
    -- Guaranteed result is independent of projectile steering, rendering,
    -- target disappearance, or later loss of power at the launcher.
    Trigger.AfterDelay(5,function()
        if marked(a,"UNStrategicReserved") then
            a.GrantCondition("un-strategic-intercepted")
        end
    end)
end
-- Prefer the nearest facility. A stable ActorID breaks equal-distance ties
-- instead of relying on spatial-query iteration order.
local function pickDefender(a, defenders)
    local best,bestDistance,bestId
    for _,s in ipairs(defenders) do
        local dx,dy=s.Location.X-a.Location.X,s.Location.Y-a.Location.Y
        local distance=dx*dx+dy*dy
        local id=tonumber(string.match(tostring(s),"^Actor %([^ ]+ (%d+)"))
        if not id then error("Short Sword: missing stable ActorID") end
        if not best or distance<bestDistance or (distance==bestDistance and id<bestId) then
            best,bestDistance,bestId=s,distance,id
        end
    end
    return best
end
local function unGateTick()
    for _,p in ipairs(Player.GetPlayers(function(p) return not p.IsNonCombatant end)) do
        for _,a in ipairs(p.GetActorsByTypes(unGateTypes)) do
            if marked(a,"UNStrategicPayload") then
                local defenders=Map.ActorsInCircle(a.CenterPosition,WDist.FromCells(24),function(s)
                    return s.Type=="un.shortsword" and marked(s,"UNShortSwordReady") and
                        s.Owner~=p and not s.Owner.IsNonCombatant and not s.Owner.IsAlliedWith(p)
                end)
                if #defenders>0 then dispatch(a,pickDefender(a,defenders))
                elseif string.sub(a.Type,1,18)=="un.strategic.gate." then a.Kill() end
            end
        end
    end
    Trigger.AfterDelay(1,unGateTick)
end
local unGatePreviousWorldLoaded=WorldLoaded
WorldLoaded=function()
    if unGatePreviousWorldLoaded then unGatePreviousWorldLoaded() end
    Trigger.AfterDelay(1,unGateTick)
end


-- Native single-use directional airlift. Register actual spawned paid planes only.
local unBatchManifest={["un.galaxy.batch.grizzly"]={["deposit"]=3500,["prices"]={["un.gtnk"]=1100},["cargo"]={"un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk"},["expected"]=4},["un.galaxy.batch.grizzly.stage1"]={["deposit"]=3500,["prices"]={["un.gtnk"]=990},["cargo"]={"un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk"},["expected"]=4},["un.galaxy.batch.grizzly.discounted"]={["deposit"]=3150,["prices"]={["un.gtnk"]=891},["cargo"]={"un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk","un.gtnk"},["expected"]=4},["un.galaxy.batch.battle"]={["deposit"]=3500,["prices"]={["un.battledrone"]=825},["cargo"]={"un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone"},["expected"]=4},["un.galaxy.batch.battle.discounted"]={["deposit"]=3150,["prices"]={["un.battledrone"]=742},["cargo"]={"un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone","un.battledrone"},["expected"]=4},["un.galaxy.batch.chrono"]={["deposit"]=3500,["prices"]={["un.chronotank"]=1725},["cargo"]={"un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank"},["expected"]=4},["un.galaxy.batch.chrono.discounted"]={["deposit"]=3150,["prices"]={["un.chronotank"]=1552},["cargo"]={"un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank","un.chronotank"},["expected"]=4},["un.galaxy.batch.lighttank"]={["deposit"]=3500,["prices"]={["un.lighttank"]=925},["cargo"]={"un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank"},["expected"]=4},["un.galaxy.batch.lighttank.stage1"]={["deposit"]=3500,["prices"]={["un.lighttank"]=832},["cargo"]={"un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank"},["expected"]=4},["un.galaxy.batch.lighttank.discounted"]={["deposit"]=3150,["prices"]={["un.lighttank"]=749},["cargo"]={"un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank","un.lighttank"},["expected"]=4},["un.galaxy.batch.support"]={["deposit"]=3500,["prices"]={["un.mobile.radar"]=1225,["un.nanite.support"]=1375,["un.vulkan"]=1025,["un.ifv.medical"]=1175,["un.ifv.repair"]=1375,["un.chronotank"]=1725},["cargo"]={"un.mobile.radar","un.mobile.radar","un.nanite.support","un.nanite.support","un.nanite.support","un.nanite.support","un.vulkan","un.vulkan","un.vulkan","un.vulkan","un.ifv.medical","un.ifv.medical","un.ifv.repair","un.ifv.repair","un.chronotank","un.chronotank"},["expected"]=4},["un.galaxy.batch.support.discounted"]={["deposit"]=3150,["prices"]={["un.mobile.radar"]=1102,["un.nanite.support"]=1237,["un.vulkan"]=922,["un.ifv.medical"]=1057,["un.ifv.repair"]=1237,["un.chronotank"]=1552},["cargo"]={"un.mobile.radar","un.mobile.radar","un.nanite.support","un.nanite.support","un.nanite.support","un.nanite.support","un.vulkan","un.vulkan","un.vulkan","un.vulkan","un.ifv.medical","un.ifv.medical","un.ifv.repair","un.ifv.repair","un.chronotank","un.chronotank"},["expected"]=4}}
local unFlightDeposit={['un.c17']=2000,['un.c17.discounted']=1800,['un.galaxy']=3500,['un.galaxy.discounted']=3150}
for kind,spec in pairs(unBatchManifest) do unFlightDeposit[kind]=spec.deposit end
local function unAirliftAlive(a) return a and a.IsInWorld and not a.IsDead end
local function unTrialKey(a) return string.match(tostring(a),"^Actor %([^ ]+ (%d+)") or tostring(a) end
local receipts, auroraHandled={},{}
local function unPassengerSnapshot(a)
    local m={}
    for _,p in ipairs(a.Passengers) do m[unTrialKey(p)]={kind=p.Type,actor=p} end
    return m
end
local function unMapCount(m) local n=0;for _,_ in pairs(m) do n=n+1 end;return n end
local function unTrialTrack(a)
    local key=unTrialKey(a)
    if receipts[key] or not a.HasProperty('PassengerCount') or not a.HasProperty('Passengers') then return end
    local spec=unBatchManifest[a.Type]
    local r={a=a,owner=a.Owner,kind=a.Type,cost=unFlightDeposit[a.Type],spec=spec,initial=unPassengerSnapshot(a),exited={},loaded=a.PassengerCount>0,empty=false,dead=false,invalid=false,settled=false}
    receipts[key]=r
    if spec then
        Trigger.OnPassengerExited(a,function(_,p) r.exited[unTrialKey(p)]=true end)
        print('UN_AIRLIFT_LOAD '..a.Type..' '..unMapCount(r.initial)..'/4')
    end
    Trigger.OnKilled(a,function() r.dead=true end)
    Trigger.OnRemovedFromWorld(a,function()
        if r.settled then return end
        r.settled=true
        local ok,count=pcall(function() return a.PassengerCount end)
        local valid,owner=pcall(function() return a.Owner end)
        local completed=r.loaded and (r.empty or (ok and count==0))
        Trigger.AfterDelay(1,function()
            if not r.dead and not r.invalid and valid and owner==r.owner and not a.IsInWorld then
                if spec then
                    -- An observed unload, or an empty cargo bay while alive, is evidence of dispatch.
                    local delivered,missing=0,0
                    for id,p in pairs(r.initial) do
                        if r.exited[id] or r.empty or (completed and unMapCount(r.initial)==unMapCount(r.exited)) then delivered=delivered+1
                        else
                            local liveOk,inWorld=pcall(function() return p.actor.IsInWorld end)
                            if liveOk and inWorld then delivered=delivered+1 else missing=missing+(spec.prices[p.kind] or 0) end
                        end
                    end
                    -- Refund absent cargo only on a surviving transport; never compensate combat losses.
                    r.owner.Cash=r.owner.Cash+r.cost+missing
                    Media.DisplayMessageToPlayer(r.owner,'Transport: '..delivered..'/'..unMapCount(r.initial)..' dispatched; refund '..(r.cost+missing),'UN Airlift')
                    print('UN_AIRLIFT_SETTLE '..r.kind..' '..delivered..'/'..unMapCount(r.initial)..' deposit='..r.cost..' cargo='..missing)
                elseif completed then
                    r.owner.Cash=r.owner.Cash+r.cost
                    Media.DisplayMessageToPlayer(r.owner,'Completed transport refund: '..r.cost,'UN Airlift')
                end
            end
            receipts[key]=nil
        end)
    end)
    return r
end
-- Native support creates a formation together. Audit complete formations observed in one tick.
local function unAuditFormation(p,kind,group)
    local spec=unBatchManifest[kind]
    if #group%4~=0 then
        print('UN_AIRLIFT_AUDIT_INCOMPLETE '..kind..' aircraft='..#group)
        Media.DisplayMessageToPlayer(p,'Warning: incomplete formation observed; check airlift log.','UN Airlift')
        return
    end
    local expected,actual={},{}
    for _,a in ipairs(spec.cargo) do expected[a]=(expected[a] or 0)+#group/4 end
    for _,r in ipairs(group) do for _,v in pairs(r.initial) do actual[v.kind]=(actual[v.kind] or 0)+1 end end
    local missing=0;local observed=0;for _,n in pairs(actual) do observed=observed+n end
    for kind,n in pairs(expected) do missing=missing+math.max(0,n-(actual[kind] or 0))*spec.prices[kind] end
    if missing>0 then
        p.Cash=p.Cash+missing
        Media.DisplayMessageToPlayer(p,'Airlift loading discrepancy: undelivered purchase refunded '..missing,'UN Airlift')
    end
    print('UN_AIRLIFT_FORMATION '..kind..' aircraft='..#group..' cargo='..observed..' loading_refund='..missing)
end
local unAnchors={["un.lighttank"]=true,["un.gtnk"]=true,["un.guardian"]=true,["un.guardian.tow"]=true,["un.mammoth"]=true,["un.chronotank"]=true,["un.battledrone"]=true,["un.btr"]=true,["un.vulkan"]=true,["un.hovermlrs"]=true}
local function unBotFront(p,base)
    for _,a in ipairs(p.GetActors()) do
        if unAirliftAlive(a) and a.Owner==p and unAnchors[a.Type] and a.HasProperty("Location") then
            local terrain=Map.TerrainType(a.Location)
            if (terrain=="Clear" or terrain=="Road") and #Map.ActorsInCircle(a.CenterPosition,WDist.FromCells(8),function(x)return x==base end)==0 then return a.Location end
        end
    end
end
local function unBotBuild(p,base,kind)
    local multi=p.HasPrerequisites({"global.multiqueuefull"}) or p.HasPrerequisites({"global.multiqueuescaled"})
    if multi then
        if not base.HasProperty("Build") or not base.HasProperty("IsProducing") or base.IsProducing(kind) then return false end
        return base.Build({kind})
    end
    if p.IsProducing(kind) then return false end
    return p.Build({kind})
end
local function unTrialTick()
    for _,p in ipairs(Player.GetPlayers(function(p)return not p.IsNonCombatant and p.HasPrerequisites({"player.un"}) end)) do
        local formations={}
        for _,a in ipairs(p.GetActors()) do
            if unAirliftAlive(a) and unFlightDeposit[a.Type] then
                local fresh=unTrialTrack(a)
                if fresh and fresh.spec then
                    local group=formations[a.Type] or {}
                    group[#group+1]=fresh; formations[a.Type]=group
                end
                local r=receipts[unTrialKey(a)]
                if r then
                    if r.owner~=a.Owner then r.invalid=true end
                    if a.PassengerCount>0 then r.loaded=true end
                    if r.loaded and a.PassengerCount==0 then r.empty=true end
                end
            elseif unAirliftAlive(a) and a.Type=="un.aurora" and a.HasProperty("HasTargetType") then
                local id=unTrialKey(a)
                if a.HasTargetType("UNAuroraReturn") then
                    if not auroraHandled[id] then
                        auroraHandled[id]=a
                        local bases=p.GetActorsByType("un.airfield")
                        if a.HasProperty("ReturnToBase") and bases[1] then a.ReturnToBase(bases[1]) end
                    end
                else auroraHandled[id]=nil end
            end
        end
        for kind,group in pairs(formations) do unAuditFormation(p,kind,group) end
    end
    for id,a in pairs(auroraHandled) do if not unAirliftAlive(a) then auroraHandled[id]=nil end end
    Trigger.AfterDelay(5,unTrialTick)
end
local unTrialPrev=WorldLoaded
WorldLoaded=function()
    if unTrialPrev then unTrialPrev() end
    Trigger.AfterDelay(5,unTrialTick)
end


-- UN support AI uses only paid native production and visible friendly anchors.
local unSupportState={}
local unSupportOrders={
    {kind="un.awacs",base="un.airfield",cost=2500,tech="techlevel.medium",air=true},
    {kind="un.recon.drone",base="un.airfield",cost=900,tech="techlevel.medium",air=true},
    {kind="un.nanite.support",base="un.heavyfactory",cost=1375,tech="techlevel.high",air=false},
    {kind="un.interceptor",base="un.airfield",tech="techlevel.high",air=true,patrolOnly=true}
}
-- Native aircraft Move takes only a cell (unlike ground Mobile.Move).
-- Select a stand-off cell toward the friendly airfield, not an enemy.
local function unSupportStandOff(front,base,dist)
    local b=base.Location
    local dx,dy=b.X-front.X,b.Y-front.Y
    local length=math.sqrt(dx*dx+dy*dy)
    if length<=dist then return b end
    local function rounded(x) return math.floor(x+0.5) end
    return CPos.New(front.X+rounded(dx*dist/length),front.Y+rounded(dy*dist/length))
end
local function unSupportMove(unit,front,base,spec)
    if not unit.IsIdle or not unit.HasProperty("Move") then return end
    if spec.kind=="un.awacs" or spec.patrolOnly then
        unit.Move(unSupportStandOff(front,base,8))
    elseif spec.air then unit.Move(front) else unit.Move(front,3) end
end
local function unSupportTick()
    for _,p in ipairs(Player.GetPlayers(function(p)
        return p.IsBot and not p.IsNonCombatant and p.HasPrerequisites({"player.un"})
    end)) do
        local key=p.InternalName or p
        local state=unSupportState[key] or {}
        unSupportState[key]=state
        for _,spec in ipairs(unSupportOrders) do
            local base,unit
            local units={}
            for _,a in ipairs(p.GetActors()) do
                if unAirliftAlive(a) and a.Owner==p then
                    if a.Type==spec.base and not base then base=a end
                    if a.Type==spec.kind then units[#units+1]=a;if not unit then unit=a end end
                end
            end
            state[spec.kind]=math.max(0,(state[spec.kind] or 0)-1)
            if base then
                local front=unBotFront(p,base)
                if front and not unit and not spec.patrolOnly and state[spec.kind]==0 and p.Cash+p.Resources>=6000+spec.cost and
                    p.HasPrerequisites({spec.base,"un.research.gdi",spec.tech}) and unBotBuild(p,base,spec.kind) then
                    state[spec.kind]=30
                elseif front and unit then
                    -- All interceptors patrol friendly positions only; never
                    -- issue an Attack order or follow an enemy aircraft.
                    if spec.patrolOnly then
                        for _,a in ipairs(units) do unSupportMove(a,front,base,spec) end
                    else unSupportMove(unit,front,base,spec) end
                end
            end
        end
    end
    Trigger.AfterDelay(150,unSupportTick)
end
local unSupportPreviousWorldLoaded=WorldLoaded
WorldLoaded=function()
    if unSupportPreviousWorldLoaded then unSupportPreviousWorldLoaded() end
    Trigger.AfterDelay(375,unSupportTick)
end


-- UN explicit militia destination orders. Neutral ownership is never changed.
local active={}
local function actorKey(a)
    return string.match(tostring(a),"^Actor %([^ ]+ (%d+)") or a
end
local kinds={e1=true,e2=true,e3=true,["un.local.militia"]=true}
local function alive(a) return a and a.IsInWorld and not a.IsDead end
local function eligible(a)
    return alive(a) and kinds[a.Type] and a.Owner.IsNonCombatant and
        (a.Owner.InternalName=="Neutral" or a.Owner.InternalName=="Militia") and
        a.HasProperty("Move") and a.HasProperty("GrantCondition")
end
local function release(a,entry)
    if not a.IsDead then
        a.RevokeCondition(entry.identity)
        a.RevokeCondition(entry.protection)
    end
    active[actorKey(a)]=nil
end
local function liaison(a,p)
    return alive(a) and a.Owner==p and (a.Type=="un.spy" or a.Type=="un.cmsr") and
        a.HasProperty("HasTargetType") and a.HasTargetType("UNLiaison")
end
local function dispatch(p,marker)
    -- Choose the closest live liaison to the ordered destination. Only neutral
    -- soldiers within that liaison's original six-cell contact radius respond.
    local best=nil
    local bestDistance=nil
    for _,s in ipairs(p.GetActorsByTypes({"un.spy","un.cmsr"})) do
        if liaison(s,p) then
            local dx=s.Location.X-marker.Location.X
            local dy=s.Location.Y-marker.Location.Y
            local d=dx*dx+dy*dy
            if not bestDistance or d<bestDistance then best=s;bestDistance=d end
        end
    end
    if not best then return end
    for _,a in ipairs(Map.ActorsInCircle(best.CenterPosition,WDist.FromCells(6),eligible)) do
        local key=actorKey(a)
        local entry=active[key]
        if not entry or entry.player==p then
            if not entry then
                entry={actor=a,player=p,owner=a.Owner,identity=a.GrantCondition("un-militia-identity"),
                    protection=a.GrantCondition("un-liaison-protected")}
                active[key]=entry
            end
            -- Grace interval allows the native activity to enter its queue.
            entry.grace=5;entry.ttl=300
            a.Move(marker.Location,1)
        end
    end
end
local function unMilitiaTick()
    for _,entry in pairs(active) do
        local a=entry.actor
        entry.ttl=entry.ttl-1
        entry.grace=entry.grace-1
        if not eligible(a) or a.Owner~=entry.owner or entry.ttl<=0 or (entry.grace<=0 and a.IsIdle) then
            release(a,entry)
        end
    end
    for _,p in ipairs(Player.GetPlayers(function(p)
        return not p.IsNonCombatant and p.HasPrerequisites({"player.un"})
    end)) do
        for _,marker in ipairs(p.GetActorsByType("un.militia.order")) do
            if alive(marker) then dispatch(p,marker);marker.Destroy() end
        end
    end
    Trigger.AfterDelay(5,unMilitiaTick)
end
local previous=WorldLoaded
WorldLoaded=function()
    if previous then previous() end
    Trigger.AfterDelay(100,unMilitiaTick)
end


-- UN independent half-price automatic building repair v1
-- Lua performs a second paid HP repair channel; the engine's manual wrench
-- remains independent. Carry forward rounding credit to avoid free fractions.
local unAutoRepairPaid={}
local function unAutoRepairTick()
    local seen={}
    for _,p in ipairs(Player.GetPlayers(function(x)
        return not x.IsNonCombatant and x.HasPrerequisites({"player.un"})
    end)) do
        for _,a in ipairs(p.GetActors()) do
            if alive(a) and a.HasProperty("StartBuildingRepairs") and a.HasProperty("Health")
               and a.HasProperty("HasTargetType") and a.HasTargetType("UNAutoRepairEligible") then
                local id=string.match(tostring(a),"^Actor %([^ ]+ (%d+)") or tostring(a)
                seen[id]=true
                if a.Health < a.MaxHealth then
                    local def=a.HasTargetType("UNAutoRepairDefense")
                    local step=math.min(def and 700 or 500,a.MaxHealth-a.Health)
                    local percent=def and 20 or 30
                    local denom=200*a.MaxHealth
                    local r=unAutoRepairPaid[id]
                    if not r or r.owner~=p or r.denom~=denom then
                        r={owner=p,denom=denom,credit=0}
                        unAutoRepairPaid[id]=r
                    end
                    local due=step*Actor.Cost(a.Type)*percent-r.credit
                    local cost=math.max(0,math.ceil(due/denom))
                    if charge(p,cost) then
                        a.Health=math.min(a.MaxHealth,a.Health+step)
                        r.credit=cost*denom-due
                        a.GrantCondition("un-auto-repair-active",25)
                    end
                end
            end
        end
    end
    for k,_ in pairs(unAutoRepairPaid) do if not seen[k] then unAutoRepairPaid[k]=nil end end
    Trigger.AfterDelay(24,unAutoRepairTick)
end
local unAutoRepairPrev=WorldLoaded
WorldLoaded=function()
    if unAutoRepairPrev then unAutoRepairPrev() end
    Trigger.AfterDelay(24,unAutoRepairTick)
end


-- UN low-rent regional tactical airlift. Two explicit target selections are
-- required: pick-up staging area, then drop area. Existing friendly carryable
-- units are loaded through the native Carryall trait; no units are cloned.
-- The aircraft is rented, so its loss never creates compensation or a second fee.
local unTacticalAirlift={}
local unTacticalMaxPassengers=8
local unTacticalRent=300
local function unTacticalDistance(a,b)
    local dx,dy=a.X-b.X,a.Y-b.Y
    return dx*dx+dy*dy
end
local function unTacticalMarker(p,kind)
    local list=p.GetActorsByType(kind)
    for _,a in ipairs(list) do if alive(a) then return a end end
end
local function unTacticalCandidates(p,location)
    local result=Map.ActorsInCircle(location,WDist.FromCells(8),function(a)
        return alive(a) and a.Owner==p and a.HasProperty("HasTargetType") and
            a.HasTargetType("Carryable") and a.Type~="un.mcv" and
            not a.HasTargetType("Air") and not a.HasTargetType("Structure")
    end)
    table.sort(result,function(a,b)
        return unTacticalDistance(a.CenterPosition,location)<unTacticalDistance(b.CenterPosition,location)
    end)
    local selected={}
    for i=1,math.min(unTacticalMaxPassengers,#result) do selected[#selected+1]=result[i] end
    return selected
end
local function unTacticalCleanup(key,state,message)
    if state and alive(state.carrier) then state.carrier.Destroy() end
    if message then Media.DisplayMessageToPlayer(state.owner,message,"UN Tactical Airlift") end
    unTacticalAirlift[key]=nil
end
local function unTacticalTick()
    for _,p in ipairs(Player.GetPlayers(function(p)
        return not p.IsNonCombatant and p.HasPrerequisites({"player.un"})
    end)) do
        local key=p.InternalName or tostring(p)
        local state=unTacticalAirlift[key]
        if not state then
            local pickup=unTacticalMarker(p,"un.tactical.airlift.pickup")
            if pickup then
                if not charge(p,unTacticalRent) then
                    pickup.Destroy()
                    Media.DisplayMessageToPlayer(p,"Tactical airlift unavailable: rent requires 300 credits.","UN Tactical Airlift")
                else
                    local carrier=Actor.Create("ocar.reinforce",true,{Owner=p,Location=pickup.Location})
                    state={owner=p,entry=pickup.Location,pickup=pickup,drop=nil,carrier=carrier,
                        candidates=unTacticalCandidates(p,pickup.CenterPosition),next=1,stage="loading",charged=true}
                    unTacticalAirlift[key]=state
                    print("UN_TACTICAL_AIRLIFT_PICKUP "..#state.candidates.." rent="..unTacticalRent)
                end
            end
        else
            local c=state.carrier
            if not alive(c) then
                -- Aircraft loss ends the order; there is no replacement charge.
                Media.DisplayMessageToPlayer(p,"Tactical airlift transport lost; no additional fee or compensation.","UN Tactical Airlift")
                unTacticalAirlift[key]=nil
            elseif state.stage=="loading" then
                if c.PassengerCount>=#state.candidates or state.next>#state.candidates then
                    state.stage="waiting-drop"
                elseif c.IsIdle and c.HasProperty("PickupCarryable") then
                    local candidate=state.candidates[state.next]
                    if alive(candidate) then c.PickupCarryable(candidate) end
                    state.next=state.next+1
                end
            elseif state.stage=="waiting-drop" then
                local drop=unTacticalMarker(p,"un.tactical.airlift.drop")
                if drop then
                    state.drop=drop.Location
                    state.stage="flying-out"
                    if c.HasProperty("Move") then c.Move(state.drop) end
                    print("UN_TACTICAL_AIRLIFT_DROP_TARGET")
                end
            elseif state.stage=="flying-out" then
                if unTacticalDistance(c.CenterPosition,state.drop)<=3*3 then
                    if c.HasProperty("UnloadPassengers") then c.UnloadPassengers() end
                    state.stage="returning"
                    if c.HasProperty("Move") then c.Move(state.entry) end
                    print("UN_TACTICAL_AIRLIFT_UNLOAD")
                end
            elseif state.stage=="returning" and unTacticalDistance(c.CenterPosition,state.entry)<=3*3 then
                -- The same pickup anchor is used for the return leg. The native
                -- reinforcement aircraft's LeaveMap behavior handles departure.
                c.GrantCondition("un-tactical-airlift-returning",50)
                c.Destroy()
                Media.DisplayMessageToPlayer(p,"Tactical airlift complete; transport returned through the pickup anchor.","UN Tactical Airlift")
                print("UN_TACTICAL_AIRLIFT_COMPLETE")
                unTacticalAirlift[key]=nil
            end
        end
    end
    Trigger.AfterDelay(5,unTacticalTick)
end
local unTacticalPreviousWorldLoaded=WorldLoaded
WorldLoaded=function()
    if unTacticalPreviousWorldLoaded then unTacticalPreviousWorldLoaded() end
    Trigger.AfterDelay(5,unTacticalTick)
end
