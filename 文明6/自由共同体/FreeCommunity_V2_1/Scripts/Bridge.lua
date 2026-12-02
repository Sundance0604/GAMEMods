-- Read UI-only government APIs; pass plain numbers through a gameplay event.
ExposedMembers.FC21 = ExposedMembers.FC21 or {};
local function Refresh(playerID)
    if Players == nil or PlayerConfigurations == nil then return; end
    local player = Players[playerID];
    local config = PlayerConfigurations[playerID];
    if player == nil or config == nil or config:GetCivilizationTypeName() ~= "CIVILIZATION_FC21_FREE_COMMUNITY" then return; end
    local culture = player:GetCulture();
    if culture == nil then return; end
    local government = GameInfo.Governments[culture:GetCurrentGovernment()];
    if government == nil then return; end
    local tier = 0;
    if government.Tier ~= nil then
        local entry = GameInfo.GovernmentTiers[government.Tier];
        if entry ~= nil then tier = tonumber(entry.Sorting) or 0; end
    end
    local count = 0;
    for slot = 0, culture:GetNumPolicySlots() - 1 do
        local slotInfo = GameInfo.GovernmentSlots[culture:GetSlotType(slot)];
        local policy = GameInfo.Policies[culture:GetSlotPolicy(slot)];
        if slotInfo ~= nil and slotInfo.GovernmentSlotType == "SLOT_WILDCARD"
            and policy ~= nil and policy.GovernmentSlotType ~= "SLOT_MILITARY" then count = count + 1; end
    end
    ExposedMembers.FC21.Snapshots = ExposedMembers.FC21.Snapshots or {};
    ExposedMembers.FC21.Snapshots[playerID] = {tier=tier, cards=count};
    local events = ExposedMembers.FC21.GameEvents;
    if events ~= nil then events.FC21_GovernmentSnapshot.Call(playerID, tier, count); end
end
local function RefreshAll()
    if Players == nil then return; end
    for _, playerID in ipairs(PlayerManager.GetAliveIDs()) do Refresh(playerID); end
end
Events.GovernmentChanged.Add(Refresh);
Events.GovernmentPolicyChanged.Add(Refresh);
Events.GovernmentPolicyObsoleted.Add(Refresh);
Events.PlayerTurnActivated.Add(Refresh);
Events.LoadGameViewStateDone.Add(RefreshAll);
Events.CityAddedToMap.Add(Refresh);
ContextPtr:SetInitHandler(RefreshAll);
print('[FC21] UI bridge revision 28 initialized');
local function Diagnose()
    if Players == nil or GameInfo.Yields == nil then return; end
    for _,id in ipairs(PlayerManager.GetAliveIDs()) do
        local config=PlayerConfigurations[id];
        if config and config:GetCivilizationTypeName()=="CIVILIZATION_FC21_FREE_COMMUNITY" then
            for _,d in Players[id]:GetDistricts():Members() do
                local info=GameInfo.Districts[d:GetType()];
                if info then
                    local plot=Map.GetPlot(d:GetX(),d:GetY());
                    print('[FC21] NATIVE',id,info.DistrictType,d:GetX(),d:GetY(),'eligible',plot:GetProperty('FC21_ADJACENCY_NEIGHBORS'),'all districts',plot:GetProperty('FC21_ADJACENCY_ALL_DISTRICTS'),'faith',d:GetAdjacencyYield(GameInfo.Yields.YIELD_FAITH.Index),'science',d:GetAdjacencyYield(GameInfo.Yields.YIELD_SCIENCE.Index),'culture',d:GetAdjacencyYield(GameInfo.Yields.YIELD_CULTURE.Index));
                end
            end
        end
    end
    if GameEffects ~= nil then
        local matched=0;
        for _,instance in ipairs(GameEffects.GetModifiers()) do
            local definition=GameEffects.GetModifierDefinition(instance);
            if definition and string.sub(definition.Id or '',1,9)=='FC21_ADJ_' then
                local subjects=GameEffects.GetModifierSubjects(instance);
                if subjects and #subjects>0 then
                    matched=matched+#subjects;
                    local args=definition.Arguments or {};
                    print('[FC21] MOD',definition.Id,'active',GameEffects.GetModifierActive(instance),'subjects',#subjects,'amount',args.Amount,'tiles',args.TilesRequired);
                end
            end
        end
        print('[FC21] total active adjacency city-subjects',matched);
    end
end
Events.LoadGameViewStateDone.Add(Diagnose);
Events.DistrictAddedToMap.Add(Diagnose);
