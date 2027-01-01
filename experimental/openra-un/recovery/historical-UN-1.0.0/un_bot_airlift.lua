-- UN bot airlift (RC6). Use paid native queues; never use free Produce, cash
-- mutations or spawned transport aircraft. Consume only real paid stock actors.
local unBotState={}
local unBotAnchors={["un.gtnk"]=true,["un.guardian"]=true,["un.guardian.tow"]=true,
    ["un.mammoth"]=true,["un.chronotank"]=true,["un.battledrone"]=true,
    ["un.btr"]=true,["un.vulkan"]=true,["un.hovermlrs"]=true}
local unBotStock={}
-- Stable priority; no Lua pairs iteration decides which order gets paid.
local unBotOrderPriority={"grizzly","battle","chrono","support","mixed","rocket","engineer","platoon","elite"}
local function unBotCanOrder(p,spec,plane)
    return spec and (not spec.heavy or plane.Type=="un.galaxy")
        and p.Cash+p.Resources>=spec.cost+6000
        and p.HasPrerequisites(spec.requirements)
end
for _,spec in pairs(UNBatchOrders) do unBotStock[spec.stock]=spec end
local function unBotBase(a,p)
    return unAirliftAlive(a) and a.Owner==p and a.Type=="un.airborne.base"
        and a.HasProperty("HasTargetType") and a.HasTargetType("UNLoadingBase")
end
local function unBotFront(p,base)
    for _,a in ipairs(p.GetActors()) do
        if unAirliftAlive(a) and a.Owner==p and unBotAnchors[a.Type] and a.HasProperty("Location") then
            local terrain=Map.TerrainType(a.Location)
            -- Reinforce a real friendly ground formation, never use enemy
            -- omniscience or an arbitrary sea/cliff drop cell.
            if (terrain=="Clear" or terrain=="Road") and
                #Map.ActorsInCircle(a.CenterPosition,WDist.FromCells(8),function(x) return x==base end)==0 then
                return a.Location
            end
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
local function unBotClearRequest(state)
    if unAirliftAlive(state.request) then state.request.Destroy() end
    state.request=nil
end
-- Original ParadropProperties.Paradrop queues FlyOffMap + RemoveSelf.
-- Approach normally, then use precisely the same native reusable cargo
-- condition as the human force-fire weapon; the CA activity handles return.
local function unBotApproach(p,state,plane,base,front)
    state.phase="approach"
    plane.Move(front)
    local elapsed=0
    local function check()
        if state.plane~=plane or state.phase~="approach" then return end
        if not unAirliftAlive(plane) or plane.Owner~=p or plane.PassengerCount==0 then
            state.phase=nil;return
        end
        if not plane.HasTargetType("UNBotFlightReady") then
            state.phase=nil;return
        end
        local d=plane.Location
        local dx,dy=d.X-front.X,d.Y-front.Y
        local terrain=Map.TerrainType(d)
        if dx*dx+dy*dy<=9 and (terrain=="Clear" or terrain=="Road") and
            plane.HasTargetType("UNBotAirborne") then
            -- Native trait queues ParadropCargo and its own ReturnToBase.
            plane.GrantCondition("dropcargo",plane.Type=="un.galaxy" and 52 or 40)
            state.phase="drop";state.wait=4
            return
        end
        elapsed=elapsed+5
        if elapsed>=750 then
            state.phase="return";state.wait=4
            if unBotBase(base,p) then plane.ReturnToBase(base) end
            return
        end
        Trigger.AfterDelay(5,check)
    end
    Trigger.AfterDelay(5,check)
