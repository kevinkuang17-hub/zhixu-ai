# -*- coding: utf-8 -*-
# ★ 本文件由 LockQuiz 电脑端 textbooks.py 原样同步（只改了 import 名）—— 网页版答题（iPad/手机）服务端出题用。
#   题库/出题/判题/解题过程的口径以电脑端为准：改动请在电脑端改，再用 tools/lq_sync_engine.py 同步过来，不要只改这一份。
"""教材目录（2026-09-25 现场：「老师说今天学到 P6，题目就从 P6 之前的出，再加 P7 预习；家长可以设置」）。

每本书：版本、科目、年级、册，按目录录入每个单元（语文按课）的**起始页**和它对应的题型。
家长设「学到第 P 页、预习 N 页」→ 起始页 ≤ P 的单元是「学过的」（出复习题），
起始页落在 P+1 ~ P+N 的单元是「预习」（少量出、标「预习」、答错不扣分）。

★ 页码全部按家长 2026-09-25 拍的目录页录入（三年级上册）：
  · 数学：人民教育出版社 2025 年 6 月第 1 版（新版，第一单元是「观察物体」）
  · 英语：人民教育出版社（PEP）2024 年 7 月第 1 版 —— 单词按书后单元词汇表（第 83 页）与总词汇表（第 86～88 页）录入，
    每个词带页码（按页码分到单元：U1 2～13、U2 14～25、U3 26～37、U4 38～49、U5 50～61、U6 62～73）；
    orange 第 41 页是「橙子」（U4）、第 52 页是「橙红色」（U5）；句子按常用表达法（第 89～90 页）
  · 语文：统编版 2025 年 6 月第 1 版 —— 写字表第 112～113 页全部 250 字按课录入（拼音按标准读音配，多音字标 * 不出单字读音题）；
    词语表第 114～116 页里的多音字做「在这个词里读什么」题（词语里读音是确定的）
★ 与网页后台 lq_textbooks.py 同一份（tools/lq_sync_engine.py 同步），改这里再同步过去。
"""

