-- Reuse Earth Goddess's built-in icon at all of its supported sizes.
INSERT OR REPLACE INTO IconDefinitions (Name, Atlas, "Index")
SELECT 'ICON_BELIEF_FCAC_NATURE_GODDESS', Atlas, "Index"
FROM IconDefinitions
WHERE Name = 'ICON_BELIEF_EARTH_GODDESS';
