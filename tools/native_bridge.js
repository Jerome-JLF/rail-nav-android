/* =========================================================================
   铁路导航 Android App 原生定位桥
   由 tools/build_apk_assets.py 注入 APK 的 assets/index.html（网页版不包含）。

   App 侧用系统 LocationManager 读 GPS / 网络定位，取经纬度、精度和 GPS 测速
   (Location.getSpeed()，m/s)，通过 window.__nativeLoc(...) 推给页面；
   本脚本把 navigator.geolocation 替换成由原生数据驱动的实现，
   页面里 locate() / startNav() / onFix() 原有逻辑不用改。
   ========================================================================= */
(function(){
  'use strict';
  var W = window;
  var watchers = {}, wid = 1;   /* watchPosition 回调表 */
  var pending = [];             /* 等待中的 getCurrentPosition 回调 */
  var last = null;              /* 最近一次原生定位 */
  var navOn = false;

  function posOf(fx){
    var speed = null;
    if(typeof fx.spd === 'number' && isFinite(fx.spd) && fx.spd >= 0) speed = fx.spd;
    return {
      coords: { latitude: fx.lat, longitude: fx.lng, accuracy: fx.acc || 0,
                speed: speed, heading: null, altitude: null, altitudeAccuracy: null },
      timestamp: fx.t || Date.now()
    };
  }
  function setNav(flag){
    if(navOn === flag) return;
    navOn = flag;
    try{ if(W.AndroidNav && W.AndroidNav.setNavigating) W.AndroidNav.setNavigating(flag); }catch(e){}
  }
  var geo = {
    getCurrentPosition: function(ok, err, opt){
      /* 原生定位比浏览器稍宽容：没结果时等 6~8 秒（页面自带的调用会因超时失败而只剩 4 秒） */
      var timeout = (opt && opt.timeout > 0) ? Math.max(opt.timeout, 6000) : 8000;
      if(last && Date.now() - last.t < 3000){
        if(ok){ var p = posOf(last); setTimeout(function(){ try{ ok(p); }catch(e){} }, 0); }
        return;
      }
      var done = false;
      pending.push(function(fx){
        if(done) return; done = true;
        var q = posOf(fx);
        try{ ok && ok(q); }catch(e){}
      });
      setTimeout(function(){
        if(done) return; done = true;
        if(err){ try{ err({code: 2, message: '设备暂未取到定位（GPS 信号弱或系统定位未开启）'}); }catch(e){} }
      }, timeout);
    },
    watchPosition: function(ok, err, opt){
      var id = wid++;
      watchers[id] = ok;
      setNav(true);         /* 开始导航：通知 App 常亮屏幕 + 起前台服务 */
      return id;
    },
    clearWatch: function(id){
      delete watchers[id];
      if(!Object.keys(watchers).length) setNav(false);
    }
  };
  function applyOverride(){
    try{ Object.defineProperty(navigator, 'geolocation', {value: geo, configurable: true}); return true; }catch(e){}
    try{ Object.defineProperty(Object.getPrototypeOf(navigator), 'geolocation', {get: function(){ return geo; }, configurable: true}); return true; }catch(e){}
    return false;
  }
  W.__nativeGeo = geo;
  W.__nativeGeoOverride = applyOverride();

  /* App 每收到一次 Location 变更调用：__nativeLoc(lat, lng, accuracy米, speed米每秒, 时间戳毫秒) */
  W.__nativeLoc = function(lat, lng, acc, spd, t){
    lat = +lat; lng = +lng;
    if(!isFinite(lat) || !isFinite(lng)) return;
    var fx = { lat: lat, lng: lng, acc: (+acc) || 0,
               spd: (spd === null || spd === undefined) ? -1 : +spd,
               t: (+t) || Date.now() };
    last = fx;
    if(pending.length){
      var list = pending; pending = [];
      for(var i = 0; i < list.length; i++){ try{ list[i](fx); }catch(e){} }
    }
    for(var id in watchers){
      if(!Object.prototype.hasOwnProperty.call(watchers, id)) continue;
      try{ watchers[id](posOf(fx)); }catch(e){}
    }
  };
})();
