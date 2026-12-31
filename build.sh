#!/usr/bin/env bash
# 铁路导航 APK 构建脚本（不走 Gradle：aapt2 + javac + d8 + zipalign + apksigner）
#
# 用法：
#   ANDROID_HOME=/path/to/sdk JAVA_HOME=/path/to/jdk17 ./build.sh
# 可选环境变量：
#   VERSION=v1.0               产物名 dist/RailNav-$VERSION.apk
#   H5_SOURCE=/path/index.html 或 https://...   H5 页面来源（默认取 tools/build_apk_assets.py 里的地址）
#   ANDROID_BUILD_TOOLS=34.0.0  ANDROID_PLATFORM=android-34
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
: "${ANDROID_HOME:?请先设置 ANDROID_HOME}"
: "${JAVA_HOME:?请先设置 JAVA_HOME}"
export PATH="$JAVA_HOME/bin:$PATH"

VERSION="${VERSION:-v1.0}"
PY="${PYTHON:-python3}"
BT="$ANDROID_HOME/build-tools/${ANDROID_BUILD_TOOLS:-34.0.0}"
[ -d "$BT" ] || BT="$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)"
PLATFORM="$ANDROID_HOME/platforms/${ANDROID_PLATFORM:-android-34}/android.jar"
[ -f "$PLATFORM" ] || PLATFORM="$(ls -d "$ANDROID_HOME"/platforms/android-* | sort -V | tail -1)/android.jar"

BUILD="$ROOT/build"
DIST="$ROOT/dist"
APK="$DIST/RailNav-$VERSION.apk"

for f in "$PLATFORM" "$BT/aapt2" "$BT/zipalign"; do
  [ -e "$f" ] || { echo "缺少：$f"; exit 1; }
done
if [ -x "$BT/d8" ]; then D8="$BT/d8"; else D8="$BT/d8.bat"; fi
if [ -x "$BT/apksigner" ]; then SIGNER="$BT/apksigner"; else SIGNER="$BT/apksigner.bat"; fi

rm -rf "$BUILD"
mkdir -p "$BUILD/gen" "$BUILD/classes" "$BUILD/dex" "$DIST" "$ROOT/assets" "$ROOT/res/drawable"

echo "== 0. 图标 & 页面"
"$PY" "$ROOT/tools/make_icon.py"
"$PY" "$ROOT/tools/build_apk_assets.py"

echo "== 1. aapt2 compile"
"$BT/aapt2" compile --dir "$ROOT/res" -o "$BUILD/res.zip"

echo "== 2. aapt2 link"
"$BT/aapt2" link -o "$BUILD/app-unsigned.apk" -I "$PLATFORM" \
  --manifest "$ROOT/AndroidManifest.xml" --java "$BUILD/gen" --auto-add-overlay "$BUILD/res.zip"

echo "== 3. javac"
javac -source 8 -target 8 -encoding UTF-8 -nowarn -Xlint:-options \
  -bootclasspath "$PLATFORM" -cp "$PLATFORM" -d "$BUILD/classes" \
  "$ROOT/src/com/guanlan/railnav/MainActivity.java" \
  "$ROOT/src/com/guanlan/railnav/NavLocService.java" \
  "$BUILD/gen/com/guanlan/railnav/R.java"

echo "== 4. d8"
"$D8" --lib "$PLATFORM" --min-api 24 --output "$BUILD/dex" \
  "$BUILD"/classes/com/guanlan/railnav/*.class

echo "== 5. 写入 classes.dex + assets"
"$PY" "$ROOT/tools/package_apk.py" "$BUILD/app-unsigned.apk" "$BUILD/dex/classes.dex" "$ROOT/assets" "$BUILD/app-withdex.apk"

echo "== 6. zipalign"
"$BT/zipalign" -p -f 4 "$BUILD/app-withdex.apk" "$BUILD/app-aligned.apk"

KS="$ROOT/keys/railnav.keystore"
if [ ! -f "$KS" ] && [ -f "$KS.b64" ]; then
  base64 -d "$KS.b64" > "$KS" 2>/dev/null || base64 -D "$KS.b64" > "$KS" 2>/dev/null || base64 --decode "$KS.b64" > "$KS"
fi
if [ ! -f "$KS" ]; then
  mkdir -p "$ROOT/keys"
  keytool -genkeypair -keystore "$KS" -alias railnav -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass railnav2026 -keypass railnav2026 \
    -dname "CN=RailNav, OU=Personal, O=RailNav, L=Xian, ST=Shaanxi, C=CN" >/dev/null
fi

echo "== 7. 签名"
"$SIGNER" sign --ks "$KS" --ks-key-alias railnav --ks-pass pass:railnav2026 --key-pass pass:railnav2026 \
  --out "$APK" "$BUILD/app-aligned.apk"

echo "== 8. 校验签名"
"$SIGNER" verify --print-certs "$APK" | head -4
echo "APK: $APK ($(du -h "$APK" | cut -f1))"
