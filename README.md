# 铁路导航（Android 原生版）

把「铁路导航」H5（全国铁路时刻表 + OSM 真实轨道走向 + 高德无 Key 瓦片）打包成原生 Android App。
定位不再依赖内嵌浏览器的 geolocation 授权，而是走系统原生定位——和百度 / 高德地图 App 同一套做法。

## 下载安装

- 最新安装包：<https://github.com/Jerome-JLF/rail-nav-android/releases/latest>（下载 `RailNav-v1.2.apk`，约 3.9 MB）
- 首次打开会申请 **定位权限**（选“使用应用时允许”+“精确位置”，否则只能查线路、不能测速和导航）和 **通知权限**（导航中的常驻通知，可不给，只影响通知栏显示）。

## 更新日志

### v1.2（2026-12-31）
- 方向箭头缩小，不再遮挡定位点
- 修复双指缩放松手时画面跳动：缩放平滑吸附到整数级，全程绕双指中点锚定
- 导航已走过的线路改为灰色显示
- 地图瓦片本地缓存（IndexedDB，持久化 + 内存 LRU，上限约 9000 张）；看过的区域断网也能显示
- HUD 调整：车次 + 到站信息移到速度右侧，到站天气单行显示不换行
- 右侧工具栏新增**隧道一键开关**（开/关隧道线与隧道标签）
- 导航定位加入**航位推算**：按最新定位里程与平滑车速沿线路持续平滑前进（不再等下一次定位才动），新定位到达时平滑校正，停车即停

### v1.1（2026-12-31）
- 选好路线后在地图上标出沿途**隧道**（深色粗线 + 白色虚线，带里程标签，点线可看长度）
- 导航黑色卡片显示**车次 + 到站地实时天气**（Open-Meteo，含当日最高最低与风力）
- 定位**贴合到线路**并沿线路**平滑移动**（不再跳点）；地图同步平滑跟随
- 用**陀螺仪 + 指南针**显示当前朝向（定位点方向箭头 + HUD 朝向角）
- 导航**已走过的线路换绿色**显示
- 点击 HUD 车次打开**车次详情弹窗**（12306 风格：站序 / 站名 / 到点 / 发点 / 停留，点站名定位）
- 右侧「路线」按钮**抽屉式**显示 / 隐藏顶部搜索卡片；双指只缩放不平移
- 导航跟随：拖动地图暂停跟随，停手 **10 秒自动恢复**；点「跟随」立即恢复

### v1.0
- 原生定位版 APK：系统 LocationManager（GPS + 网络定位）实时定位与 GPS 测速，导航期间前台服务保活 + 屏幕常亮。

## 原生定位做了什么

| 环节 | 实现 |
| --- | --- |
| 定位 | `LocationManager` 同时监听 `GPS_PROVIDER`（1 秒一次）+ `NETWORK_PROVIDER`（冷启动先出粗略位置）；1 分钟内的 `getLastKnownLocation` 用来热启动 |
| 测速 | 直接读 GPS 速度 `Location.getSpeed()`（m/s，×3.6 = km/h）；`hasSpeed()==false` 时传 -1，由页面按相邻两点自己差分 |
| 注入页面 | 每次定位变化 `evaluateJavascript("window.__nativeLoc(lat,lng,acc,speed,t)")`；`tools/native_bridge.js` 把 `navigator.geolocation` 换成由原生数据驱动的实现，页面原有 `locate()/startNav()/onFix()` 逻辑不改 |
| 导航保活 | 页面开始导航（调用 `watchPosition`）→ 原生起前台服务（通知栏常驻“导航中”）+ 屏幕常亮；结束导航（`clearWatch`）停掉 |
| 首次定位 | 首个定位回调自动调用页面 `locate(true)`，打开 App 就落到当前位置 |
| 权限 | `ACCESS_FINE_LOCATION`、`ACCESS_COARSE_LOCATION`、`FOREGROUND_SERVICE`、`FOREGROUND_SERVICE_LOCATION`、`POST_NOTIFICATIONS`、`INTERNET` |

## 工程结构

```
AndroidManifest.xml
src/com/guanlan/railnav/MainActivity.java    WebView 外壳 + 定位回调 + JS 桥（AndroidNav）
src/com/guanlan/railnav/NavLocService.java   导航期间的前台服务
res/values/strings.xml
tools/native_bridge.js      注入页面的定位桥（网页版不含）
tools/build_apk_assets.py   取 H5 → 注入桥 → assets/index.html
tools/make_icon.py          生成图标（纯 Python 标准库）
tools/package_apk.py        把 classes.dex / assets 写进 APK
build.sh                    构建（aapt2 + javac + d8 + zipalign + apksigner，无 Gradle）
.github/workflows/build-apk.yml   推代码后自动出 APK 并发 Release
keys/railnav.keystore.b64   签名密钥（自用）
```

## 构建

本地（Linux / macOS / Windows Git Bash），需要 JDK 17 和 Android SDK（`platforms/android-34`、`build-tools/34.0.0`）：

```bash
ANDROID_HOME=/path/to/android-sdk JAVA_HOME=/path/to/jdk17 ./build.sh
```

- 产物：`dist/RailNav-v1.2.apk`
- 推送到 `main` 后 GitHub Actions 跑同一个 `build.sh`，并更新 Release `v1.2` 的附件
- H5 页面来源默认是线上页的干净版 `index.html`（见 `tools/build_apk_assets.py` 的 `DEFAULT_H5_SOURCE`）；网页更新后改这个地址，或在 Actions 里手动运行 `build-apk` 并填写 `h5_source`

## 签名

- `keys/railnav.keystore`（RSA 2048），alias `railnav`，口令 `railnav2026`，证书 SHA-256 `e4789c70…acc5fe35`
- 后续版本必须用同一把 key 签名才能覆盖安装（CI 从 `keys/railnav.keystore.b64` 解码得到同一把 key）