end
local function unBotStep(p,state)
    local base,plane,stock,stockSpec
    for _,a in ipairs(p.GetActors()) do
        if not base and unBotBase(a,p) then base=a end
        if not plane and unAirliftAlive(a) and a.Owner==p and (a.Type=="un.galaxy" or a.Type=="un.c17") then plane=a end
        if not stock and unAirliftAlive(a) and a.Owner==p and not unAirliftConsumed[unAirliftKey(a)] and unBotStock[a.Type] then
            stock=a;stockSpec=unBotStock[a.Type]
        end
    end
    if stock and state.request then unBotClearRequest(state) end
    -- Track the existing paid aircraft; never create a replacement for free.
    if state.plane and unAirliftAlive(state.plane) and state.plane.Owner==p then plane=state.plane end
    if state.plane~=plane then state.plane=plane;state.phase=nil;state.wait=0;if plane then state.pending=0 end end
    state.pending=math.max(0,(state.pending or 0)-1)
    state.wait=math.max(0,(state.wait or 0)-1)
    if not base then return end
    local front=unBotFront(p,base)
    if not plane then
        local kind=p.Cash+p.Resources>=9500 and "un.galaxy" or "un.c17"
        if front and state.pending==0 and p.Cash+p.Resources>=8000 and
            p.HasPrerequisites({"un.airborne.base","un.research.gdi","techlevel.medium"}) and unBotBuild(p,base,kind) then
            state.pending=60 -- 4500 ticks; native IsProducing also blocks repeats.
        end
        return
    end
    if not plane.HasProperty("PassengerCount") or not plane.HasProperty("Move") or not plane.HasProperty("GrantCondition") or not plane.HasProperty("ReturnToBase") then return end
    if not plane.HasProperty("HasTargetType") or not plane.HasTargetType("UNBotFlightReady") then return end
    if plane.PassengerCount>0 then
        if state.phase=="approach" then return end
        if plane.IsIdle and front and state.wait==0 then
            unBotApproach(p,state,plane,base,front)
        elseif plane.IsIdle and not front and state.wait==0 and state.phase=="drop" then
            plane.ReturnToBase(base);state.phase="return";state.wait=4
        end
        return
    end
    local ready=unAirliftReady(p,plane,{heavy=plane.Type=="un.galaxy"})
    if not ready then
        if plane.IsIdle and state.wait==0 then
            plane.ReturnToBase(base);state.phase="return";state.wait=4
        end
        return
    end
    state.phase=nil
    if not plane.IsIdle or not front then return end
    if stock and stockSpec and unAirliftReady(p,plane,stockSpec) then
        if unAirliftDispatch(plane,stock,stockSpec) then
            state.pending=0;state.wait=1
        end
        return
    end
    if state.pending>0 or unAirliftAlive(state.request) then return end
    -- Purchase only real, affordable orders whose full native technology
    -- requirements are currently met; never block on an unavailable Grizzly.
    for _,tag in ipairs(unBotOrderPriority) do
        local spec=UNBatchOrders["un.airlift.dispatch."..tag]
        if unBotCanOrder(p,spec,plane) then
            if unBotBuild(p,base,spec.order) then
                state.pending=60
            else
                -- Original CA Lua properties snapshot enabled queues. Native bot builder
                -- has live queue discovery; only this paid order is made available.
                state.request=Actor.Create(spec.aiRequest,true,{Owner=p})
            end
            return
        end
    end
end
local function unBotAirliftTick()
    for key,a in pairs(unAirliftConsumed) do if not unAirliftAlive(a) then unAirliftConsumed[key]=nil end end
    for _,p in ipairs(Player.GetPlayers(function(p)
        return p.IsBot and not p.IsNonCombatant and p.HasPrerequisites({"player.un"})
    end)) do
        local key=p.InternalName or p
        if not unBotState[key] then unBotState[key]={pending=0,wait=0} end
        unBotStep(p,unBotState[key])
    end
    Trigger.AfterDelay(75,unBotAirliftTick)
end
local unBotPreviousWorldLoaded=WorldLoaded
WorldLoaded=function()
    if unBotPreviousWorldLoaded then unBotPreviousWorldLoaded() end
    Trigger.AfterDelay(250,unBotAirliftTick)
end
