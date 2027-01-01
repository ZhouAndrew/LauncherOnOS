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
