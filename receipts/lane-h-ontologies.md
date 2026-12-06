# Lane H Ontology Packs Receipt

Standing: UNVERIFIED

Files (each pack: pack.toml, ontology.ttl, shapes/*.shacl.ttl) under
/Users/sac/ggen-marketplace/packs/: nist-oscal-pack, iso20022-pack, wot-td-pack,
sysml-kerml-pack, eu-regs-pack, us-fin-regs-pack. No git, no ggen validate run.

UNVERIFIED items: DoD 8430.01 clauses; ISO 20022 to FIBO/ACTUS IRIs (not resolved against local
fibo files); OCC 2026-13/54 subjects; CA ADMT sections; DORA articles; Data Act Ch.VI articles;
all IRIs are pack-local, not diffed against upstream.

OCEL finding: ontologies/open-ontologies/zoela/ocel.ttl is NOT the official OCEL 2.0
vocabulary. It is a ZOE LA SKOS scheme of care-route event types (namespace
https://zoela.org/ontology/, v1.0.0, 2026-05-17). Official OCEL 2.0 is the ocel-standard.org
spec (JSON/XML/SQLite); the pack-local shape is wasm4pm-compat-pack type-shapes/ocel.ttl.
