-- UN paid airlift dispatch. Append to the copied CA skirmish logistics script.
-- UNBatchOrders is generated from precisely the same list as the purchase cost.
-- Native ProduceActorPowerCA selects a real aircraft and produces a dispatch token.
local function unAirliftAlive(a)
    return a and a.IsInWorld and not a.IsDead
end

local function unAirliftReady(p, plane, spec)
    if not unAirliftAlive(plane) or plane.Owner ~= p or not p.HasPrerequisites({"player.un"}) then return false end
    if plane.Type ~= "un.galaxy" and (spec.heavy or plane.Type ~= "un.c17") then return false end
    if not plane.HasProperty("LoadPassenger") or not plane.HasProperty("PassengerCount") then return false end
    -- The dedicated target type requires a landed, empty, non-EMP aircraft at an active base.
    if not plane.HasProperty("HasTargetType") or not plane.HasTargetType("UNBatchReady") then return false end
    if plane.PassengerCount ~= 0 then return false end
    local bases = Map.ActorsInCircle(plane.CenterPosition, WDist.FromCells(10),
        function(a) return unAirliftAlive(a) and a.Owner == p and a.Type == "un.airborne.base"
            and a.HasProperty("HasTargetType") and a.HasTargetType("UNLoadingBase") end)
    return #bases > 0
end

-- Native Lua Actor equality is overloaded, but userdata table keys use raw
-- reference identity. Actor.ToString supplies the stable engine ActorID.
local function unAirliftKey(a)
    return string.match(tostring(a),"^Actor %([^ ]+ (%d+)") or a
end
local unAirliftConsumed = {}
local function unAirliftDispatch(plane, token, spec)
    if not unAirliftAlive(token) then return false end
    local key=unAirliftKey(token)
    if unAirliftConsumed[key] then return false end
    unAirliftConsumed[key]=token
    local p = token.Owner
    if not unAirliftReady(p, plane, spec) then
        -- One-shot order was spent but no cargo created. Restore precisely one paid ticket.
        if unAirliftAlive(token) and p.HasPrerequisites({"player.un"}) then
            Actor.Create(spec.stock, true, {Owner=p})
            Media.DisplayMessageToPlayer(p, "Aircraft unavailable. Paid airlift order returned to stock.", "UN Airlift")
        end
        if unAirliftAlive(token) then token.Destroy() end
        return false
    end

    -- All payload actors are manufactured from the already-paid order. No plane or extra credit is created.
    -- Each has checked unit weight of 1; empty plane has enough capacity for the entire order.
    for _, kind in ipairs(spec.payload) do
        local unit = Actor.Create(kind, false, {Owner=p})
        plane.LoadPassenger(unit)
    end
    token.Destroy()
    Media.DisplayMessageToPlayer(p, "Paid cargo loaded. Select the aircraft and force-fire the drop location.", "UN Airlift")
    return true
end

local unAirliftPending = {}
local unAirliftPreviousWorldLoaded = WorldLoaded
WorldLoaded = function()
    if unAirliftPreviousWorldLoaded then unAirliftPreviousWorldLoaded() end
    Trigger.OnAnyProduction(function(producer, produced, productionType)
        local spec = UNBatchOrders[produced.Type]
        local key=unAirliftKey(produced)
        if not spec or unAirliftPending[key] then return end
        unAirliftPending[key] = true
        -- Production creates the token before the frame-end actor insertion is complete.
        -- One callback per native production event; do not invoke again after the token is consumed.
        Trigger.AfterDelay(1, function()
            if unAirliftAlive(produced) then unAirliftDispatch(producer, produced, spec) end
            unAirliftPending[key] = nil
        end)
    end)
end
