-- RC7: strategic actor-only defence. Do not target regular units or generic ICBM types.
-- BSKY is explicitly used by MissileStrikePower@BlackSkyStrike in the supplied rules.
local unSwordCooldown = {}
local unSwordPending = {}
local function unSwordAlive(a)
    return a and a.IsInWorld and not a.IsDead
end
local function unSwordStrategic(a)
    if a.Type == "bsky" or a.Type == "rift" then return true end
    -- Only the explicit strategic bomber while its single bomb is still loaded.
    return a.Type == "galx.helios" and a.HasProperty("AmmoCount") and a.AmmoCount() > 0
end
local function unSwordTick()
    for _,p in ipairs(Player.GetPlayers(function(p) return p.HasPrerequisites({"player.un"}) end)) do
        for _,s in ipairs(p.GetActors()) do
            if unSwordAlive(s) and s.Type == "un.shortsword" and
                s.HasProperty("HasTargetType") and s.HasTargetType("UNShortSwordReady") and
                not unSwordCooldown[s] then
                local targets=Map.ActorsInCircle(s.CenterPosition,WDist.FromCells(24),function(a)
                    return unSwordAlive(a) and unSwordStrategic(a) and not unSwordPending[a] and
                        a.Owner ~= p and not a.Owner.IsNonCombatant and not p.IsAlliedWith(a.Owner)
                end)
                local target=targets[1]
                if target then
                    unSwordPending[target]=true
                    unSwordCooldown[s]=true
                    -- Destroy (not Kill): suppress payload-on-death; Rift may already have pulsed.
                    target.Destroy()
                    Trigger.AfterDelay(100,function() unSwordCooldown[s]=nil end)
                end
            end
        end
    end
    for a in pairs(unSwordPending) do if not unSwordAlive(a) then unSwordPending[a]=nil end end
    Trigger.AfterDelay(5,unSwordTick)
end
local unSwordPreviousWorldLoaded=WorldLoaded
WorldLoaded=function()
    if unSwordPreviousWorldLoaded then unSwordPreviousWorldLoaded() end
    Trigger.AfterDelay(50,unSwordTick)
end
