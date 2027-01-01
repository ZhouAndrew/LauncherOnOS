#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
usage() {
 cat <<'EOF'
UN / Combined Arms 1.10 独立 AppDir 构建器（Linux x86_64）
用法：bash build.sh [原版CA-1.10.AppImage] [输出目录] [--no-launch]
若未指定镜像，搜索脚本目录及其上一级的 CombinedArms-1.10-x86_64.AppImage。
默认输出：脚本目录/CombinedArms-UN-1.10-AirfieldMerge.AppDir
默认构建验证通过后立即启动；--no-launch 仅构建。
EOF
}
die(){ printf '构建停止：%s\n' "$*" >&2; exit 1; }
launch=1
args=()
for arg in "$@"; do
 case "$arg" in
  -h|--help) usage; exit 0;;
  --no-launch) launch=0;;
  --*) die "未知选项：$arg";;
  *) args+=("$arg");;
 esac
done
(( ${#args[@]} <= 2 )) || { usage >&2; exit 2; }
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die '需要 Linux x86_64。'
for tool in sha256sum realpath mktemp cp mv timeout; do command -v "$tool" >/dev/null || die "未找到工具 $tool"; done
if (( ${#args[@]} >= 1 )); then SRC="${args[0]}"; else
 candidates=("$ROOT/CombinedArms-1.10-x86_64.AppImage" "$ROOT/../CombinedArms-1.10-x86_64.AppImage")
 SRC=""
 for f in "${candidates[@]}"; do [[ ! -f "$f" ]] || { SRC="$f"; break; }; done
 [[ -n "$SRC" ]] || die '请把原版镜像放在本目录，或将其完整路径作为第一个参数。'
fi
[[ -f "$SRC" ]] || die "镜像不存在：$SRC"
SRC="$(realpath -- "$SRC")"
OUT="$(realpath -m -- "${args[1]:-$ROOT/CombinedArms-UN-1.10-AirfieldMerge.AppDir}")"
[[ ! -e "$OUT" && ! -L "$OUT" ]] || die "输出已存在，拒绝覆盖。请直接运行 $OUT/AppRun 或指定新目录。"
[[ "$OUT" != "$ROOT" ]] || die '输出不得为构建器目录。'
echo '[1/5] 校验原版镜像和 UN 补丁'
actual="$(sha256sum -- "$SRC" | cut -d' ' -f1)"
[[ "$actual" == "$(cat "$ROOT/base-image.sha256")" ]] || die '镜像 SHA-256 与本包验证过的 CA 1.10 不符。请使用对应原版镜像。'
(cd "$ROOT/overlay"; sha256sum -c ../overlay.sha256 --quiet) || die 'UN 补丁校验失败。'
mkdir -p -- "$(dirname "$OUT")"
TMP="$(mktemp -d "$(dirname "$OUT")/.un-build.XXXXXXXX")"
cleanup(){ rm -rf -- "$TMP"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
echo '[2/5] 解包 AppImage（不需要 FUSE、sudo 或系统 .NET）'
cp -- "$SRC" "$TMP/base.AppImage"
chmod u+x "$TMP/base.AppImage"
(cd "$TMP"; ./base.AppImage --appimage-extract > extraction.log) || die '原版 AppImage 解包失败。'
APP="$TMP/squashfs-root"
MOD="$APP/usr/lib/openra/mods/ca"
[[ -x "$APP/AppRun" && -x "$APP/usr/lib/openra/OpenRA" && -f "$MOD/mod.yaml" ]] || die '原版目录布局不符合预期。'
[[ "$(sha256sum "$APP/AppRun" | cut -d' ' -f1)" == "$(cat "$ROOT/base-apprun.sha256")" ]] || die '原版 AppRun 校验失败。'
echo '[3/5] 应用本地 UN 规则补丁'
cp -a "$ROOT/overlay/." "$MOD/"
(cd "$MOD"; sha256sum -c "$ROOT/overlay.sha256" --quiet) || die '生成后的补丁校验失败。'
echo '[4/5] 调用原版 AppRun 和内置 Utility 验证规则'
MAP="$MOD/maps/tournament-island.oramap"
if ! timeout 90 "$APP/AppRun" --utility --check-yaml "$MAP" > "$TMP/validation.log" 2>&1; then
 cat "$TMP/validation.log" >&2
 die '地图加载校验未通过，未发布输出。'
fi
if grep -Eq 'Error:|Failed with exception|Unhandled exception' "$TMP/validation.log"; then cat "$TMP/validation.log" >&2; die '检测到规则错误。'; fi
for actor in un.battledrone un.mammoth un.interceptor un.airfield un.minelayer un.orca un.airlift.order.grizzly un.airlift.stock.grizzly; do
 if ! timeout 30 "$APP/AppRun" --utility --resolved-rules "$actor" > "$TMP/$actor.log" 2>&1; then cat "$TMP/$actor.log" >&2; die "单位规则读取失败：$actor"; fi
 if [[ ! -s "$TMP/$actor.log" ]] || grep -Eq 'Error:|Failed with exception|Unhandled exception|not found' "$TMP/$actor.log"; then cat "$TMP/$actor.log" >&2; die "单位规则读取异常：$actor"; fi
done
# Verify that the canonical building produces both airframes and paid airdrop orders.
grep -Fq 'Produces: AircraftSQ, Plane, Helicopter, UNBatchOrder' "$TMP/un.airfield.log" || die '单队列机场未包含空降订单。'
grep -Fq 'Produces: AircraftMQ, Plane, Helicopter, UNBatchOrder' "$TMP/un.airfield.log" || die '多队列机场未包含空降订单。'
grep -Fq 'ParatroopersPowerCA@UNGiftLight:' "$TMP/un.airfield.log" || die '缺少盟军援助空投。'
grep -Fq 'ParatroopersPowerCA@UNGiftSoviet:' "$TMP/un.airfield.log" || die '缺少苏军援助空投。'
grep -Fq 'CarrierMaster:' "$TMP/un.airfield.log" || die '缺少机场自主无人机。'
grep -Fq 'Prerequisites: ~player.un, un.airfield, un.research.gdi' "$TMP/un.airlift.order.grizzly.log" || die '空降订单科技条件未迁移。'
if grep -Fq 'un.airborne.base' "$MOD/rules/un.yaml" "$MOD/rules/ai.yaml"; then die '发现旧机场引用。'; fi
mkdir "$APP/UN-build-info"
cp -- "$TMP/validation.log" "$TMP"/un.*.log "$ROOT/README.md" "$ROOT/base-image.sha256" "$APP/UN-build-info/"
[[ "$(sha256sum "$APP/AppRun" | cut -d' ' -f1)" == "$(cat "$ROOT/base-apprun.sha256")" ]] || die 'AppRun 已变化。'
echo '[5/5] 验证完成，发布独立目录'
# -n refuses to replace an output created during build by another process.
mv -T -n -- "$APP" "$OUT"
[[ ! -e "$APP" ]] || die '构建期间输出路径已出现，拒绝覆盖。'
printf '\n构建成功：%s\n启动命令：%q\n' "$OUT" "$OUT/AppRun"
if (( launch )); then
 echo '正在启动 UN 测试版……'
 cleanup
 trap - EXIT
 exec "$OUT/AppRun"
fi
