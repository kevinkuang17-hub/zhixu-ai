/* Zhixu AI bilingual UI layer. Chinese is the source language; English is opt-in. */
(function () {
  'use strict';
  var STORAGE_KEY = 'zhixu_locale';
  var COOKIE_KEY = 'zhixu_locale';
  var dict = {
    '应用门户':'App Portal','返回应用门户':'Back to app portal','提醒':'Notifications','全部':'All',
    '没有待办提醒':'No pending notifications','平台主题':'Platform theme','标准蓝色':'Standard blue',
    '护眼主题':'Eye comfort','深色主题':'Dark mode','跟随系统':'Follow system','夜间模式':'Night mode',
    '管理员':'Administrator','家长':'Parent','个人中心 · 账号安全':'Profile · Account security','退出':'Sign out',
    '戳戳我':'Say hello','换个界面风格（你自己的后台 + 你家孩子电脑锁屏一起换）':'Change the interface theme',
    '教师工作台':'Teacher Workspace','AI 智能备课':'AI Lesson Planner','AI 智能出题':'AI Question Generator',
    '教师个人题库':'My Question Bank','AI 作业中心':'AI Assignment Center','教学数据分析':'Learning Analytics',
    '学校总览':'School Overview','学校管理中心':'School Administration','学生学习空间':'Student Learning Space',
    '我的学习空间':'My Learning Space','家长中心':'Parent Center','家庭学习总览':'Family Overview',
    '学习总览':'Learning Overview','答题记录':'Answer Records','积分与兑换':'Points & Rewards',
    '作业与打卡':'Assignments & Check-ins','每日打卡':'Daily Check-in','错题本':'Mistake Book',
    '单元测':'Unit Tests','学习报表':'Learning Reports','人脸复核':'Face Review',
    '学习资料':'Learning Materials','电脑留言':'Computer Messages','教学视频':'Teaching Videos',
    '教材目录':'Textbook Library','奖励设置':'Reward Settings','电脑端更新':'Desktop Updates',
    '学习设置':'Learning Settings','智能学习中心':'Smart Learning Center','AI 宠物中心':'AI Pet Center',
    '班级宠物积分':'Class Pet Points','宠物管理':'Pet Management','宠物小卖部':'Pet Shop',
    '宠物成长报表':'Pet Growth Reports','AI 智能阅卷':'AI Grading','系统管理中心':'System Administration',
    '系统管理总览':'System Overview','提醒中心':'Notification Center','账号安全':'Account Security',
    '账号管理':'Account Management','系统设置':'System Settings','品牌与备案设置':'Brand & Legal Settings',
    '统一权限中心':'Permissions Center','下载发布管理':'Release & Download Management',
    '智能发布中心':'Release Center','系统健康与安全':'System Health & Security',
    'AI 用量与费用':'AI Usage & Costs','操作日志':'Audit Log','客户端下载':'Desktop Downloads',
    '已完成':'Completed','出错了':'Something went wrong','请注意':'Please note','提示':'Notice',
    '复制报错':'Copy error','复制':'Copy','知道了':'OK','返回':'Back','保存':'Save','取消':'Cancel',
    '确定':'Confirm','新增':'Add','编辑':'Edit','删除':'Delete','搜索':'Search','筛选':'Filter',
    '重置':'Reset','刷新':'Refresh','提交':'Submit','发布':'Publish','查看':'View','详情':'Details',
    '导出':'Export','导入':'Import','下载':'Download','上传':'Upload','关闭':'Close','启用':'Enable',
    '停用':'Disable','是':'Yes','否':'No','状态':'Status','操作':'Actions','名称':'Name',
    '账号':'Account','用户名':'Username','密码':'Password','确认密码':'Confirm password',
    '手机号':'Phone number','邮箱':'Email','角色':'Role','权限':'Permissions','创建时间':'Created at',
    '更新时间':'Updated at','开始时间':'Start time','结束时间':'End time','日期':'Date',
    '年级':'Grade','班级':'Class','学科':'Subject','学生':'Student','教师':'Teacher',
    '学校':'School','家长':'Parent','总数':'Total','暂无数据':'No data available',
    '暂无记录':'No records yet','加载中…':'Loading…','加载中...':'Loading...',
    '处理中…':'Processing…','请稍候…':'Please wait…','操作成功':'Action completed',
    '保存成功':'Saved successfully','提交成功':'Submitted successfully','删除成功':'Deleted successfully',
    '操作失败':'Action failed','网络错误':'Network error','请求失败':'Request failed',
    '请先登录':'Please sign in first','登录':'Sign in','登录成功':'Signed in successfully',
    '退出登录':'Sign out','记住我':'Remember me','忘记密码？':'Forgot password?',
    '欢迎使用知序 AI':'Welcome to Zhixu AI','知序 AI 登录':'Zhixu AI Sign in',
    '请输入账号':'Enter your account','请输入密码':'Enter your password',
    '用户协议':'Terms of Service','隐私政策':'Privacy Policy',
    '家庭学习管理平台':'Family Learning Platform','切换语言':'Language',
    '中文':'简体中文','英文':'English','语言':'Language',
    '教师端':'Teacher Portal','学校管理端':'School Admin Portal','学生端':'Student Portal',
    '家长端':'Parent Portal','系统管理端':'System Admin Portal','工作台':'Workspace',
    '课程':'Courses','作业':'Assignments','题库':'Question Bank','成绩':'Grades',
    '学习计划':'Learning Plan','考试':'Exams','考勤':'Attendance','通知':'Announcements',
    '个人资料':'Profile','安全设置':'Security Settings','系统信息':'System Information',
    '数据统计':'Analytics','数据概览':'Dashboard','版本信息':'Version Information',
    '当前版本':'Current version','最新版本':'Latest version','更新日志':'Release Notes',
    '立即更新':'Update now','稍后更新':'Update later','自动更新':'Automatic updates',
    '标准主题':'Standard theme','设置':'Settings','帮助':'Help','关于':'About',
    '欢迎回来':'Welcome back','今天':'Today','昨天':'Yesterday','本周':'This week',
    '本月':'This month','共':'Total','条':'items','第':'Page','页':'',
    '上一页':'Previous','下一页':'Next','首页':'First','末页':'Last',
    '请选择':'Please select','请选择学校':'Select a school','请选择班级':'Select a class',
    '请输入':'Please enter','必填':'Required','选填':'Optional',
    '待办':'To do','已完成':'Completed','进行中':'In progress','已发布':'Published',
    '草稿':'Draft','已归档':'Archived','未开始':'Not started','已截止':'Closed',
    '通过':'Passed','未通过':'Not passed','待审核':'Pending review','已审核':'Reviewed',
    '智能分析':'AI Insights','智能推荐':'AI Recommendations','人工复核':'Manual review',
    '学习进度':'Learning Progress','正确率':'Accuracy','完成率':'Completion Rate',
    '平均分':'Average Score','总分':'Total Score','得分':'Score','满分':'Maximum Score',
    '低':'Low','中':'Medium','高':'High','简单':'Easy','普通':'Normal','困难':'Hard',
    '欢迎使用知序 AI，请先阅读并确认以下协议。':'Welcome to Zhixu AI. Please review and accept the following agreements.',
    '语言设置':'Language Settings','保存语言偏好':'Save language preference',
    '语言已切换':'Language updated','自动检测':'Auto-detect',
    '教师教学工作台':'Teacher Teaching Workspace','教师工作台总览':'Teacher Workspace Overview',
    '今日教学任务':'Today’s Teaching Tasks','本周教学概览':'Weekly Teaching Overview',
    '待处理作业':'Assignments to Review','待批改':'Awaiting Grading','已批改':'Graded',
    '待发布':'Pending Publication','作业列表':'Assignment List','作业详情':'Assignment Details',
    '创建作业':'Create Assignment','编辑作业':'Edit Assignment','发布作业':'Publish Assignment',
    '作业名称':'Assignment Name','作业说明':'Assignment Description','截止时间':'Due Date',
    '布置班级':'Assigned Classes','选择班级':'Select Classes','题目数量':'Number of Questions',
    '题目类型':'Question Type','题目难度':'Question Difficulty','知识点':'Knowledge Point',
    '参考答案':'Suggested Answer','答案解析':'Answer Explanation','评分标准':'Grading Rubric',
    '智能生成':'Generate with AI','重新生成':'Regenerate','生成中…':'Generating…',
    '生成完成':'Generation complete','生成失败':'Generation failed','保存草稿':'Save Draft',
    '发布到班级':'Publish to Class','撤回作业':'Recall Assignment','查看提交':'View Submissions',
    '提交记录':'Submission Records','提交时间':'Submitted At','批改结果':'Grading Results',
    '教师评语':'Teacher Feedback','学生答案':'Student Answer','正确答案':'Correct Answer',
    '学校管理':'School Management','学校管理员':'School Administrator','学校信息':'School Information',
    '学校名称':'School Name','学校代码':'School Code','学校成员':'School Members',
    '成员管理':'Member Management','成员列表':'Member List','添加成员':'Add Member',
    '邀请教师':'Invite Teacher','分配角色':'Assign Role','班级管理':'Class Management',
    '班级列表':'Class List','创建班级':'Create Class','编辑班级':'Edit Class',
    '班主任':'Homeroom Teacher','班级人数':'Class Size','学生管理':'Student Management',
    '学生列表':'Student List','添加学生':'Add Student','创建学生账号':'Create Student Account',
    '学生姓名':'Student Name','学生编号':'Student Number','学籍号':'Student ID',
    '重置密码':'Reset Password','初始密码':'Temporary Password','首次登录':'First Sign-in',
    '监护人同意':'Guardian Consent','同意已核验':'Consent Verified','核验人':'Verified By',
    '核验时间':'Verification Time','停用账号':'Deactivate Account','启用账号':'Activate Account',
    '学生学习中心':'Student Learning Center','我的作业':'My Assignments','待完成':'To Do',
    '已提交':'Submitted','已评分':'Graded','开始作答':'Start Assignment','继续作答':'Continue',
    '提交答案':'Submit Answers','确认提交':'Confirm Submission','提交后不可修改':'Cannot be changed after submission',
    '我的成绩':'My Grades','考试成绩':'Exam Results','错题分析':'Mistake Analysis',
    '学习报告':'Learning Report','学习目标':'Learning Goals','家长学习中心':'Parent Learning Center',
    '孩子学习情况':'Child Learning Progress','孩子档案':'Child Profile','绑定学生':'Link Student',
    '家庭成员':'Family Members','账号与权限':'Accounts & Permissions','角色权限':'Role Permissions',
    '权限代码':'Permission Code','安全审计':'Security Audit','登录记录':'Sign-in History',
    '登录设备':'Signed-in Devices','最近登录':'Last Sign-in','登录时间':'Sign-in Time',
    '异常登录':'Unusual Sign-in','双重验证':'Two-factor Authentication','验证码':'Verification Code',
    '发送验证码':'Send Code','系统运行状态':'System Runtime Status','服务状态':'Service Status',
    '数据库状态':'Database Status','数据库连接':'Database Connection','备份状态':'Backup Status',
    '最近备份':'Last Backup','磁盘空间':'Disk Space','CPU 使用率':'CPU Usage',
    '内存使用率':'Memory Usage','系统版本':'System Version','部署环境':'Deployment Environment',
    '运行日志':'Runtime Logs','系统公告':'System Announcements','公告管理':'Announcement Management',
    '发布公告':'Publish Announcement','内容管理':'Content Management','文件管理':'File Management',
    '存储空间':'Storage','导出数据':'Export Data','数据备份':'Data Backup','恢复数据':'Restore Data',
    '语言偏好':'Language Preference','界面语言':'Interface Language','简体中文':'Simplified Chinese',
    '启用成功':'Enabled successfully','停用成功':'Disabled successfully','请确认此操作':'Please confirm this action',
    '此操作不可撤销':'This action cannot be undone','没有权限执行此操作':'You do not have permission to perform this action',
    '数据加载失败，请刷新重试':'Could not load data. Refresh and try again.',
    '服务器暂时不可用，请稍后重试':'The server is temporarily unavailable. Please try again later.',
    '请检查必填项':'Please check the required fields','请填写完整信息':'Please complete all required information'
  };
  var originalText = new WeakMap();
  var originalAttrs = new WeakMap();
  function normalize(value) { return String(value || '').replace(/\s+/g, ' ').trim(); }
  function localeFromBrowser() {
    var lang = (navigator.languages && navigator.languages[0]) || navigator.language || '';
    return /^en(?:-|$)/i.test(lang) ? 'en' : 'zh';
  }
  function getLocale() {
    try {
      var saved = localStorage.getItem(STORAGE_KEY);
      if (saved === 'en' || saved === 'zh') return saved;
    } catch (_) {}
    var match = document.cookie.match(/(?:^|;\s*)zhixu_locale=(en|zh)(?:;|$)/);
    return match ? match[1] : localeFromBrowser();
  }
  function translate(value, locale) {
    if (locale !== 'en') return value;
    var key = normalize(value);
    var translated = dict[key];
    if (!translated) return value;
    var leading = String(value).match(/^\s*/)[0], trailing = String(value).match(/\s*$/)[0];
    return leading + translated + trailing;
  }
  function translateElement(el, locale) {
    if (!el || el.nodeType !== 1) return;
    if (el.closest && el.closest('[data-i18n-skip],script,style,textarea,pre,code,[contenteditable="true"]')) return;
    var attrs = ['title','placeholder','aria-label','alt'];
    if (el.tagName === 'INPUT' && /^(button|submit|reset)$/i.test(el.type)) attrs.push('value');
    var saved = originalAttrs.get(el) || {};
    attrs.forEach(function (attr) {
      if (!el.hasAttribute(attr)) return;
      if (!(attr in saved)) saved[attr] = el.getAttribute(attr);
      var next = translate(saved[attr], locale);
      if (el.getAttribute(attr) !== next) el.setAttribute(attr, next);
    });
    originalAttrs.set(el, saved);
    if (el.childNodes) Array.prototype.forEach.call(el.childNodes, function (node) {
      if (node.nodeType === 3) {
        if (!originalText.has(node)) originalText.set(node, node.nodeValue);
        var raw = originalText.get(node);
        var next = translate(raw, locale);
        if (node.nodeValue !== next) node.nodeValue = next;
      } else if (node.nodeType === 1) translateElement(node, locale);
    });
  }
  function apply(locale) {
    locale = locale === 'en' ? 'en' : 'zh';
    document.documentElement.lang = locale === 'en' ? 'en' : 'zh-CN';
    if (typeof window.__zhixuOriginalTitle === 'undefined') window.__zhixuOriginalTitle = document.title;
    document.title = translate(window.__zhixuOriginalTitle, locale);
    translateElement(document.body, locale);
    document.querySelectorAll('[data-zhixu-language]').forEach(function (select) { select.value = locale; });
    window.zhixuLocale = locale;
    window.zhixuT = function (value) { return translate(value, locale); };
  }
  function setLocale(locale) {
    locale = locale === 'en' ? 'en' : 'zh';
    try { localStorage.setItem(STORAGE_KEY, locale); } catch (_) {}
    document.cookie = COOKIE_KEY + '=' + locale + '; Path=/; Max-Age=31536000; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
    apply(locale);
    document.dispatchEvent(new CustomEvent('zhixu:localechange', { detail: { locale: locale } }));
  }
  window.zhixuSetLocale = setLocale;
  function init() {
    var locale = getLocale();
    apply(locale);
    document.querySelectorAll('[data-zhixu-language]').forEach(function (select) {
      select.value = locale;
      select.addEventListener('change', function () { setLocale(select.value); });
    });
    if (window.MutationObserver) {
      var observer = new MutationObserver(function (records) {
        records.forEach(function (record) {
          record.addedNodes.forEach(function (node) {
            if (node.nodeType === 1) translateElement(node, getLocale());
            else if (node.nodeType === 3 && node.parentElement) translateElement(node.parentElement, getLocale());
          });
          if (record.type === 'characterData' && record.target.parentElement) translateElement(record.target.parentElement, getLocale());
        });
      });
      observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, { once: true });
  else init();
})();