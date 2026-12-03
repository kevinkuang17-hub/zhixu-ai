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
    '请检查必填项':'Please check the required fields','请填写完整信息':'Please complete all required information',
    '知序 AI 登录':'Zhixu AI Sign in','应用门户':'App Portal','教师工作台 · 知序 AI':'Teacher Workspace · Zhixu AI',
    '学校管理中心 · 知序 AI':'School Administration · Zhixu AI','学生学习空间 · 知序 AI':'Student Learning Space · Zhixu AI',
    '家长中心 · 知序 AI':'Parent Center · Zhixu AI','系统管理中心 · 知序 AI':'System Administration · Zhixu AI',
    'AI 智能备课 · 知序 AI':'AI Lesson Planner · Zhixu AI','AI 智能出题 · 知序 AI':'AI Question Generator · Zhixu AI',
    'AI 作业中心 · 知序 AI':'AI Assignment Center · Zhixu AI','我的题库 · 知序 AI':'My Question Bank · Zhixu AI',
    '错题复习 · 知序 AI':'Mistake Review · Zhixu AI','系统设置 · 知序 AI':'System Settings · Zhixu AI',
    '账号安全 · 知序 AI':'Account Security · Zhixu AI','学校总览 · 知序 AI':'School Overview · Zhixu AI',
    'AI 智能阅卷 · 知序 AI':'AI Grading · Zhixu AI',
    ,
    '根据年级、学科、主题和课时要求生成可编辑的教案草稿，由教师审核后使用。':'Generate editable lesson plan drafts based on grade, subject, topic, and lesson duration. Teachers review them before use.',
    '教案已保存到我的教案库，编号 #。':'Lesson plan saved to your library. ID #.',
    '教学需求':'Teaching Requirements','隐私提醒：':'Privacy Reminder:',
    '请只填写班级整体情况，不要输入学生姓名、联系方式、住址、健康状况或其他可识别个人的信息。原始备课提示不会写入提示词审计日志。':'Enter class-level information only. Do not include student names, contact details, addresses, health information, or other identifying details. Raw lesson-planning prompts are not written to prompt audit logs.',
    '教学主题':'Lesson Topic','课时长度（分钟）':'Lesson Duration (minutes)',
    '班级整体情况（选填）':'Class Overview (Optional)','教学目标或教材要求（选填）':'Learning Objectives or Curriculum Requirements (Optional)',
    '生成教案草稿':'Generate Lesson Plan Draft','教案预览':'Lesson Plan Preview','已生成草稿':'Draft Generated',
    '填写左侧教学需求后，生成的教案会显示在这里。':'Your generated lesson plan will appear here after you complete the requirements.',
    '我的教案库':'My Lesson Plans','归档':'Archive','生成的教案会自动保存到这里，方便以后查看和复用。':'Generated lesson plans are saved here for future reference and reuse.',
    '根据教学知识点生成结构化练习题，包含参考答案与解析，教师审核后再用于课堂或作业。':'Generate structured practice questions from teaching topics, including suggested answers and explanations. Teachers review them before use.',
    '出题要求':'Question Requirements','教师审核：':'Teacher Review:',
    'AI 生成的题目、答案和解析可能存在错误。请先核对知识点、难度、答案与适用教材，再复制到正式作业或测验。原始提示词不会写入提示词审计日志。':'AI-generated questions, answers, and explanations may contain errors. Check the topic, difficulty, answers, and curriculum before using them. Raw prompts are not written to prompt audit logs.',
    '知识点 / 教学主题':'Knowledge Point / Topic','题型':'Question Type','单项选择题':'Single Choice',
    '多项选择题':'Multiple Choice','判断题':'True or False','简答题':'Short Answer',
    '计算 / 应用题':'Calculation / Application','难度':'Difficulty','基础':'Basic','中等':'Intermediate',
    '提高':'Advanced','题目数量（1–20）':'Number of Questions (1–20)','补充要求（选填）':'Additional Requirements (Optional)',
    '生成练习题':'Generate Practice Questions','每次最多生成 20 题。生成成功后自动保存到你的个人题库；请审核后再用于作业，不会自动发布给学生。':'Generate up to 20 questions per request. Successful results are saved to your private question bank. Review them before use; they are not published automatically.',
    '题目预览':'Question Preview','我的题库':'My Question Bank','打印':'Print',
    '共 题 · 请教师复核答案和解析':' questions · Teacher review required for answers and explanations',
    '参考答案：':'Suggested Answer:','解析：':'Explanation:','设置年级、学科和知识点后，生成的练习题会显示在这里。':'Generated questions will appear here after you select a grade, subject, and knowledge point.',
    'AI 出题成功后自动保存。题目仅属于当前教师账号，可搜索、编辑和移除。':'Questions are saved automatically after AI generation. They belong only to your teacher account and can be searched, edited, or removed.',
    '全部学科':'All Subjects','当前显示 道题（最多 300 道）':'Showing questions (maximum 300)',
    '从选中题目创建作业':'Create Assignment from Selected Questions','作业标题':'Assignment Title',
    '关联班级（选填）':'Link Class (Optional)','暂不关联':'Do Not Link Yet','选中题目组卷':'Create Assignment from Selected Questions',
    '最多选择 50 道题；生成的作业保存为草稿，不会自动发送给学生。':'Select up to 50 questions. The assignment is saved as a draft and is not sent to students automatically.',
    '查看 / 编辑':'View / Edit','移除':'Remove','题库还是空的。前往 AI 智能出题生成第一组题目。':'Your question bank is empty. Go to AI Question Generator to create your first set.',
    '根据年级、学科和知识点生成练习作业，保存到 MySQL，教师可持续管理和复核。':'Generate practice assignments by grade, subject, and knowledge point. Save them in MySQL for ongoing teacher review and management.',
    '作业草稿已保存，编号 #。请打开详情检查题目后再安排使用。':'Assignment draft saved, ID #. Open the details and review the questions before use.',
    '生成作业草稿':'Generate Assignment Draft','从个人题库组卷':'Build from My Question Bank',
    '发布边界：':'Publishing Boundary:','当前版本将作业保存为教师私有草稿，不会推送给学生或自动发布。学生接收、提交与批改接口将在学生端阶段接入。':'This version saves assignments as private teacher drafts. It does not send or publish them to students. Student delivery, submission, and grading workflows will be connected in the student phase.',
    '暂不关联班级':'Do Not Link a Class','单项选择':'Single Choice','多项选择':'Multiple Choice',
    '判断':'True or False','简答':'Short Answer','计算 / 应用':'Calculation / Application',
    '计划完成日期（选填）':'Planned Completion Date (Optional)','作业说明 / 补充要求（选填）':'Assignment Notes / Additional Requirements (Optional)',
    '生成并保存作业':'Generate and Save Assignment','生成内容仅为教师审核草稿。请核对题目、答案、解析及年级适配性。':'Generated content is a teacher-review draft only. Check the questions, answers, explanations, and grade-level suitability.',
    '我的作业':'My Assignments','已归档教师草稿':'Archived Teacher Drafts','还没有作业草稿。生成后会保存在这里。':'No assignment drafts yet. Generated drafts will be saved here.',
    '学校、教师、班级和学生数据均按学校租户隔离。':'School, teacher, class, and student data are isolated by school tenant.',
    '课程、学期与课表管理':'Courses, Terms & Timetables','考试管理':'Exam Management','成绩分析':'Grade Analytics',
    '更新学校名称':'Update School Name','班级教学进度':'Class Teaching Progress',
    '按当前可见班级统计已发布作业的提交与批改进度':'Submission and grading progress for published assignments in visible classes',
    '整体提交率':'Overall Submission Rate','批改率':'Grading Rate','当前没有可统计的班级。':'There are no classes available for statistics.',
    '班级薄弱知识点分析':'Class Knowledge Gaps',
    '仅展示至少 3 名学生参与的已评分客观题聚合结果，不显示个人成绩。':'Only aggregated results from graded objective questions involving at least three students are shown. Individual scores are hidden.',
    '低于 60% 的知识点建议安排复习':'Review is recommended for knowledge points below 60%',
    '建议复习':'Review Recommended','正确 · 错误 · 未作答':'Correct · Incorrect · Unanswered',
    '当前没有达到最小样本要求的知识点数据。学生完成带知识点标签的客观题并经教师评分后，这里会生成班级分析。':'No knowledge-point data meets the minimum sample size yet. Class insights will appear after students complete tagged objective questions and teachers grade them.',
    '添加学校成员':'Add School Member','学校管理员':'School Administrator','添加成员':'Add Member',
    '创建学生账号':'Create Student Account','由学校管理员设置临时初始密码；首次登录时学生必须自行修改。请通过学校认可的安全渠道交付。':'A school administrator sets the temporary password. Students must change it at first sign-in. Deliver credentials through an approved secure channel.',
    '已核验监护人同意记录，并按学校隐私流程完成告知':'Guardian consent has been verified and the school privacy notice process completed',
    '学生考勤登记':'Student Attendance','班主任只能登记本人负责班级学生；学校管理员可登记本校在籍学生。每名学生每天按时段保留一条记录。':'Homeroom teachers can record attendance for their classes; school administrators can record attendance for all enrolled students. One record per student and time period is retained each day.',
    '保存考勤':'Save Attendance','按班级批量登记':'Record Attendance by Class',
    '每次最多 100 名在籍学生；任一请假冲突或无效状态都会阻止整批保存，避免部分成功。':'Up to 100 enrolled students per batch. Any leave conflict or invalid status blocks the entire batch to prevent partial saves.',
    '保存本班考勤':'Save Class Attendance','暂无考勤记录':'No attendance records yet',
    '家长请假审批与记录':'Parent Leave Requests & History',
    '班主任仅审批本人负责班级的申请；学校管理员可查看全校审批记录。批准后系统自动生成对应日期的请假考勤，不会覆盖已有考勤。':'Homeroom teachers review requests for their own classes; school administrators can view all school requests. Approved requests create leave attendance records without overwriting existing records.',
    '批准并同步考勤':'Approve & Sync Attendance','暂无家长请假申请。':'No parent leave requests yet.',
    '发布家校通知':'Publish School-to-Home Notice','普通通知':'General Notice','作业提醒':'Assignment Reminder',
    '活动通知':'Event Notice','重要通知':'Important Notice','全校家长':'All School Parents',
    '选择负责班级':'Select Assigned Classes','发布通知':'Publish Notice','暂无家校通知':'No school-to-home notices yet',
    '创建家长账号与绑定邀请':'Create Parent Accounts & Invitations',
    '可创建新家长账号，或复用同一学校已存在的家长账号为多个孩子分别发放邀请码。新账号首次登录必须修改密码。':'Create a new parent account or reuse an existing parent account at the same school to issue separate invitation codes for multiple children. New accounts must change their password at first sign-in.',
    '学校组织与学生账号':'School Organization & Student Accounts',
    '学校数据按租户隔离。先创建学校，再加入教师、关联教师班级，并在确认监护人授权后创建学生独立账号。':'School data is tenant-isolated. Create a school, add teachers, link teacher classes, and create separate student accounts after guardian authorization is verified.',
    '学生初始登录凭据（仅显示本次）':'Student Initial Sign-in Credentials (Shown Once)',
    '请通过学校认可的安全渠道交付。学生首次登录必须修改密码。离开此页面后不会再次显示。':'Deliver credentials through an approved secure channel. Students must change their password at first sign-in. Credentials will not be shown again after leaving this page.',
    '学校租户':'School Tenant','租户运行中':'Tenant Active','教师成员':'Teacher Members',
    '尚未添加教师':'No teachers added yet','添加已有教师账号':'Add Existing Teacher Account',
    '选择教师账号':'Select Teacher Account','学校班级':'School Classes','任课教师':'Subject Teacher',
    '尚未关联教师班级':'No teacher classes linked yet','选择教师班级':'Select Teacher Class',
    '关联时服务端会再次核实班级确实归属于所选教师，不能通过填写其他人的班级 ID 越权。':'The server verifies that the class belongs to the selected teacher. Entering another teacher’s class ID cannot bypass access controls.',
    '学生账号与监护人授权':'Student Accounts & Guardian Authorization','登录账号':'Login Account',
    '· 无授权':'· Not Authorized','暂无学生账号':'No student accounts yet','学生花名册':'Student Roster',
    '学校已依适用法律及校方流程取得监护人对学生账号和在线学习功能的有效授权，并已留存校内证明。平台仅记录授权版本与时间，不收集监护人联系方式。':'The school has obtained valid guardian authorization for student accounts and online learning under applicable law and school procedures, and retained school records. The platform records only the authorization version and time, not guardian contact details.',
    '选择学校或创建学校租户':'Select a School or Create a School Tenant',
    '学校管理端支持教师成员、班级关联、学生账号、授权撤销与密码重置。':'The school admin portal supports teacher membership, class linking, student accounts, authorization revocation, and password resets.',
    '教师已评分： / 。':'Teacher graded: / .','已超过截止时间，不能再提交或修改。':'The deadline has passed. You can no longer submit or edit this assignment.',
    '题型： · 分':'Question type: · points','提交作业':'Submit Assignment','返回学习空间':'Back to Learning Space',
    '· 本周学习计划':'· Weekly Learning Plan','本周任务进度':'Weekly Task Progress','待完成 项':'items to complete',
    '计划根据本人已评分的知识点掌握情况、错题复习状态及已发布学习任务生成。建议仅供学习参考，可按实际情况调整。':'The plan is based on your graded knowledge mastery, mistake review status, and published learning tasks. Suggestions are for learning support and can be adjusted.',
    '参考正确率 % · 已评分记录 次':'Reference accuracy % · graded records',
    '重新打开任务':'Reopen Task','标记为已完成':'Mark as Completed',
    '当前没有可生成的学习任务。教师发布作业并完成评分后，系统会根据实际学习数据生成计划。':'There are no learning tasks to generate yet. Plans will be created from actual learning data after teachers publish and grade assignments.',
    '· 错题复习':'· Mistake Review','· · 仅本人可见':'· Private to You','错题总数':'Total Mistakes',
    '待复习':'Needs Review','复习中':'In Review','已掌握':'Mastered','今日到期':'Due Today',
    '我的答案':'My Answer','题目解析：':'Question Explanation:','我的复习笔记':'My Review Notes',
    '保存笔记':'Save Notes','记一次复习（明日提醒）':'Log Review (Remind Tomorrow)',
    '标记已掌握':'Mark as Mastered','重新加入复习':'Add Back to Review','下次复习：':'Next Review:',
    '当前筛选下没有错题。':'No mistakes match the current filter.',
    '当前最多展示 100 条，请使用状态筛选查看。':'Up to 100 items are shown. Use status filters to view more.',
    'ICP 备案号（登录页最底部显示，点了打开工信部备案查询）':'ICP Registration Number (shown at the bottom of the sign-in page; opens the official registry search)',
    '版权署名（登录页最底部「© 年份 …」，留空 = 系统名称）':'Copyright Attribution (shown at the bottom of the sign-in page; blank = system name)',
    '界面风格 · 全员默认（后台页面 + 孩子电脑锁屏 + 登录页一起换；家长也可以在右上角调色板给自己单独换）':'Default Interface Theme (admin pages, child desktop lock screen, and sign-in page; parents can set their own theme from the top-right palette)',
    '对外地址（孩子电脑、iPad 答题链接、分享链接都用它）':'Public URL (used by child computers, iPad quiz links, and sharing links)',
    '和 CRM 对接':'CRM Integration','✓ 已连通':'✓ Connected','还没填':'Not configured',
    'CRM 地址（同一台服务器时用内部地址，如 http://order-tracker:5000）':'CRM URL (use an internal address if hosted on the same server, e.g. http://order-tracker:5000)',
    '对接密钥（两边要一样；）':'Integration Secret (must match on both systems)',
    '孩子电脑换到新地址':'Move Child Computers to New Address',
    '经旧地址（CRM 转发）同步的电脑，自动改连上面的「对外地址」（电脑端 2.77 及以上；老版本会先自动更新到 2.77）':'Computers synchronized through the old address (CRM relay) will switch to the public URL above. Desktop client 2.77 or later is required; older clients update first.',
    '还在走旧地址':'Still Using Old Address','还没有配对的电脑':'No Paired Computers Yet',
    '修改密码':'Change Password','原密码':'Current Password','新密码（至少 8 位，要有字母和数字）':'New Password (at least 8 characters, including letters and numbers)',
    '再输一次':'Confirm Password','保存新密码':'Save New Password','二次认证（登录时再输认证器动态码）':'Two-factor Authentication (enter an authenticator code at sign-in)',
    '已开启。登录时勾「信任此设备」，30 天内在那台浏览器免动态码。':'Enabled. Select “Trust this device” at sign-in to skip the code on that browser for 30 days.',
    '关闭':'Disable','用认证器 App（Google Authenticator、微软 Authenticator 等）扫下面的码，再输它显示的 6 位数：':'Scan the code below with an authenticator app (such as Google Authenticator or Microsoft Authenticator), then enter the 6-digit code:',
    '扫不了就手动输入密钥：':'If you cannot scan it, enter the key manually:',
    '确认开启':'Confirm Enable','开启后，就算密码泄露，没有你手机上的动态码也登不进来。':'Once enabled, a password alone is not enough to sign in without the code from your phone.',
    '开启二次认证':'Enable Two-factor Authentication','新建账号':'Create Account',
    '账号':'Account','名字':'Name','角色':'Role','权限':'Permissions','来源':'Source',
    '最近登录':'Last Sign-in','全部':'All','停用':'Disabled','编辑':'Edit',
    '让教学、学习与管理井然有序':'Bring teaching, learning, and administration together',
    '选择业务系统进入独立工作空间。账号、角色、学校租户和数据访问均由服务端授权。':'Choose a workspace. Accounts, roles, school tenants, and data access are authorized by the server.',
    '我的应用':'My Apps','按当前账号角色与业务权限展示可访问系统':'Apps available to your account and role',
    '个已开放':'available','教学业务系统':'Teaching System','班级教学、AI 备课、智能出题、作业管理、教学数据分析和学校班级作业发布。':'Classroom teaching, AI lesson planning, question generation, assignments, learning analytics, and school class publishing.',
    '进入工作台 →':'Open Workspace →','真实业务已启用':'Live business features enabled',
    '学校租户、教师成员、班级、学生账号、作业发布与提交评分管理。':'Manage school tenants, teachers, classes, student accounts, assignments, submissions, and grading.',
    '学校管理系统':'School Administration','进入学校管理 →':'Open School Admin →',
    '学习记录、家庭答题、错题、单元测、学习资料及学习报表。':'Learning records, family quizzes, mistakes, unit tests, learning materials, and reports.',
    '学习管理系统':'Learning Management','进入系统 →':'Open System →',
    '班级宠物、成长激励、积分兑换、小卖部与成长报表。':'Class pets, motivation, points and rewards, pet shop, and growth reports.',
    '成长激励系统':'Growth & Rewards','试卷识别、智能评分、阅卷记录与教师人工复核。':'Paper recognition, AI scoring, grading records, and teacher review.',
    '智能阅卷系统':'AI Grading System','学校和学生业务使用独立账号关系与 MySQL 租户隔离；学生账号不能进入教师工作台，教师不能读取其他学校未授权的班级或学生数据。':'School and student data use separate account relationships and MySQL tenant isolation. Students cannot access teacher workspaces, and teachers cannot access unauthorized school data.',
    '· 教师工作台':'· Teacher Workspace','教学数据、班级动态与待办事项集中查看。统计周期：':'View teaching data, class activity, and pending tasks in one place. Reporting period:',
    '学校作业 · 待批改中心':'School Assignments · Grading Queue',
    '只显示本人负责的有效学校班级作业；统计来自真实学生提交记录':'Only assignments from your active school classes are shown. Statistics come from actual student submissions.',
    '待批改':'Awaiting Grading','已过截止时间':'Past Due','已批改':'Graded','已提交':'Submitted',
    '进入阅卷':'Open Grading','目前没有待处理的学校作业提交。学生提交作业后会自动出现在这里。':'There are no school submissions waiting for review. Student submissions will appear here automatically.',
    '班级学情干预建议':'Class Learning Support Insights',
    '只展示至少 5 名已评分学生的匿名班级/学科汇总，不显示个人成绩或姓名。':'Only anonymized class and subject summaries with at least five graded students are shown. No individual names or scores are displayed.',
    '查看学情建议':'View Learning Insights','我的班级':'My Classes','在册学生':'Enrolled Students',
    '学生当前积分合计':'Total Student Points','待处理兑换':'Pending Redemptions',
    '近 7 天教学活动':'Teaching Activity · Last 7 Days','按当前账号的数据记录统计，不含其他教师数据':'Based on this account’s records only; other teachers’ data is excluded.',
    '实时数据':'Live Data','积分净变化':'Net Points Change','有效评价次数':'Valid Evaluations',
    '有效评价':'Valid Evaluations','阅卷记录':'Grading Records','AI 调用':'AI Calls',
    '智能待办与提醒':'Smart Tasks & Reminders','根据真实业务状态自动整理':'Automatically organized from live business status',
    '班级与积分':'Classes & Points','管理班级':'Manage Classes','· 名学生':' students',
    '当前账号尚无班级数据。创建班级后，这里会自动展示真实统计。':'No class data is available for this account yet. Real statistics will appear after you create a class.',
    '最近积分动态':'Recent Points Activity','学生 / 班级':'Student / Class','变化':'Change','时间':'Time',
    '暂无积分流水记录。':'No points transactions yet.',
    '隐私提示：本工作台仅显示当前登录账号有权访问的数据；趋势图按日汇总，不公开学生个人排名。':'Privacy: This workspace only displays data your account is authorized to access. Charts are aggregated by day and do not publish individual student rankings.',
    '学校租户、教师成员、班级、学生账号和教学作业统一管理。':'Manage school tenants, teacher members, classes, student accounts, and assignments.',
    '创建学校':'Create School','我的学校':'My Schools','只显示当前账号有权管理或参与的学校':'Only schools this account is authorized to manage or participate in are shown.',
    '正常':'Normal','学校编号：':'School ID:','进入学校管理':'Open School Admin','暂无学校':'No schools yet',
    '管理员可以创建学校，学校管理员可以在这里查看所属学校。':'Administrators can create schools. School administrators can view their assigned schools here.',
    '你好，':'Hello, ','· · 学号':' · Student ID','已发布作业':'Published Assignments',
    '教师已评分':'Teacher Graded','已评分平均完成率':'Average Completion Rate (Graded)',
    '学科表现':'Subject Performance','份已评分':'graded','本周个性化学习计划':'Personalized Learning Plan · This Week',
    '根据本人已评分知识点和待复习错题生成，每周自动整理。':'Generated from your graded knowledge points and mistakes due for review; refreshed weekly.',
    '查看并完成计划（/）':'View and Complete Plan (/)',
    '知识点掌握分析':'Knowledge Mastery Analysis','个需加强':'to improve',
    '基于教师已评分的客观题记录进行规则化分析。掌握等级至少需要 3 次记录；趋势至少需要 6 次记录，不以少量样本给出确定结论。':'Based on teacher-graded objective questions. At least 3 records are required for a mastery level and 6 for a trend; small samples are not treated as conclusive.',
    '掌握较好':'Good Mastery','基本掌握':'Basic Mastery','数据积累中':'Collecting Data','需巩固':'Needs Review',
    '智能复习建议':'Smart Review Suggestions',
    '目前还没有足够的已评分客观题知识点数据。教师发布作业时添加知识点标签后，这里会逐步形成学习分析。':'There is not enough graded objective-question data yet. Learning insights will build as teachers add knowledge-point tags to assignments.',
    '我的错题本':'My Mistake Book','道可归档错题':' mistakes ready to archive','进入错题复习':'Review Mistakes',
    '已评分客观题自动归档；可记录复习进度、个人笔记和掌握状态。':'Graded objective questions are archived automatically. Track review progress, notes, and mastery.',
    '解析：':'Explanation:','最近评分与老师反馈':'Recent Scores & Teacher Feedback',
    '学习工具':'Learning Tools','查看考试成绩与持续复习错题。':'View exam results and keep reviewing mistakes.',
    '考试成绩':'Exam Results','我的作业':'My Assignments','查看老师发布的作业，按时完成并提交。':'View assignments from your teacher, complete them, and submit on time.',
    '份作业':' assignments','教师评分：':'Teacher Score:','查看作业 /':'View Assignment /',
    '暂时没有新作业':'No new assignments yet','老师发布作业后会显示在这里。':'Assignments will appear here when your teacher publishes them.',
    '在这里查看已通过学校审核绑定的孩子、作业进度和教师反馈。':'View children linked through school approval, assignment progress, and teacher feedback.',
    '绑定孩子':'Link a Child','请输入学校发放给当前家长账号的一次性邀请码。邀请码 7 天有效，提交后需学校管理员审核。':'Enter the one-time invitation code issued by the school for this parent account. Codes expire after 7 days and require school administrator approval.',
    '提交绑定申请':'Submit Link Request','家校通知':'School Notifications','条未读':' unread','已读':'Read',
    '标记已读':'Mark as Read','等待学校审核':'Awaiting School Approval','已授权孩子':'Linked Children',
    '学校已审核':'School Approved','考试成绩报告':'Exam Results Report',
    '只展示学校正式发布的成绩；每名孩子的成绩仅对已审核绑定的家长账号开放。':'Only officially published school results are shown. Each child’s results are available only to approved linked parent accounts.',
    '查看已发布考试成绩':'View Published Exam Results','已提交作业':'Assignments Submitted',
    '已评分作业':'Assignments Graded','作业进度':'Assignment Progress','教师评语：':'Teacher Feedback:',
    '目前没有已发布作业。':'There are no published assignments yet.','近 30 天考勤':'Attendance · Last 30 Days',
    '迟到':'Late','缺勤':'Absent','请假':'Leave','学校尚未登记考勤。':'The school has not recorded attendance yet.',
    '家长请假申请':'Parent Leave Request',
    '可为已绑定孩子提交今天起 180 天内的请假申请，单次最多 30 天。请简要填写原因，避免填写不必要的健康隐私信息。':'Submit leave requests for linked children up to 180 days in advance, for up to 30 days at a time. Briefly state the reason and avoid unnecessary health details.',
    '开始日期':'Start Date','结束日期':'End Date','请假时段':'Leave Period','全天':'All Day',
    '上午':'Morning','下午':'Afternoon','请假类型':'Leave Type','身体不适':'Feeling Unwell',
    '个人事务':'Personal Matter','家庭事务':'Family Matter','其他':'Other','提交请假申请':'Submit Leave Request',
    '请假申请记录':'Leave Request History','审批说明：':'Approval Notes:','撤回申请':'Withdraw Request',
    '暂无请假申请。':'No leave requests yet.','最近教师反馈':'Recent Teacher Feedback',
    '尚未绑定孩子':'No Child Linked Yet',
    '学校管理员创建家长账号并发放邀请码后，在上方提交绑定申请。审核通过后即可查看孩子的学习信息。':'After the school administrator creates a parent account and issues an invitation code, submit a link request above. Once approved, you can view your child’s learning information.',
    '集中管理平台基础设置、账号权限、AI 服务、发布状态与安全审计。各管理项仍由独立权限路由保护。':'Manage platform settings, account permissions, AI services, release status, and security audits. Each area remains protected by its own permission checks.',
    '系统基础设置':'System Settings','平台名称、时区、公共地址、基础运行参数与系统集成配置。':'Configure platform name, time zone, public URL, runtime parameters, and integrations.',
    '打开系统设置 →':'Open System Settings →','品牌与站点信息':'Brand & Site Information',
    '独立品牌名称、网站展示信息、备案与版权配置。':'Configure brand name, website information, registration, and copyright.',
    '管理品牌配置 →':'Manage Brand Settings →','账号与权限中心':'Accounts & Permissions Center',
    '账号状态、角色权限与业务模块访问控制。':'Manage account status, role permissions, and access to business modules.',
    '配置权限 →':'Configure Permissions →','管理账号 →':'Manage Accounts →',
    '学校与学生业务':'School & Student Operations','管理学校租户、学校管理员、教师成员、班级、学生账号和作业交付。':'Manage school tenants, school administrators, teacher members, classes, student accounts, and assignment delivery.',
    '进入学校管理中心 →':'Open School Administration →','AI 服务与用量':'AI Services & Usage',
    '查看模型调用量、Token 消耗、服务来源与费用统计。':'View model calls, token consumption, service sources, and cost statistics.',
    '查看 AI 用量 →':'View AI Usage →','客户端与发布管理':'Client & Release Management',
    '管理发布说明、Windows 与 Chrome 客户端发布文件状态。':'Manage release notes and Windows and Chrome client release files.',
    '管理客户端发布 →':'Manage Client Releases →','查看发布状态 →':'View Release Status →',
    '系统健康与安全':'System Health & Security','检查数据库连接、运行环境、会话安全、客户端文件与备份状态。':'Check database connectivity, runtime environment, session security, client files, and backup status.',
    '查看健康报告 →':'View Health Report →','安全审计日志':'Security Audit Log',
    '查询管理员与用户关键操作记录，支持关键词检索。':'Search key actions performed by administrators and users.',
    '查看操作日志 →':'View Audit Log →','通知与待办':'Notifications & Tasks',
    '查看系统提醒、待处理事项和业务通知。':'View system alerts, pending tasks, and business notifications.',
    '查看提醒 →':'View Notifications →',
    '安全原则：管理中心只提供导航，不绕过各模块已有的管理员校验、权限检查、CSRF 与审计机制。':'Security principle: This center provides navigation only. It does not bypass administrator checks, permissions, CSRF protection, or audit controls.',
    'Chrome 插件连接':'Chrome Extension Connection',
    '令牌仅在生成时显示一次。请只在可信设备中保存；泄露后立即撤销并重新生成。':'The token is shown only once. Store it only on trusted devices. Revoke and regenerate it immediately if exposed.',
    '生成插件访问令牌':'Generate Extension Access Token','API 地址：/api/grade':'API endpoint: /api/grade',
    '成绩上传：/api/scores':'Score upload: /api/scores','阅卷运行状态':'Grading Status',
    '默认模式：人工确认':'Default mode: Manual confirmation',
    '真实 AI 判分服务尚需配置并完成验收。未配置时 API 会明确返回 503，不会生成模拟分数或自动提交。':'The live AI scoring service still requires configuration and acceptance testing. Until configured, the API returns 503 and will not generate mock scores or submit automatically.',
    '撤销当前插件令牌':'Revoke Current Extension Token','最近阅卷成绩 · 人工复核':'Recent Grading Results · Manual Review',
    'AI 分数仅作辅助参考。具备复核权限的教师可修改最终分数，所有修改均记录审计日志。':'AI scores are for reference only. Teachers with review permission can adjust final scores; all changes are audited.',
    '试卷识别、智能评分、阅卷记录与教师人工复核。':'Paper recognition, AI scoring, grading records, and teacher review.',
    '爸爸妈妈登录':'Parent Sign-in','看看孩子今天答了几题、打了哪些卡、宠物饿没饿 👀':'See how many questions your child answered, which tasks they completed, and how their pet is doing.',
    '家长账号':'Parent Account','我已阅读并同意':'I have read and agree to the',
    '进入家庭答题':'Enter Family Learning','忘记密码：请家里的管理员在「系统 → 账号管理」里重设。':'Forgot your password? Ask your family administrator to reset it under System → Account Management.'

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