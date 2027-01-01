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
