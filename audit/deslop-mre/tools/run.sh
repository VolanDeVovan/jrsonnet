#!/usr/bin/env bash
# usage: run.sh <mre-dir> [extra deslop-please args]; writes <mre-dir>/out.txt (+ ir.jsonl)
B=/nix/store/x7j6sli63ap6wrfx47mfly11kpmvxkvm-deslop-please-0.2.0/bin/deslop-please
d=$(cd "$1" && pwd); shift
cd "$d" || exit 2
tag=${OUT:-out}
"$B" --lang rust --ignore field-leak,shallow-module,wide-directory,long-file,time-in-test "$@" > "$tag.txt" 2>&1
echo "exit=$?" >> "$tag.txt"
"$B" --lang rust "$@" --write-ir "$tag.ir.jsonl" >/dev/null 2>&1
cat "$tag.txt"
