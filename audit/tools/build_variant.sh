#!/usr/bin/env bash
# usage: build_variant.sh <worktree> <label> <touch-file>
# Run inside `nix develop <repo> --command`. Measures compile times and stores the release binary.
set -euo pipefail
wt=$1; label=$2; touch_file=$3; pkg=${4:-jrsonnet}
out=${OUT:-$(cd "$(dirname "$0")/.." && pwd)/out}
mkdir -p "$out/bin" "$out/build"
log="$out/build/$label.txt"
: > "$log"
cd "$wt"
t() { # label, command...
	local name=$1; shift
	local s e
	s=$(date +%s%N)
	"$@" > "$out/build/$label.$name.log" 2>&1
	e=$(date +%s%N)
	awk -v n="$name" -v d=$((e - s)) 'BEGIN { printf "%s %.2f\n", n, d / 1e9 }' | tee -a "$log"
}
rm -rf target/release target/debug
t clean_check_dev   cargo check --locked --workspace
touch "$touch_file"
t incr_check_dev    cargo check --locked --workspace
t clean_release     cargo build --release --locked -p $pkg
touch "$touch_file"
t incr_release      cargo build --release --locked -p $pkg
cp target/release/$pkg "$out/bin/$pkg-$label"
ls -l "$out/bin/$pkg-$label" | awk '{print "binary_bytes", $5}' | tee -a "$log"
sha256sum "$out/bin/$pkg-$label" | awk '{print "binary_sha256", $1}' | tee -a "$log"
