-- Local addition: Nature Goddess combines six existing pantheons.
-- Reuse the final ruleset/modifier definitions, including their requirements.
-- Keep the original beliefs and their effects intact.
INSERT OR IGNORE INTO Types (Type, Kind)
VALUES ('BELIEF_FCAC_NATURE_GODDESS', 'KIND_BELIEF');

INSERT OR IGNORE INTO Beliefs (BeliefType, Name, Description, BeliefClassType)
VALUES ('BELIEF_FCAC_NATURE_GODDESS',
        'LOC_BELIEF_FCAC_NATURE_GODDESS_NAME',
        'LOC_BELIEF_FCAC_NATURE_GODDESS_DESCRIPTION',
        'BELIEF_CLASS_PANTHEON');

INSERT OR IGNORE INTO BeliefModifiers (BeliefType, ModifierID)
SELECT DISTINCT 'BELIEF_FCAC_NATURE_GODDESS', ModifierID
FROM BeliefModifiers
WHERE BeliefType IN (
    'BELIEF_GODDESS_OF_THE_HUNT',
    'BELIEF_EARTH_GODDESS',
    'BELIEF_DANCE_OF_THE_AURORA',
    'BELIEF_DESERT_FOLKLORE',
    'BELIEF_SACRED_PATH',
    'BELIEF_RELIGIOUS_SETTLEMENTS'
);
