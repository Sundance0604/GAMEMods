-- All writes execute in gameplay context. UI sends only plain numbers.
ExposedMembers.FC21 = ExposedMembers.FC21 or {};
ExposedMembers.FC21.ReadGovernment = nil;
ExposedMembers.FC21.Refresh = nil;
ExposedMembers.FC21.GameEvents = GameEvents;
local CIVILIZATION = "CIVILIZATION_FC21_FREE_COMMUNITY";
local coreTypes = {DISTRICT_HOLY_SITE=true, DISTRICT_CAMPUS=true, DISTRICT_THEATER=true};
local function Eligible(playerID)
    local config = PlayerConfigurations and PlayerConfigurations[playerID];
    return config ~= nil and config:GetCivilizationTypeName() == CIVILIZATION;
end
local function SetIfChanged(object, name, value)
    if object ~= nil and object:GetProperty(name) ~= value then object:SetProperty(name, value); end
end
local function BaseDistrict(typeID)
    local entry = GameInfo.Districts[typeID];
    if entry == nil then return nil; end
    local replacement = GameInfo.DistrictReplaces[entry.DistrictType];
    if replacement ~= nil then return replacement.ReplacesDistrictType; end
    return entry.DistrictType;
end
local function RefreshAdjacency(playerID)
    if not Eligible(playerID) then return; end
    local player = Players[playerID];
    if player == nil then return; end
    local cityCounts = {};
    for _, city in player:GetCities():Members() do
        cityCounts[city:GetID()] = {DISTRICT_HOLY_SITE={n=0,m=0}, DISTRICT_CAMPUS={n=0,m=0}, DISTRICT_THEATER={n=0,m=0}};
    end
    for _, district in player:GetDistricts():Members() do
        local name = BaseDistrict(district:GetType());
        if coreTypes[name] then
            local x, y = district:GetX(), district:GetY();
            local count, total = 0, 0;
            for direction = 0, 5 do
                local adjacent = Map.GetAdjacentPlot(x, y, direction);
                if adjacent ~= nil then
                    local otherInfo = GameInfo.Districts[adjacent:GetDistrictType()];
                    if otherInfo and otherInfo.DistrictType ~= 'DISTRICT_WONDER' then total = total + 1; end
                    local other = BaseDistrict(adjacent:GetDistrictType());
                    if other ~= name and coreTypes[other] then count = count + 1; end
                end
            end
            local plot = Map.GetPlot(x, y);
            local city = district:GetCity();
            if city ~= nil and cityCounts[city:GetID()] ~= nil then cityCounts[city:GetID()][name] = {n=count,m=total}; end
            SetIfChanged(plot, "FC21_ADJACENCY_ALL_DISTRICTS", total);
            if plot:GetProperty("FC21_ADJACENCY_NEIGHBORS") ~= count then
                SetIfChanged(plot, "FC21_ADJACENCY_NEIGHBORS", count);
                print('[FC21] ADJ count', playerID, name, x, y, count, 'expected extra', 2*count);
            end
        end
    end
    for _, city in player:GetCities():Members() do
        local center = Map.GetPlot(city:GetX(), city:GetY());
        for name, counts in pairs(cityCounts[city:GetID()]) do
            for total = 1, 6 do
                for eligible = 1, total do
                    local active = (counts.n == eligible and counts.m == total) and 1 or 0;
                    SetIfChanged(center, 'FC21_CITY_ADJ_' .. name .. '_N' .. eligible .. '_M' .. total, active);
                end
            end
        end
    end
end
local function RefreshProduction(playerID, tier, cards)
    if not Eligible(playerID) then return; end
    local player = Players[playerID];
    if player == nil or type(tier) ~= "number" or type(cards) ~= "number" then return; end
    local total = cards * (1 + 2 * tier);
    if tier < 0 or tier > 4 or cards < 0 or total >= 65536 or total % 1 ~= 0 then return; end
    for _, city in player:GetCities():Members() do
        local plot = Map.GetPlot(city:GetX(), city:GetY());
        for bit = 0, 15 do SetIfChanged(plot, "FC21_PRODUCTION_BIT_" .. bit, math.floor(total / 2^bit) % 2); end
    end
    SetIfChanged(player, "FC21_GOVERNMENT_TIER", tier);
    SetIfChanged(player, "FC21_NONMILITARY_WILDCARDS", cards);
    if player:GetProperty("FC21_PRODUCTION_PER_CITY") ~= total then
        SetIfChanged(player, "FC21_PRODUCTION_PER_CITY", total);
        print("[FC21] T" .. tier .. "; eligible cards=" .. cards .. "; Production/city=" .. total);
    end
end
local function Refresh(playerID)
    RefreshAdjacency(playerID);
    local snapshots = ExposedMembers.FC21.Snapshots;
    local data = snapshots and snapshots[playerID];
    if data ~= nil then RefreshProduction(playerID, data.tier, data.cards); end
end
local function RefreshAll()
    if Players == nil then return; end
    for _, playerID in ipairs(PlayerManager.GetAliveIDs()) do Refresh(playerID); end
end
GameEvents.FC21_GovernmentSnapshot.Add(RefreshProduction);
GameEvents.PlayerTurnStarted.Add(Refresh);
-- Foreign districts may border ours; refresh after any placement or removal.
Events.DistrictAddedToMap.Add(RefreshAll);
Events.DistrictRemovedFromMap.Add(RefreshAll);
Events.CityAddedToMap.Add(RefreshAll);
Events.PlayerTurnActivated.Add(Refresh);
print('[FC21] Gameplay revision 28 initialized; native grouped district adjacency');
RefreshAll();
