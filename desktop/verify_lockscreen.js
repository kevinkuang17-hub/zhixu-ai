'use strict';
const fs = require('fs');
const path = require('path');
const { buildLockScreenHtml } = require('./src/lockscreen_tpl');

const html = buildLockScreenHtml({
  PRODUCT_VERSION: '0.9.verify',
  eyeShieldOn: true,
  reasonSafe: '',
  remotePolicy: {
    allow_learning: true,
    allow_duolingo: true,
    allow_science_lab: true,
    allow_pets: true,
    allow_quiet_book: true,
    allow_perler_beads: true,
    allow_beatbox: true,
    allow_guka_squishy: true,
    allow_story_book: true,
    allow_dream_town: true,
    allow_ai_apps: true,
    xiaodou_enabled: true,
    allow_wechat_checkin: true,
    allow_online_class: true,
    pet_time_limit_min: 15,
    ai_apps_time_limit_min: 20,
    xiaodou_time_limit_min: 30,
    wechat_time_limit_min: 10,
    online_class_time_limit_min: 45,
  },
  baseUrl: 'https://portal.aikstar.com',
  lockCfg: { deviceKey: 'test-key', deviceName: '测试电脑', parentPin: '8888' },
  requireFace: true,
  hasCustomPin: true,
  loadDesktopSrc: (f) => fs.readFileSync(path.join(__dirname, 'src', f), 'utf8'),
});

const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m || !m[1]) {
  console.error('FAIL: No <script> tag found in generated lockscreen HTML');
  process.exit(1);
}
try {
  new Function(m[1]);
} catch (err) {
  console.error('FAIL: Generated lockscreen <script> has V8 SyntaxError:', err && err.message);
  process.exit(1);
}
console.log('V8_LOCKSCREEN_JS_PARSE_OK bytes=' + m[1].length);
