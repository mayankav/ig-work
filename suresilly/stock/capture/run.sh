# bash run.sh DIR : captures every job in DIR/jobs.json that has no picture yet. Needs sim.txt (a booted simulator) and dd/ (the built test)
cd "$(dirname "$0")"; U=$(cat sim.txt); D=$(cd "$1" && pwd); xcrun simctl ui $U appearance light
( while :; do xcrun simctl status_bar $U override --time "$(date +%-I:%M)" --batteryState discharging --batteryLevel 100 --cellularBars 4 --wifiBars 3 2>/dev/null; sleep 3; done ) & C=$!
R=$(ls dd/Build/Products/*.xctestrun | head -1)
TEST_RUNNER_CAP_DIR="$D" xcodebuild test-without-building -xctestrun "$R" -destination "id=$U" -resultBundlePath "res/$(date +%s)" > "$D/run.log" 2>&1
kill $C; grep "^CAP\|error:\|TEST EXECUTE" "$D/run.log" | cut -c1-300
