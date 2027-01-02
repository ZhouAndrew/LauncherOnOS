#!/usr/bin/env bash
set -euo pipefail

artifacts="${1:?Pass the directory containing both test APKs}"
adb install -r -g "$artifacts/Journal-Three-Preview.apk"
adb install -r "$artifacts/StoreAcceptance.apk"
adb shell wm dismiss-keyguard
test_options=()
if [[ "${JOURNAL_ACCEPTANCE_GPS:-0}" == 1 ]]; then
  test_options=(-e testCurrentLocation true)
  adb shell settings put secure location_providers_allowed +gps
  (
    while adb emu geo fix 115.86 -31.95 >/dev/null; do sleep 1; done
  ) &
  journal_gps_pid=$!
  trap 'kill "$journal_gps_pid" 2>/dev/null || true' EXIT
fi
timeout 180 adb shell am instrument -w "${test_options[@]}" com.journalthree.tests/com.journalthree.StoreAcceptance \
  | tee "$artifacts/android-acceptance.txt"
grep -q 'PASS: SQLite' "$artifacts/android-acceptance.txt"
grep -q 'PASS: continuous editor' "$artifacts/android-acceptance.txt"
grep -q 'PASS: tapped in-body' "$artifacts/android-acceptance.txt"
grep -q 'PASS: JPEG rendered' "$artifacts/android-acceptance.txt"
grep -q 'PASS: oversized previews are sampled' "$artifacts/android-acceptance.txt"
grep -q 'PASS: system file picker result' "$artifacts/android-acceptance.txt"
if [[ "${JOURNAL_ACCEPTANCE_GPS:-0}" == 1 ]]; then
  grep -q 'PASS: system GPS fix' "$artifacts/android-acceptance.txt"
fi
grep -q 'PASS: clipboard coordinate preview' "$artifacts/android-acceptance.txt"
