#!/usr/bin/env bash
# usage: bench_runtime.sh <label> [<label> ...]   (first label is the baseline)
# Run inside `nix develop <repo> --command` (needs hyperfine, GO_/CPP_JSONNET_FOR_TESTS).
# Runtime, peak RSS, allocations and GC overhead of out/bin/jrsonnet-<label> on the
# upstream benchmark inputs used by tests/benches/cpp_test_suite.rs.
set -euo pipefail
out=${OUT:-$(cd "$(dirname "$0")/.." && pwd)/out}
res="$out/runtime"; mkdir -p "$res"
files=(
	"$CPP_JSONNET_FOR_TESTS/perf_tests/realistic1.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/perf_tests/realistic2.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/perf_tests/large_string_join.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/perf_tests/large_string_template.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.01.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.02.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.03.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.04.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.06.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.07.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.08.jsonnet"
	"$CPP_JSONNET_FOR_TESTS/benchmarks/bench.09.jsonnet"
	"$GO_JSONNET_FOR_TESTS/builtin-benchmarks/comparison.jsonnet"
	"$GO_JSONNET_FOR_TESTS/builtin-benchmarks/foldl.jsonnet"
	"$GO_JSONNET_FOR_TESTS/builtin-benchmarks/manifestJsonEx.jsonnet"
	"$GO_JSONNET_FOR_TESTS/builtin-benchmarks/reverse.jsonnet"
)
base=$1
for f in "${files[@]}"; do
	n=$(basename "$f" .jsonnet)
	# correctness: identical output to the baseline
	"$out/bin/jrsonnet-$base" "$f" > "$res/$n.$base.out" 2> "$res/$n.$base.err" || true
	args=()
	for l in "$@"; do
		if [ "$l" != "$base" ]; then
			"$out/bin/jrsonnet-$l" "$f" > "$res/$n.$l.out" 2> "$res/$n.$l.err" || true
			cmp -s "$res/$n.$base.out" "$res/$n.$l.out" || echo "OUTPUT DIFFERS: $n $l"
		fi
		args+=(-n "$l" "$out/bin/jrsonnet-$l $f")
		/run/current-system/sw/bin/time -f "%M" -o "$res/$n.$l.rss" "$out/bin/jrsonnet-$l" "$f" > /dev/null 2>&1 || true
		"$out/bin/jrsonnet-$l" --gc-print-stats "$f" 2> "$res/$n.$l.gc" > /dev/null || true
	done
	hyperfine -N -w 5 -m 30 --style=none --export-json "$res/$n.json" "${args[@]}" > /dev/null 2>&1 || echo "hyperfine failed: $n"
done
echo done
