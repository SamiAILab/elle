/* Sámi Editor morphology formatter */

const TAG_KEYS = {
    N: 'morphNoun', V: 'morphVerb', A: 'morphAdjective',
    Prop: 'morphProperNoun', NomAg: 'morphAgentNoun', Attr: 'morphAttributive',
    IV: 'morphIntransitive', TV: 'morphTransitive',

    Sg: 'morphSingular', Du: 'morphDual', Pl: 'morphPlural',
    Sg1: 'morphFirstPersonSingular', Sg2: 'morphSecondPersonSingular', Sg3: 'morphThirdPersonSingular',
    Du1: 'morphFirstPersonDual', Du2: 'morphSecondPersonDual', Du3: 'morphThirdPersonDual',
    Pl1: 'morphFirstPersonPlural', Pl2: 'morphSecondPersonPlural', Pl3: 'morphThirdPersonPlural',

    Nom: 'morphNominative', Acc: 'morphAccusative', Gen: 'morphGenitive',
    Ill: 'morphIllative', Loc: 'morphLocative', Com: 'morphComitative', Ess: 'morphEssive',

    Ind: 'morphIndicative', Cond: 'morphConditional', Pot: 'morphPotential',
    Imprt: 'morphImperative', Prs: 'morphPresent', Prt: 'morphPast',
    Inf: 'morphInfinitive', ConNeg: 'morphConnegative',
    PrsPrc: 'morphPresentParticiple', PrfPrc: 'morphPerfectParticiple',

    PxSg1: 'morphPossessiveFirstPersonSingular',
    PxSg3: 'morphPossessiveThirdPersonSingular',

    'Foc/ba': 'morphFocusBa',
    'Cmp/SgNom': 'morphCompoundSingularNominative',
    'Cmp/SgGen': 'morphCompoundSingularGenitive',
    'Sem/Fem': 'morphFemaleName',
    'Sem/Mal': 'morphMaleName'
};

export function formatMorphologyTags(tags = [], translate = key => key) {
    return tags.map(tag => {
        const key = TAG_KEYS[tag];
        if (!key) return tag;
        const value = translate(key);
        return value && value !== key ? value : tag;
    });
}