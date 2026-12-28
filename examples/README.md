# Contract examples

These JSON files are hand-authored synthetic schema examples. They are neither
model predictions nor evaluation samples. There are no associated invoice images,
model revision, inference timings or measured decisions.

`invoice.contract.json` illustrates the playbook arithmetic example with an
illustrative stated 18% rate; this is not tax guidance. `invoice.null.contract.json`
shows that unknown dates/tax fields remain null while explicit zero amounts stay
zero. No absent value is inferred from arithmetic.

Validate with `python -m scripts.check_contracts` from the repository root.