BOOKS = {
    "pep2025-math-3a": {
        "title": "人教版 数学 三年级上册（2025 新版）", "subject": "数学", "grade": "三年级", "term": "上",
        "units": [
            {"key": "m1", "title": "一 观察物体", "page": 1, "topics": ["observe"]},
            {"key": "m2", "title": "二 混合运算", "page": 6, "topics": ["mixed_ops"]},
            {"key": "m3", "title": "三 毫米、分米和千米", "page": 20, "topics": ["len_units"]},
            {"key": "m3x", "title": "综合实践 曹冲称象的故事（质量单位）", "page": 31, "topics": ["mass_units"]},
            {"key": "m4", "title": "四 多位数乘一位数", "page": 39, "topics": ["mul_oral", "mul1", "estimate"]},
            {"key": "m4x", "title": "综合实践 数字编码", "page": 57, "topics": ["code"]},
            {"key": "m5", "title": "五 线和角", "page": 61, "topics": ["lines", "angles"]},
            {"key": "m6", "title": "六 分数的初步认识", "page": 73, "topics": ["frac_meaning", "frac_compare", "frac_addsub"]},
            {"key": "m7", "title": "七 复习与关联", "page": 92, "topics": ["review"]},
        ],
    },
    "pep2024-eng-3a": {
        "title": "人教 PEP 英语 三年级上册（2024 版）", "subject": "英语", "grade": "三年级", "term": "上",
        "units": [
            {"key": "e1", "title": "Unit 1 Making friends", "page": 2, "topics": ["en_words", "en_sents"],
             "words": "name=名字@4;nice=令人愉快的；友好的@4;ear=耳朵@5;hand=手@5;eye=眼睛@5;mouth=嘴@5;arm=胳膊@5;"
                      "can=可以@7;share=分享@7;smile=微笑；笑@8;listen=听；倾听@8;help=帮助@8;say=说；讲@9;friend=朋友@9;good=好的@9", "sents": [("Hello! I'm Mike Black.", '你好！我是迈克·布莱克。'), ('Hi! My name is Wu Binbin.', '嗨！我叫吴斌斌。'), ('Nice to meet you.', '见到你很高兴。'), ('Nice to meet you too.', '见到你（我）也很高兴。'), ('Oh no!', '噢，不！'), ("It's OK, Chen Jie.", '没关系，陈杰。'), ('Hey, Sarah! We can share.', '嘿，萨拉！我们可以分享。'), ('Thanks, Sarah.', '谢谢，萨拉。'), ('I am nice to my friends.', '我对我的朋友们很好。')]},
            {"key": "e2", "title": "Unit 2 Different families", "page": 14, "topics": ["en_words", "en_sents"],
             "words": "mum=（口语）妈妈@16;dad=（口语）爸爸；爹爹@16;grandma=奶奶；姥姥@16;grandpa=爷爷；姥爷@16;"
                      "grandfather=（外）祖父；爷爷；姥爷；外公@17;grandmother=（外）祖母；奶奶；姥姥；外婆@17;mother=母亲；妈妈@17;"
                      "father=父亲；爸爸@17;me=我@17;sister=姐；妹@17;family=家；家庭@17;have=有@19;big=大的@19;"
                      "cousin=堂（表）兄弟；堂（表）姐妹@19;brother=哥；弟@19;baby=婴儿@20;uncle=伯父；叔父；舅父；姑父；姨父@20;"
                      "aunt=伯母；婶母；舅母；姑母；姨母@20;small=小的@21", "sents": [('This is my grandma.', '这是我的奶奶。'), ('Look! This is my family.', '看！这是我的家庭。'), ('Is that your brother?', '那是你弟弟吗？'), ('Yes, it is.', '对，是的。'), ('They love each other.', '他们相互关爱。')]},
            {"key": "e3", "title": "Unit 3 Our animal friends", "page": 26, "topics": ["en_words", "en_sents"],
             "words": "like=喜欢@28;dog=狗@28;pet=宠物@28;cat=猫@28;fish=鱼；鱼肉@29;bird=鸟@29;rabbit=兔@29;cute=可爱的@31;fox=狐狸@31;go=去；走@31;Miss=（对女教师的称呼）老师；女士@31;panda=大熊猫@31;red panda=小熊猫@31;zoo=动物园@31;lion=狮；狮子@32;elephant=大象@32;monkey=猴子@32;tiger=老虎@32;animal=动物@33;fast=快的@33;giraffe=长颈鹿@33;tall=高的@33", "sents": [('Good morning, Mike!', '早上好，迈克！'), ('Good morning! Come in.', '早上好！进来吧。'), ('Do you have a pet?', '你有宠物吗？'), ("No, I don't.", '不，我没有。'), ('Yes, I do. I have a cat.', '是的，我有。我有一只猫。'), ("Let's go to the zoo!", '我们一起去动物园吧！'), ('Great!', '太好了！'), ("What's this?", '这是什么？'), ("It's a fox.", '是只狐狸。'), ("Miss White, what's that?", '怀特老师，那是什么？'), ("It's a red panda.", '是只小熊猫。')]},
            {"key": "e4", "title": "Unit 4 Plants around us", "page": 38, "topics": ["en_words", "en_sents"],
             "words": "air=空气@40;apple=苹果@40;banana=香蕉@40;farm=农场@40;grape=葡萄@41;orange=橙子；柑橘@41;flower=花；花朵@43;garden=花园@43;grass=草；草地@43;need=需要@43;new=新的@43;plant=种植；植物@43;school=学校@43;tree=树@43;water=给……浇水；水@43;sun=阳光；太阳@44;give=给@45;them=它们；他们；她们@45;us=我们@45", "sents": [('Mike, do you like apples?', '迈克，你喜欢苹果吗？'), ('Yes, I do. And you?', '是的，我喜欢。你呢？'), ('Do you like the farm?', '你们喜欢农场吗？'), ('I like the fresh air.', '我喜欢新鲜的空气。'), ('We can plant new trees.', '我们可以新种些树。'), ('Plants can give us many things.', '植物能为我们提供很多东西。'), ('Use again!', '再次利用！'), ('Be careful!', '小心！')]},
            {"key": "e5", "title": "Unit 5 The colourful world", "page": 50, "topics": ["en_words", "en_sents"],
             "words": "blue=蓝色；蓝色的@52;colour=颜色@52;green=绿色；绿色的@52;make=使出现；做@52;purple=紫色；紫色的@52;red=红色；红色的@52;orange=橙红色；橙红色的@52;bear=熊@53;brown=棕色；棕色的@53;duck=鸭@53;sea=海；海洋@53;yellow=黄色；黄色的@53;draw=画@55;pink=粉色；粉色的@55;some=一些@55;black=黑色；黑色的@56;white=白色；白色的@56", "sents": [('What colour is it?', '它是什么颜色？'), ("It's orange.", '它是橙红色。'), ('Red and blue make purple.', '红色加蓝色是紫色。'), ('What colours do you like?', '你喜欢什么颜色？'), ('I like red and pink.', '我喜欢红色和粉色。'), ("Let's draw some purple and brown birds.", '我们一起画一些紫色和棕色的鸟吧。')]},
            {"key": "e6", "title": "Unit 6 Useful numbers", "page": 62, "topics": ["en_words", "en_sents"],
             "words": "five=五@64;old=（多少）岁；年纪；旧的@64;year=年纪；年@64;four=四@65;one=一@65;three=三@65;two=二@65;six=六@67;ten=十@67;eight=八@68;nine=九@68;seven=七@68;cake=蛋糕@69;cut=切块@69;eat=吃@69;o'clock=……点钟@69", "sents": [('How old are you?', '你几岁了？'), ("I'm five years old.", '我五岁了。'), ('Me too.', '我也是。'), ('How many apples?', '几个苹果？'), ("Great! Let's go to the shop!", '好极了！我们一起去商店吧！'), ("That's ten yuan, please.", '（共）十元，谢谢。'), ('Here you are.', '给您。'), ("It's seven o'clock. Hurry!", '七点了。快点！'), ('Happy birthday!', '生日快乐！'), ('Oh, one more cut for the dog.', '噢，再切一块给小狗。')]},
            {"key": "e7", "title": "Revision Being a good guest", "page": 74, "topics": ["review"]},
        ],
    },
    "tongbian2025-cn-3a": {
        "title": "统编版 语文 三年级上册（2025 版）", "subject": "语文", "grade": "三年级", "term": "上",
        "units": [
            {"key": "c1", "reads": [('学校', '校', 'xiào', ['jiào'])], "chars": "坡pō 球qiú 招zhāo 呼hū 飘piāo 扬yáng 读dú 热rè 闹nào 粗cū 壮zhuàng 洁jié", "title": "1 大青树下的小学", "page": 2, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《大青树下的小学》写的是我国哪里的一所小学？", "西南边疆", ["东北平原", "东部海边", "北京城里"])]},
            {"key": "c2", "reads": [('觉得', '觉', 'jué', ['jiào'])], "chars": "轰hōng 湿shī 润rùn 笛dí 狂kuáng 功gōng 罚fá 互hù 碰pèng 黄huáng 急jí", "title": "2 花的学校", "page": 5, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《花的学校》的作者是？", "泰戈尔", ["安徒生", "格林", "叶圣陶"])]},
            {"key": "c3", "title": "3 不懂就要问", "page": 7, "topics": ["cn_facts"],
             "facts": [("《不懂就要问》讲的是谁小时候的故事？", "孙中山", ["司马光", "童第周", "毛泽东"])]},
            {"key": "c4", "chars": "庭tíng 相*xiāng 未wèi 寒hán 径jìng 斜*xié 枫fēng 霜shuāng 挑*tiǎo 深shēn 落*luò", "title": "4 古诗三首（望洞庭 / 山行 / 夜书所见）", "page": 14, "topics": ["cn_poems", "cn_chars"],
             "poems": [("望洞庭", "刘禹锡", "湖光秋月两相和|潭面无风镜未磨|遥望洞庭山水翠|白银盘里一青螺"),
                       ("山行", "杜牧", "远上寒山石径斜|白云生处有人家|停车坐爱枫林晚|霜叶红于二月花"),
                       ("夜书所见", "叶绍翁", "萧萧梧叶送寒声|江上秋风动客情|知有儿童挑促织|夜深篱落一灯明")]},
            {"key": "c5", "reads": [('落叶', '落', 'luò', ['là', 'lào']), ('尽头', '尽', 'jìn', ['jǐn'])], "chars": "朗lǎng 晶jīng 珠zhū 粘*zhān 印yìn 案àn 展zhǎn 列liè 规guī 则zé 凌líng 乱luàn", "title": "5 铺满金色巴掌的水泥道", "page": 16, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《铺满金色巴掌的水泥道》里的「金色巴掌」指的是什么？", "梧桐树的落叶", ["小朋友的手", "金色的花", "阳光"])]},
            {"key": "c6", "chars": "凉liáng 杏xìng 枚méi 邮yóu 票piào 爽shuǎng 挤jǐ 争zhēng 菊jú 频pín 勾gōu 挖wā 油yóu", "title": "6 秋天的雨", "page": 19, "topics": ["cn_facts", "cn_chars"],
             "facts": [("《秋天的雨》开头把秋天的雨比作什么，打开了秋天的大门？", "一把钥匙", ["一把伞", "一扇窗", "一幅画"])]},
            {"key": "c8", "reads": [('漂亮', '漂', 'piào', ['piāo', 'piǎo'])], "chars": "屋wū 板bǎn 准zhǔn 备bèi 等děng 暴bào 哦*ó 钻*zuān 爬pá 漂*piào 晒shài", "title": "8 总也倒不了的老屋", "page": 28, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《总也倒不了的老屋》里，第一个请老屋再站几天的是谁？", "小猫", ["老母鸡", "小蜘蛛", "小狗"]),
                       ("老屋先后帮助了哪几个小动物？", "小猫、老母鸡、小蜘蛛", ["小狗、小猫、小鸟", "小兔、小鸭、小猫", "老鼠、青蛙、蚂蚁"])]},
            {"key": "c9", "title": "9 犟龟", "page": 32, "topics": ["cn_facts"],
             "facts": [("《犟龟》里，乌龟坚持要去参加谁的婚礼？", "狮王二十八世", ["老虎大王", "熊猫先生", "大象国王"])]},
            {"key": "y3", "reads": [('车轴', '轴', 'zhóu', ['zhòu'])], "chars": "恒héng 圣shèng 萌méng 妥tuǒ 轴*zhóu 阁gé 培péi 厘lí", "title": "第三单元 语文园地", "page": 43, "topics": ["cn_chars", "cn_reads"]},
            {"key": "c11", "reads": [('得到', '得', 'dé', ['de', 'děi']), ('要是', '要', 'yào', ['yāo'])], "chars": "葫hú 芦lú 错cuò 普pǔ 宫gōng 肯kěn 冒mào 式shì 怜lián", "title": "11 宝葫芦的秘密（节选）", "page": 46, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《宝葫芦的秘密》的主人公叫什么名字？", "王葆", ["王小二", "小兵张嘎", "马小跳"]),
                       ("《宝葫芦的秘密》的作者是？", "张天翼", ["叶圣陶", "冰心", "老舍"])]},
            {"key": "c12", "reads": [('尾巴', '尾', 'wěi', ['yǐ'])], "chars": "旅lǚ 另lìng 睛jīng 及jí 卷*juǎn 救jiù 命mìng 尾*wěi 齿chǐ 胃wèi 管guǎn 刚gāng 咬yǎo", "title": "12 在牛肚子里旅行", "page": 49, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《在牛肚子里旅行》中，红头是一只什么？", "蟋蟀", ["蚂蚁", "蝴蝶", "青蛙"]),
                       ("红头能从牛肚子里出来，是因为牛有几个胃、会反刍？", "四个", ["一个", "两个", "三个"])]},
            {"key": "c13", "title": "13 一块奶酪", "page": 52, "topics": ["cn_facts"],
             "facts": [("《一块奶酪》讲的是谁搬运奶酪的故事？", "蚂蚁队长和蚂蚁们", ["小老鼠", "小猫咪", "小鸟"])]},
            {"key": "y4", "reads": [('占领', '占', 'zhàn', ['zhān'])], "chars": "申shēn 介jiè 绍shào 宗zōng 旨zhǐ 占*zhàn 乏fá", "title": "第四单元 语文园地", "page": 55, "topics": ["cn_chars", "cn_reads"]},
            {"key": "c14", "reads": [('母亲', '亲', 'qīn', ['qìng']), ('静悄悄', '悄', 'qiāo', ['qiǎo'])], "chars": "搭dā 亲*qīn 祖zǔ 披pī 摇yáo 停tíng 羽yǔ 翠cuì 蓝lán 静jìng 悄*qiāo 吞tūn 捕bǔ", "title": "14 搭船的鸟", "page": 60, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《搭船的鸟》里，搭船的是一只什么鸟？", "翠鸟", ["麻雀", "燕子", "喜鹊"])]},
            {"key": "c15", "reads": [('盛开', '盛', 'shèng', ['chéng']), ('使劲', '劲', 'jìn', ['jìng'])], "chars": "蒲pú 英yīng 盛*shèng 耍shuǎ 使shǐ 劲*jìn 脸liǎn 欠qiàn 朝*cháo 钓diào 察chá 拢lǒng 喜xǐ", "title": "15 金色的草地", "page": 62, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《金色的草地》中，草地会变颜色，是因为什么花的开合？", "蒲公英", ["向日葵", "菊花", "牵牛花"])]},
            {"key": "c16", "chars": "景jǐng 优yōu 淡dàn 浅qiǎn 底dǐ 岩yán 鹿lù 划*huá 布bù 茂mào 密mì 厚hòu 料liào", "title": "16 富饶的西沙群岛", "page": 70, "topics": ["cn_facts", "cn_chars"],
             "facts": [("西沙群岛位于哪片海？", "南海", ["东海", "黄海", "渤海"])]},
            {"key": "c17", "reads": [('朝阳', '朝', 'zhāo', ['cháo']), ('贝壳', '壳', 'ké', ['qiào'])], "chars": "滨bīn 棕zōng 帆fān 灰huī 跟gēn 渔yú 壳*ké 睬cǎi 院yuàn 透tòu 除chú 踩cǎi", "title": "17 海滨小城", "page": 73, "topics": ["cn_chars", "cn_reads"]},
            {"key": "c18", "chars": '抽chōu 封fēng 严yán 挡*dǎng 坛tán 显xiǎn 苍cāng 药yào 材cái 软ruǎn 刮guā 捉zhuō', "title": "18 美丽的小兴安岭", "page": 75, "topics": ["cn_facts", "cn_chars"],
             "facts": [("小兴安岭在我国的哪个方向？", "东北", ["西南", "东南", "西北"])]},
            {"key": "c19", "title": "19 香港，璀璨的明珠", "page": 78, "topics": ["cn_facts"],
             "facts": [("香港常被人们称为什么？", "东方之珠", ["春城", "冰城", "雾都"])]},
            {"key": "c20", "chars": '返fǎn 望wàng 断duàn 楚chǔ 至zhì 岸àn 孤gū 饮*yǐn 亦yì 欲yù 抹*mǒ 宜yí', "title": "20 古诗三首（鹿柴 / 望天门山 / 饮湖上初晴后雨）", "page": 84, "topics": ["cn_poems", "cn_chars"],
             "poems": [("鹿柴", "王维", "空山不见人|但闻人语响|返景入深林|复照青苔上"),
                       ("望天门山", "李白", "天门中断楚江开|碧水东流至此回|两岸青山相对出|孤帆一片日边来"),
                       ("饮湖上初晴后雨", "苏轼", "水光潋滟晴方好|山色空蒙雨亦奇|欲把西湖比西子|淡妆浓抹总相宜")]},
            {"key": "c21", "reads": [('音乐家', '乐', 'yuè', ['lè']), ('乐器', '乐', 'yuè', ['lè'])], "chars": '妙miào 奏zòu 琴qín 柔róu 感gǎn 充chōng 威wēi 器qì 汇huì 鸣míng 塘táng', "title": "21 大自然的声音", "page": 86, "topics": ["cn_chars", "cn_reads"]},
            {"key": "c22", "reads": [('倒映', '倒', 'dào', ['dǎo']), ('奥秘', '秘', 'mì', ['bì'])], "chars": '虾*xiā 昆kūn 仅*jǐn 序xù 荣róng 枯kū 姿zī 态tài 刺*cì 梨lí 部bù 奥ào 秘*mì', "title": "22 读不完的大书", "page": 89, "topics": ["cn_chars", "cn_reads"]},
            {"key": "y7", "chars": '螺luó 螃páng 蟹xiè 鲤lǐ 鲫jì 鲨shā', "title": "第七单元 语文园地", "page": 93, "topics": ["cn_chars"]},
            {"key": "c23", "chars": '司sī 登dēng 跌diē 皆jiē 弃qì 持chí 击jī', "title": "23 司马光", "page": 96, "topics": ["cn_poems", "cn_facts", "cn_chars"],
             "poems": [("司马光", "文言文", "群儿戏于庭|一儿登瓮|足跌没水中|众皆弃去|光持石击瓮破之|水迸|儿得活")],
             "facts": [("「众皆弃去」的意思是？", "其他的小孩都跑掉了", ["大家都去救人", "大家都在哭", "大家都去叫大人"]),
                       ("司马光是用什么办法救出落水的小伙伴的？", "用石头砸破水缸", ["跳进缸里拉人", "去叫大人", "用绳子拉"])]},
            {"key": "c24", "reads": [('兴奋', '兴', 'xīng', ['xìng']), ('难得', '难', 'nán', ['nàn'])], "chars": '念niàn 差*chà 考kǎo 试shì 均jūn 退tuì 努nǔ 单*dān 留liú 度*dù 奋fèn', "title": "24 一定要争气", "page": 97, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《一定要争气》写的是哪位科学家的故事？", "童第周", ["钱学森", "袁隆平", "华罗庚"])]},
            {"key": "c25", "reads": [('当头一棒', '当', 'dāng', ['dàng'])], "chars": '棒bàng 伤shāng 陆*lù 血*xuè 取qǔ 盘pán 匆cōng 医yī 迅xùn 速sù 夺duó 秒miǎo', "title": "25 手术台就是阵地", "page": 100, "topics": ["cn_facts", "cn_chars", "cn_reads"],
             "facts": [("《手术台就是阵地》写的是哪位医生？", "白求恩", ["李时珍", "华佗", "孙思邈"])]},
            {"key": "c26", "title": "26 一个粗瓷大碗", "page": 103, "topics": ["cn_facts"],
             "facts": [("《一个粗瓷大碗》写的是哪位革命英雄？", "赵一曼", ["刘胡兰", "雷锋", "黄继光"])]},
            {"key": "y8", "chars": '睁zhēng 眨zhǎ 瞪dèng 瞅chǒu 怒nù 眶kuàng 呆dāi 睹dǔ', "title": "第八单元 语文园地", "page": 107, "topics": ["cn_chars"]},
        ],
    },
}

TERM_OF = {"上": "上册", "下": "下册"}

# 内置题型（导入其他版本的目录时，「内置题型」一栏填这些键；不填就只出导入的单元题目）
TOPIC_NAMES = {
    "observe": "观察物体", "mixed_ops": "混合运算（含括号、先乘除后加减）", "len_units": "长度单位（毫米/厘米/分米/米/千米）",
    "mass_units": "质量单位（克/千克/吨）", "mul_oral": "整十整百整千乘一位数口算", "mul1": "多位数乘一位数",
    "estimate": "乘法估算", "code": "数字编码（邮编/身份证）", "lines": "线段、射线、直线", "angles": "角（锐角/直角/钝角）",
    "frac_meaning": "分数的意义与读法", "frac_compare": "分数比大小", "frac_addsub": "同分母分数加减",
    # ★ 2026-09-28 三年级下册（人教版）：答案全部由程序算
    "position": "位置与方向（八个方向）", "div_oral": "口算除法（整十整百除以一位数）", "div1": "除数是一位数的除法（含余数）",
    "div_estimate": "除法估算", "mul2_oral": "两位数乘整十数口算", "mul2": "两位数乘两位数", "area": "面积（长方形/正方形、面积单位）",
    "ymd": "年、月、日（大小月、平闰年、24 时计时法）", "decimal": "小数的初步认识（读写、比大小、一位小数加减）",
    "stats": "复式统计（读表计算）", "combine": "搭配（简单排列组合）",
    "en_words": "英语单词（单元里要有 words）", "cn_poems": "古诗/文言文背诵（单元里要有 poems）",
    "cn_facts": "课文常识选择题（单元里要有 facts）", "cn_chars": "生字：看拼音选字 / 选读音（单元里要有 chars）",
    "cn_reads": "多音字：在词语里读什么（单元里要有 reads）", "en_sents": "英语常用句的意思（单元里要有 sents）", "review": "复习（从学过的单元里挑）",
}

# ★ 2026-09-25：其他省市县用的课本 —— 在网页后台「全局设置 → 教材目录」用 CSV 导入，
#   同步下发到电脑（remote_view.books）、网页答题时从数据库装进来。结构与 BOOKS 相同；
#   单元题型可以用内置题型，也可以是导入的单元题目（topic = "custom"，题目放在 unit["items"]）。
EXTRA = {}


def all_books():
    d = dict(BOOKS)
    d.update(EXTRA or {})
    return d


def books_for(grade, subject):
    """这个年级这一科有哪些录好目录的书（给家长选）。"""
    return [(k, b["title"]) for k, b in all_books().items() if b["grade"] == grade and b["subject"] == subject]


def unit_sets(book_key, page, preview=1):
    """学到第 page 页、预习 preview 页 → (学过的单元列表, 预习的单元列表)。
    学过：起始页 ≤ page（当前正在学的这一单元也算学过）；预习：起始页在 page+1 ~ page+preview。"""
    b = all_books().get(book_key)
    if not b:
        return [], []
    page, preview = max(0, int(page or 0)), max(0, int(preview or 0))
    learned = [u for u in b["units"] if u["page"] <= page]
    ahead = [u for u in b["units"] if page < u["page"] <= page + preview]
    if not learned:                                  # 还没翻开第一个单元：就先出第一单元（全当预习）
        ahead = ahead or b["units"][:1]
    return learned, ahead


def unit_at(book_key, page):
    """第 page 页属于哪个单元（给家长看：「第 6 页 → 二 混合运算」）。"""
    b = all_books().get(book_key)
    if not b:
        return None
    cur = None
    for u in b["units"]:
        if u["page"] <= int(page or 0):
            cur = u
    return cur
