#!/usr/bin/env bash
# Regenerates the MREs, runs deslop-please 0.2.0 on each, and writes RESULTS.txt (what was reported where).
cd "$(dirname "$0")/.." || exit 2
python3 tools/gen.py >/dev/null
F='^error|members:|written in:|errors, well done|deslop-please: ok'
{
for d in mre-names mre-names-pairs mre-macros mre-generated mre-reexports mre-bypass mre-bypass-crates mre-falsepos mre-report mre-nesting/*/; do
  echo "######## $d"; tools/run.sh "$d" | grep -E "$F" | cut -c1-240
done
echo "######## mre-cfg (default)";            OUT=out-default   tools/run.sh mre-cfg | grep -E "$F"
echo "######## mre-cfg --features alt";       OUT=out-alt       tools/run.sh mre-cfg --features alt | grep -E "$F"
echo "######## mre-cfg --features extra";     OUT=out-extra     tools/run.sh mre-cfg --features extra | grep -E "$F"
echo "######## mre-cfg --all-features";       OUT=out-all       tools/run.sh mre-cfg --all-features | grep -E "$F"
echo "######## mre-cfg RUSTFLAGS='--cfg has_fast'"; RUSTFLAGS="--cfg has_fast" OUT=out-rustflags tools/run.sh mre-cfg | grep -E "$F"
} > RESULTS.txt
(cd mre-names && (python3 ../tools/irsyms.py out.ir.jsonl names::probe::p; python3 ../tools/irsyms.py out.ir.jsonl names::probe::Local::p28) | grep -v "type  '\(u32\|&\|usize\|String\|()\|fn\)'" > symbols.txt)
wc -l RESULTS.txt
