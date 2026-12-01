-- Real Strategy - Naval Challenge v2
-- For AI-vs-player sea maps. Requires Civ VI Gathering Storm for intended balance.
-- Intended load order: after Real Strategy. It doesn't directly change game rules,
-- combat strength, unit costs, production, or yield multipliers.
-- Note: AI valuation modifiers are NOT a hard minimum fleet size.

-- 1. Raise naval combat preferences in Real Strategy's coastal and island modes.
-- In Real Strategy 2.3.1, the coastal list is NavalUnitPreferences (~25)
-- and the island list is RSTIslandPseudoYields (~50). The values here
-- are deliberately stronger but not an unlimited multiplier.
UPDATE AiFavoredItems SET Value = 165
WHERE ListType = 'NavalUnitPreferences'
  AND Item = 'PSEUDOYIELD_UNIT_NAVAL_COMBAT';

UPDATE AiFavoredItems SET Value = 225
WHERE ListType = 'RSTIslandPseudoYields'
  AND Item = 'PSEUDOYIELD_UNIT_NAVAL_COMBAT';

-- Keep land forces sufficiently attractive for invading inland cities.
-- In particular, do NOT globally suppress PSEUDOYIELD_UNIT_COMBAT.

-- 2. Modest fallback even when map scripts/early scouting cause Real Strategy
-- to classify an AI as "default" (neither coastal nor island).
-- Applied through TRAIT_LEADER_MAJOR_CIV: AI valuation only, not human bonuses.
INSERT OR IGNORE INTO AiListTypes(ListType) VALUES
 ('RSNC_BaseNavalPseudo');
INSERT OR IGNORE INTO AiLists(ListType, LeaderType, System) VALUES
 ('RSNC_BaseNavalPseudo', 'TRAIT_LEADER_MAJOR_CIV', 'PseudoYields');
INSERT OR IGNORE INTO AiFavoredItems(ListType, Item, Favored, Value) VALUES
 ('RSNC_BaseNavalPseudo', 'PSEUDOYIELD_UNIT_NAVAL_COMBAT', 1, 65);

-- 3. Prefer balanced fighting fleets rather than only scouts and galleys.
INSERT OR IGNORE INTO AiListTypes(ListType) VALUES
 ('RSNC_NavalUnitClasses'),
 ('RSNC_NavalDistricts'),
 ('RSNC_NavalBuildings');
INSERT OR IGNORE INTO AiLists(ListType, System) VALUES
 ('RSNC_NavalUnitClasses', 'UnitPromotionClasses'),
 ('RSNC_NavalDistricts', 'Districts'),
 ('RSNC_NavalBuildings', 'Buildings');
INSERT OR IGNORE INTO AiFavoredItems(ListType, Item, Favored, Value) VALUES
 ('RSNC_NavalUnitClasses', 'PROMOTION_CLASS_NAVAL_RANGED', 1, 115),
 ('RSNC_NavalUnitClasses', 'PROMOTION_CLASS_NAVAL_MELEE', 1, 75),
 ('RSNC_NavalUnitClasses', 'PROMOTION_CLASS_NAVAL_RAIDER', 1, 35),
 ('RSNC_NavalDistricts', 'DISTRICT_HARBOR', 1, 50),
 ('RSNC_NavalBuildings', 'BUILDING_LIGHTHOUSE', 1, 25),
 ('RSNC_NavalBuildings', 'BUILDING_SHIPYARD', 1, 45);

-- Add the composition/harbor priorities to Real Strategy's coastal strategy.
-- STRATEGY_NAVAL exists in the base game, is repurposed by Real Strategy.
INSERT OR IGNORE INTO Strategy_Priorities(StrategyType, ListType) VALUES
 ('STRATEGY_NAVAL', 'RSNC_NavalUnitClasses'),
 ('STRATEGY_NAVAL', 'RSNC_NavalDistricts'),
 ('STRATEGY_NAVAL', 'RSNC_NavalBuildings');

-- Also add them to Real Strategy's dedicated island strategy if installed.
INSERT OR IGNORE INTO Strategy_Priorities(StrategyType, ListType)
SELECT 'RST_STRATEGY_ISLAND', 'RSNC_NavalUnitClasses'
WHERE EXISTS (SELECT 1 FROM Strategies WHERE StrategyType = 'RST_STRATEGY_ISLAND');
INSERT OR IGNORE INTO Strategy_Priorities(StrategyType, ListType)
SELECT 'RST_STRATEGY_ISLAND', 'RSNC_NavalDistricts'
WHERE EXISTS (SELECT 1 FROM Strategies WHERE StrategyType = 'RST_STRATEGY_ISLAND');
INSERT OR IGNORE INTO Strategy_Priorities(StrategyType, ListType)
SELECT 'RST_STRATEGY_ISLAND', 'RSNC_NavalBuildings'
WHERE EXISTS (SELECT 1 FROM Strategies WHERE StrategyType = 'RST_STRATEGY_ISLAND');

-- 4. Keep the Real Strategy operation limits unchanged to avoid scattering
-- the fleet into too many tiny task forces. Main aim is to build more ships.
