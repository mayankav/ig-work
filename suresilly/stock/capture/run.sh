# bash run.sh DIR : photographs every chat in DIR/jobs.json that has no picture yet, on a new iPhone 17 Pro simulator that is deleted at the end
set -e; D=$(cd "$1" && pwd); cd "$(dirname "$0")"; W=$(mktemp -d)
R=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; print([r['identifier'] for r in json.load(sys.stdin)['runtimes'] if r['isAvailable'] and r['name'].startswith('iOS 26')][-1])"); echo "$R"
U=$(xcrun simctl create suresilly-capture "iPhone 17 Pro" "$R"); trap 'kill $C 2>/dev/null; xcrun simctl delete $U' EXIT
xcodebuild build-for-testing -project Cap.xcodeproj -scheme CapUITests -destination "id=$U" -derivedDataPath "$W/dd" > "$D/build.log" 2>&1 || { tail -20 "$D/build.log"; exit 1; }
xcrun simctl bootstatus $U -b > /dev/null; xcrun simctl ui $U appearance light
( while :; do xcrun simctl status_bar $U override --time "$(date +%-I:%M)" --batteryState discharging --batteryLevel 100 --cellularBars 4 --wifiBars 3 2>/dev/null; sleep 3; done ) & C=$!
TEST_RUNNER_CAP_DIR="$D" xcodebuild test-without-building -xctestrun "$(ls "$W"/dd/Build/Products/*.xctestrun | head -1)" -destination "id=$U" > "$D/run.log" 2>&1 || true
grep "^CAP\|error:\|TEST EXECUTE" "$D/run.log" | cut -c1-300
