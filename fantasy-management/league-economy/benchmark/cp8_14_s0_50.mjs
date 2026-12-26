// CP8.14 (Issue #1344): today's salary with 50 roster slots (S0-45 with slots 50). Run: node cp8_14_s0_50.mjs SEED
import {SOURCES,read,runVariant,VARIANTS} from './cp8_mechanics.mjs';
VARIANTS['S0-50']={...VARIANTS['S0-45'],slots:50};
const src=Object.fromEntries(Object.entries(SOURCES).map(([k,v])=>[k,read(v)]));
console.log(JSON.stringify(runVariant(src,Number(process.argv[2]),10,'S0-50')));
