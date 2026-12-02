local passed=0;
local function check(value,msg) assert(value,msg); passed=passed+1; end
ContextPtr.Init();
-- Four qualifying policies, one military card in wildcard, two non-wildcard
-- cards and one empty wildcard. Native and converted slots have the same type.
Human.culture.slots={{0,1},{0,2},{0,3},{0,4},{0,0},{1,1},{2,2},{0,-1}};
for tier=0,4 do
    Human.culture.government=tier;
    Events.GovernmentChanged.Fire(0);
    check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==4,'eligibility');
    check(Bonus(Human.cities[1])==4*(1+2*tier),'tier formula');
end
Human.culture.government=2;
Events.GovernmentChanged.Fire(0);
check(Bonus(Human.cities[1])==20,'T2 example per-city +20');
check(Bonus(Human.cities[1])*10==200,'10-city example +200');
local writes=Map.GetPlot(1,0).writes;
for i=1,10 do Events.GovernmentPolicyChanged.Fire(0); end
check(Map.GetPlot(1,0).writes==writes,'idempotent repeated refresh');
Human.culture.slots={{0,0},{1,1},{2,2},{0,-1}};
Events.GovernmentPolicyChanged.Fire(0);
check(Bonus(Human.cities[1])==0,'military/ordinary/empty slots excluded, old bonus cleared');
Human.culture.slots={{0,1},{0,2}}; Human.culture.government=4;
Human.cities[#Human.cities+1]=NewCity(2);
Events.CityAddedToMap.Fire(0,2);
check(Bonus(Human.cities[1])==18 and Bonus(Human.cities[2])==18,'new city receives same bonus');
Human.culture.government=0;
Events.GovernmentChanged.Fire(0);
check(Bonus(Human.cities[1])==2,'government downgrade clears old higher bonus');
AI.culture.slots={{0,1},{0,0},{0,2}}; AI.culture.government=3;
Events.GovernmentPolicyChanged.Fire(1);
GameEvents.PlayerTurnStarted.Fire(1);
check(Bonus(AI.cities[1])==14,'AI civilization included');
Other.culture.slots={{0,1}};
Events.GovernmentPolicyChanged.Fire(2);
check(Other:GetProperty('FC21_PRODUCTION_PER_CITY')==nil and Bonus(Other.cities[1])==0,'other civilizations untouched');
Map.GetPlot(1,0):SetProperty('FC21_PRODUCTION_BIT_0',1);
Human.culture.government=2;
Events.LoadGameViewStateDone.Fire();
check(Bonus(Human.cities[1])==10,'load recomputes stale saved bonus');
print('PASS '..passed..' Lua behavior checks');
local plot=NewObject(); plot.neighbors={}; Map.plots[300]=plot;
Human.districts={{GetCity=function()return Human.cities[1];end,GetType=function()return 0;end,GetX=function()return 300;end,GetY=function()return 0;end}};
local function Neighbor(t)return {GetDistrictType=function()return t;end};end
local function AdjBonus()
    local result=0;
    local receiver=GameInfo.Districts[Human.districts[1]:GetType()].DistrictType;
    local center=Map.GetPlot(Human.cities[1]:GetX(),0);
    local actualTotal=0;
    for _,neighbor in pairs(plot.neighbors) do
        local info=GameInfo.Districts[neighbor:GetDistrictType()];
        if info and info.DistrictType~='DISTRICT_WONDER' then actualTotal=actualTotal+1;end
    end
    for m=1,6 do
        for n=1,m do
            local active=center:GetProperty('FC21_CITY_ADJ_'..receiver..'_N'..n..'_M'..m) or 0;
            result=result+active*math.floor(actualTotal/m)*2*n;
        end
    end
    return result;
end
for count=0,6 do
    plot.neighbors={};
    for n=0,count-1 do plot.neighbors[n]=Neighbor(n%2==0 and 1 or 2);end
    Events.DistrictAddedToMap.Fire(2);
    check(AdjBonus()==2*count,'exact district adjacency count '..count);
end
plot.neighbors={[0]=Neighbor(0),[1]=Neighbor(3),[2]=Neighbor(-1)};
Events.DistrictRemovedFromMap.Fire(2);
check(AdjBonus()==0,'same-type and unrelated districts excluded, removal clears old bonus');
plot.neighbors={[0]=Neighbor(4),[1]=Neighbor(2)};
Events.DistrictAddedToMap.Fire(2);
check(AdjBonus()==4,'foreign replacement campus plus theater counts +4');
local oldPlayers=UiEnvironment.Players;
UiEnvironment.Players=false;
-- A torn-down UI context during reload must not reach a stale closure.
-- nil cannot shadow _G in this test facade, so use an empty table instead.
UiEnvironment.Players={}; ContextPtr.Init(); UiEnvironment.Players=oldPlayers;
check(AdjBonus()==4,'UI reload with no player objects is safe');
print('PASS '..passed..' total Lua behavior checks, including read-only UI and adjacency');
-- The user's exact cross-city Holy Site example: another Holy Site and an
-- Industrial Zone must not count; each of TWO Campuses counts individually.
plot.neighbors={[0]=Neighbor(0),[1]=Neighbor(5),[2]=Neighbor(1),[3]=Neighbor(1),[4]=Neighbor(2),[5]=Neighbor(-1)};
Events.DistrictAddedToMap.Fire(2);
check(AdjBonus()==6 and plot:GetProperty('FC21_ADJACENCY_NEIGHBORS')==3,'Holy Site + 2 Campuses + Theater + Industrial Zone yields exactly +6 extra');
for receiver=0,2 do
    Human.districts[1].GetType=function()return receiver;end;
    plot.neighbors={[0]=Neighbor(receiver),[1]=Neighbor((receiver+1)%3),[2]=Neighbor((receiver+1)%3),[3]=Neighbor((receiver+2)%3),[4]=Neighbor(5)};
    Events.DistrictAddedToMap.Fire(1);
    check(AdjBonus()==6,'cross-type count and same-type exclusion for receiver '..receiver);
end
print('PASS '..passed..' total Lua behavior checks');
-- Model the native replacement contract using arguments read from actual SQL.
-- This exercises real Bridge/Gameplay scripts after GetSlotType changes, NOT
-- the Civ VI engine. The two-Military Autocracy layout is the player's case,
-- not an assertion about every installed version/mod's government slot counts.
local slotIndex={SLOT_WILDCARD=0,SLOT_ECONOMIC=1,SLOT_DIPLOMATIC=2,SLOT_MILITARY=3};
local function ConvertMilitary(slots)
    local replaced=0;
    for _,slot in ipairs(slots) do
        if slot[1]==slotIndex[FC21_SLOT_REPLACEMENT.ReplacedGovernmentSlotType]
            and (FC21_SLOT_REPLACEMENT.ReplacesAll==1 or replaced==0) then
            slot[1]=slotIndex[FC21_SLOT_REPLACEMENT.AddedGovernmentSlotType]; replaced=replaced+1;
        end
    end
    return replaced;
end
local function SlotCount(kind)
    local count=0;
    for _,slot in ipairs(Human.culture.slots) do if slot[1]==kind then count=count+1;end;end
    return count;
end
Human.culture.government=1;
Human.culture.slots={{3,1},{3,2},{1,1},{0,3}};
check(ConvertMilitary(Human.culture.slots)==2 and SlotCount(3)==0 and SlotCount(0)==3 and SlotCount(1)==1 and #Human.culture.slots==4,'two-Military Autocracy fixture: all 2 Military -> Wildcard, economic/native slots and total preserved');
Events.GovernmentChanged.Fire(0);
check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==3 and Bonus(Human.cities[1])==9 and Bonus(Human.cities[2])==9,'T1 three actual non-Military Wildcards give +9 per city');
Human.culture.slots[1][2]=0;
Events.GovernmentPolicyChanged.Fire(0);
check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==2 and Bonus(Human.cities[1])==6,'Military policy in converted Wildcard excluded');
Human.culture.slots[2][2]=-1;
Events.GovernmentPolicyChanged.Fire(0);
check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==1 and Bonus(Human.cities[1])==3,'empty converted Wildcard and ordinary economic slot excluded');
Human.culture.slots[1][2]=1; Human.culture.slots[2][2]=2;
Events.GovernmentPolicyChanged.Fire(0);
check(Bonus(Human.cities[1])==9,'refilling both converted slots restores +9');
local unchangedWrites=Map.GetPlot(1,0).writes;
Events.GovernmentPolicyChanged.Fire(0);
check(Map.GetPlot(1,0).writes==unchangedWrites,'converted-slot refresh remains idempotent');
Human.culture.slots[2][1]=2;
Events.GovernmentPolicyChanged.Fire(0);
check(Bonus(Human.cities[1])==6,'moving a non-Military card from Wildcard to Diplomatic removes its Production');
Human.culture.government=2;
Human.culture.slots={{3,1},{3,2},{3,3},{0,1},{0,2},{1,1}};
check(ConvertMilitary(Human.culture.slots)==3 and SlotCount(3)==0 and SlotCount(0)==5,'three Military slots all convert, preserving two native Wildcards');
Events.GovernmentChanged.Fire(0);
check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==5 and Bonus(Human.cities[1])==25 and Bonus(Human.cities[2])==25,'T2 five actual Wildcards give +25 per city');
Human.culture.government=3;
Human.culture.slots={{3,1},{3,2},{3,3},{3,4},{0,1},{0,2},{1,1},{2,2}};
check(ConvertMilitary(Human.culture.slots)==4 and SlotCount(3)==0 and SlotCount(0)==6,'four Military slots all convert, ordinary slots preserved');
Events.GovernmentChanged.Fire(0);
check(Human:GetProperty('FC21_NONMILITARY_WILDCARDS')==6 and Bonus(Human.cities[1])==42,'T3 six actual Wildcards give +42 per city');
Human.culture.slots={{0,1},{1,1},{2,2}};
check(ConvertMilitary(Human.culture.slots)==0 and SlotCount(0)==1,'government with no Military slots gains no extra slot');
Human.culture.government=1;
Events.LoadGameViewStateDone.Fire();
check(Bonus(Human.cities[1])==3 and Bonus(Human.cities[2])==3,'load/downgrade with fewer actual Wildcards clears previous +42');
print('PASS '..passed..' total Lua behavior checks, including generated-SQL slot conversion fixtures');
