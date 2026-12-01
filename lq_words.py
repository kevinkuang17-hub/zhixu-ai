# -*- coding: utf-8 -*-
"""英语单词速记手册 + 每日听写（2026-11-07「家庭打卡还缺少英语听写功能：系统语音出题，孩子在电脑上拼出来；
作业帮单词速记手册也要做到系统里（字母表 / 自然拼读速查 / 字母组合 / 国际音标 / 课内单词同步学），在电脑上展示；
每天给孩子出题听写：英文 → 写中文、中文 → 写英文；电脑可以切换手写和拼音」）。

本文件只放数据和纯规则（出哪几个词、怎么判对错），页面在 templates/lockquiz/webquiz.html，接口在 lq_app.py。
配图用 emoji（电脑 Edge、iPad 都是彩色的，不用存图片）。
"""
import random
import re
import unicodedata

# ═══════════════ 速查表 ═══════════════
ALPHABET = [  # (字母, 例词, 中文, 图)
    ('Aa', 'apple', '苹果', '🍎'), ('Bb', 'banana', '香蕉', '🍌'), ('Cc', 'cat', '猫', '🐱'), ('Dd', 'duck', '鸭子', '🦆'),
    ('Ee', 'egg', '蛋', '🥚'), ('Ff', 'fish', '鱼', '🐟'), ('Gg', 'girl', '女孩', '👧'), ('Hh', 'horse', '马', '🐴'),
    ('Ii', 'insect', '昆虫', '🐞'), ('Jj', 'juice', '果汁', '🧃'), ('Kk', 'kangaroo', '袋鼠', '🦘'), ('Ll', 'leaf', '叶子', '🍃'),
    ('Mm', 'monkey', '猴子', '🐒'), ('Nn', 'nose', '鼻子', '👃'), ('Oo', 'orange', '橙子', '🍊'), ('Pp', 'pig', '猪', '🐷'),
    ('Qq', 'queen', '女王', '👸'), ('Rr', 'rabbit', '兔子', '🐰'), ('Ss', 'sun', '太阳', '☀️'), ('Tt', 'tiger', '老虎', '🐯'),
    ('Uu', 'umbrella', '雨伞', '☂️'), ('Vv', 'van', '面包车', '🚐'), ('Ww', 'water', '水', '💧'), ('Xx', 'box', '盒子', '📦'),
    ('Yy', 'yellow', '黄色', '💛'), ('Zz', 'zoo', '动物园', '🦓'),
]

# 每个字母在单词里最常读的音（自然拼读的「字母音」，和字母名不一样：A 读 /eɪ/，在 apple 里读 /æ/）
LETTER_SOUND = dict(zip('abcdefghijklmnopqrstuvwxyz', '/æ/ /b/ /k/ /d/ /e/ /f/ /ɡ/ /h/ /ɪ/ /dʒ/ /k/ /l/ /m/ /n/ /ɒ/ /p/ /kw/ /r/ /s/ /t/ /ʌ/ /v/ /w/ /ks/ /j/ /z/'.split()))

# 自然拼读速查：(分组, 说明, [(字母块, 块的读音, 例词, 中文, 图)])
PHONICS = [
    ('短元音词族', 'a e i o u 在词中间一般读短音', [
        ('ad', '/æd/', 'dad', '爸爸', '👨'), ('ag', '/æɡ/', 'bag', '包', '👜'), ('am', '/æm/', 'jam', '果酱', '🍯'),
        ('an', '/æn/', 'fan', '扇子', '🪭'), ('ap', '/æp/', 'cap', '帽子', '🧢'), ('at', '/æt/', 'hat', '帽子', '👒'),
        ('ed', '/ed/', 'red', '红色', '🔴'), ('en', '/en/', 'hen', '母鸡', '🐔'), ('et', '/et/', 'wet', '湿的', '💦'),
        ('ig', '/ɪɡ/', 'pig', '猪', '🐷'), ('in', '/ɪn/', 'bin', '垃圾桶', '🗑️'), ('ip', '/ɪp/', 'zip', '拉链', '🤐'),
        ('og', '/ɒɡ/', 'dog', '狗', '🐶'), ('ot', '/ɒt/', 'hot', '热的', '🔥'), ('op', '/ɒp/', 'hop', '单脚跳', '🐸'),
        ('ug', '/ʌɡ/', 'mug', '马克杯', '☕'), ('um', '/ʌm/', 'drum', '鼓', '🥁'), ('un', '/ʌn/', 'run', '跑', '🏃'),
    ]),
    ('不发音的 e', '词尾的 e 不读，前面的元音读字母本身的音', [
        ('ake', '/eɪk/', 'cake', '蛋糕', '🎂'), ('ame', '/eɪm/', 'game', '游戏', '🎮'), ('ate', '/eɪt/', 'gate', '大门', '🚪'),
        ('ime', '/aɪm/', 'time', '时间', '⏰'), ('ike', '/aɪk/', 'bike', '自行车', '🚲'), ('ive', '/aɪv/', 'five', '五', '5️⃣'),
        ('ome', '/əʊm/', 'home', '家', '🏠'), ('ose', '/əʊz/', 'rose', '玫瑰', '🌹'), ('ube', '/juːb/', 'cube', '方块', '🧊'),
    ]),
    ('字母组合', '两个字母在一起读一个音', [
        ('ai', '/eɪ/', 'tail', '尾巴', '🐾'), ('ay', '/eɪ/', 'play', '玩', '🛝'), ('ee', '/iː/', 'seed', '种子', '🌱'),
        ('ea', '/iː/', 'meat', '肉', '🍖'), ('ie', '/aɪ/', 'pie', '馅饼', '🥧'), ('igh', '/aɪ/', 'light', '灯', '💡'),
        ('oa', '/əʊ/', 'boat', '小船', '⛵'), ('ow', '/əʊ/', 'yellow', '黄色', '💛'), ('oo', '/uː/', 'moon', '月亮', '🌙'),
        ('oo', '/ʊ/', 'foot', '脚', '🦶'), ('ea', '/e/', 'bread', '面包', '🍞'), ('ou', '/aʊ/', 'house', '房子', '🏠'),
        ('ow', '/aʊ/', 'cow', '奶牛', '🐮'), ('oi', '/ɔɪ/', 'coin', '硬币', '🪙'), ('oy', '/ɔɪ/', 'toy', '玩具', '🧸'),
    ]),
    ('r 控制的元音', '元音后面跟 r，读音会变', [
        ('ar', '/ɑː/', 'star', '星星', '⭐'), ('ar', '/ɑː/', 'park', '公园', '🏞️'), ('er', '/ə/', 'worker', '工人', '👷'),
        ('ir', '/ɜː/', 'girl', '女孩', '👧'), ('ur', '/ɜː/', 'purple', '紫色', '💜'), ('are', '/eə/', 'square', '正方形', '🟪'),
        ('ear', '/ɪə/', 'ear', '耳朵', '👂'), ('eer', '/ɪə/', 'deer', '鹿', '🦌'),
    ]),
]

# 国际音标速查：(分组, [(音标, 例词, 例词音标, 中文, 图)])
IPA = [
    ('单元音', [
        ('/iː/', 'bee', '/biː/', '蜜蜂', '🐝'), ('/ɪ/', 'pig', '/pɪɡ/', '猪', '🐷'), ('/e/', 'red', '/red/', '红色', '🔴'),
        ('/æ/', 'cat', '/kæt/', '猫', '🐱'), ('/ɜː/', 'bird', '/bɜːd/', '鸟', '🐦'), ('/ə/', 'banana', '/bəˈnɑːnə/', '香蕉', '🍌'),
        ('/ʌ/', 'duck', '/dʌk/', '鸭', '🦆'), ('/ɑː/', 'car', '/kɑː(r)/', '小汽车', '🚗'), ('/ɔː/', 'horse', '/hɔːs/', '马', '🐴'),
        ('/ɒ/', 'dog', '/dɒɡ/', '狗', '🐶'), ('/uː/', 'goose', '/ɡuːs/', '鹅', '🪿'), ('/ʊ/', 'wolf', '/wʊlf/', '狼', '🐺'),
    ]),
    ('双元音', [
        ('/eɪ/', 'snake', '/sneɪk/', '蛇', '🐍'), ('/aɪ/', 'ice', '/aɪs/', '冰', '🧊'), ('/ɔɪ/', 'boy', '/bɔɪ/', '男孩', '👦'),
        ('/əʊ/', 'boat', '/bəʊt/', '小船', '⛵'), ('/aʊ/', 'cow', '/kaʊ/', '奶牛', '🐮'), ('/ɪə/', 'ear', '/ɪə(r)/', '耳朵', '👂'),
        ('/eə/', 'bear', '/beə(r)/', '熊', '🐻'), ('/ʊə/', 'tour', '/tʊə(r)/', '旅行', '🧳'),
    ]),
    ('辅音', [
        ('/p/', 'pen', '/pen/', '钢笔', '🖊️'), ('/b/', 'bag', '/bæɡ/', '书包', '🎒'), ('/t/', 'tea', '/tiː/', '茶', '🍵'),
        ('/d/', 'dog', '/dɒɡ/', '狗', '🐶'), ('/k/', 'cake', '/keɪk/', '蛋糕', '🎂'), ('/ɡ/', 'girl', '/ɡɜːl/', '女孩', '👧'),
        ('/f/', 'fish', '/fɪʃ/', '鱼', '🐟'), ('/v/', 'van', '/væn/', '面包车', '🚐'), ('/θ/', 'three', '/θriː/', '三', '3️⃣'),
        ('/ð/', 'this', '/ðɪs/', '这个', '👉'), ('/s/', 'sun', '/sʌn/', '太阳', '☀️'), ('/z/', 'zoo', '/zuː/', '动物园', '🦓'),
        ('/ʃ/', 'ship', '/ʃɪp/', '轮船', '🚢'), ('/ʒ/', 'television', '/ˈtelɪvɪʒn/', '电视', '📺'), ('/h/', 'hat', '/hæt/', '帽子', '👒'),
        ('/r/', 'red', '/red/', '红色', '🔴'), ('/tʃ/', 'chair', '/tʃeə(r)/', '椅子', '🪑'), ('/dʒ/', 'juice', '/dʒuːs/', '果汁', '🧃'),
        ('/tr/', 'tree', '/triː/', '树', '🌳'), ('/dr/', 'drum', '/drʌm/', '鼓', '🥁'), ('/ts/', 'cats', '/kæts/', '猫（复数）', '🐈'),
        ('/dz/', 'beds', '/bedz/', '床（复数）', '🛏️'), ('/m/', 'milk', '/mɪlk/', '牛奶', '🥛'), ('/n/', 'nose', '/nəʊz/', '鼻子', '👃'),
        ('/ŋ/', 'king', '/kɪŋ/', '国王', '🤴'), ('/l/', 'leg', '/leɡ/', '腿', '🦵'), ('/w/', 'water', '/ˈwɔːtə(r)/', '水', '💧'),
        ('/j/', 'yes', '/jes/', '是', '✅'),
    ]),
]

# ═══════════════ 课内单词：音标 / 词性 / 拼读拆分 / 例句（人教 PEP 三年级上册 2024 版全部 108 个词）═══════════════
# word: (音标, 词性, 拆分 "块:音|块:音", 例句, 例句中文, 图)
_D = {
    # Unit 1 Making friends
    'name': ('/neɪm/', 'n.', 'n:/n/|ame:/eɪm/', 'My name is Wu Binbin.', '我的名字是吴斌斌。', '📛'),
    'nice': ('/naɪs/', 'adj.', 'n:/n/|ice:/aɪs/', 'Nice to meet you.', '见到你很高兴。', '😊'),
    'ear': ('/ɪə(r)/', 'n.', 'ear:/ɪə(r)/', 'Point to your ear.', '指向你的耳朵。', '👂'),
    'hand': ('/hænd/', 'n.', 'h:/h/|an:/æn/|d:/d/', 'Hold my hand.', '握住我的手。', '✋'),
    'eye': ('/aɪ/', 'n.', 'eye:/aɪ/', 'Look into my eyes.', '看着我的眼睛。', '👁️'),
    'mouth': ('/maʊθ/', 'n.', 'm:/m/|ou:/aʊ/|th:/θ/', 'Open your mouth.', '张开你的嘴。', '👄'),
    'arm': ('/ɑːm/', 'n.', 'ar:/ɑː/|m:/m/', 'Wave your arm.', '挥挥你的胳膊。', '💪'),
    'can': ('/kæn/', 'modal v.', 'c:/k/|an:/æn/', 'Can you read the words?', '你能读出这些单词吗？', '👍'),
    'share': ('/ʃeə(r)/', 'v.', 'sh:/ʃ/|are:/eə(r)/', 'We can share.', '我们可以分享。', '🤝'),
    'smile': ('/smaɪl/', 'v.', 'sm:/sm/|ile:/aɪl/', 'Smile at your friends.', '对你的朋友笑一笑。', '😄'),
    'listen': ('/ˈlɪsn/', 'v.', 'l:/l/|is:/ɪs/|ten:/n/', 'Listen to me, please.', '请听我说。', '👂'),
    'help': ('/help/', 'v.', 'h:/h/|el:/el/|p:/p/', 'Can I help you?', '我能帮你吗？', '🙋'),
    'say': ('/seɪ/', 'v.', 's:/s/|ay:/eɪ/', 'Say hello to your friend.', '跟你的朋友打个招呼。', '💬'),
    'friend': ('/frend/', 'n.', 'fr:/fr/|ie:/e/|nd:/nd/', 'I am nice to my friends.', '我对我的朋友们很好。', '🧑‍🤝‍🧑'),
    'good': ('/ɡʊd/', 'adj.', 'g:/ɡ/|oo:/ʊ/|d:/d/', 'Good morning!', '早上好！', '👍'),
    # Unit 2 Different families
    'mum': ('/mʌm/', 'n.', 'm:/m/|um:/ʌm/', 'This is my mum.', '这是我的妈妈。', '👩'),
    'dad': ('/dæd/', 'n.', 'd:/d/|ad:/æd/', 'This is my dad.', '这是我的爸爸。', '👨'),
    'grandma': ('/ˈɡrænmɑː/', 'n.', 'gr:/ɡr/|an:/æn/|d:不发音|ma:/mɑː/', 'I love my grandma.', '我爱我的奶奶。', '👵'),
    'grandpa': ('/ˈɡrænpɑː/', 'n.', 'gr:/ɡr/|an:/æn/|d:不发音|pa:/pɑː/', 'This is my grandpa.', '这是我的爷爷。', '👴'),
    'grandfather': ('/ˈɡrænfɑːðə(r)/', 'n.', 'grand:/ɡræn/|fa:/fɑː/|ther:/ðə(r)/', 'He is my grandfather.', '他是我的爷爷。', '👴'),
    'grandmother': ('/ˈɡrænmʌðə(r)/', 'n.', 'grand:/ɡræn/|mo:/mʌ/|ther:/ðə(r)/', 'She is my grandmother.', '她是我的奶奶。', '👵'),
    'mother': ('/ˈmʌðə(r)/', 'n.', 'm:/m/|o:/ʌ/|th:/ð/|er:/ə(r)/', 'I love my mother.', '我爱我的妈妈。', '👩'),
    'father': ('/ˈfɑːðə(r)/', 'n.', 'f:/f/|a:/ɑː/|th:/ð/|er:/ə(r)/', 'My father is tall.', '我的爸爸很高。', '👨'),
    'me': ('/miː/', 'pron.', 'm:/m/|e:/iː/', 'Look at me!', '看我！', '🙋'),
    'sister': ('/ˈsɪstə(r)/', 'n.', 's:/s/|is:/ɪs/|t:/t/|er:/ə(r)/', 'This is my sister.', '这是我的姐姐。', '👧'),
    'family': ('/ˈfæməli/', 'n.', 'f:/f/|am:/æm/|i:/ə/|ly:/li/', 'I love my family.', '我爱我的家人。', '👨‍👩‍👧'),
    'have': ('/hæv/', 'v.', 'h:/h/|a:/æ/|ve:/v/', 'I have a big family.', '我有一个大家庭。', '🤲'),
    'big': ('/bɪɡ/', 'adj.', 'b:/b/|ig:/ɪɡ/', 'The elephant is big.', '大象很大。', '🐘'),
    'cousin': ('/ˈkʌzn/', 'n.', 'c:/k/|ou:/ʌ/|s:/z/|in:/n/', 'This is my cousin.', '这是我的表哥。', '🧒'),
    'brother': ('/ˈbrʌðə(r)/', 'n.', 'br:/br/|o:/ʌ/|th:/ð/|er:/ə(r)/', 'I have a brother.', '我有一个哥哥。', '👦'),
    'baby': ('/ˈbeɪbi/', 'n.', 'b:/b/|a:/eɪ/|b:/b/|y:/i/', 'The baby is cute.', '这个宝宝很可爱。', '👶'),
    'uncle': ('/ˈʌŋkl/', 'n.', 'un:/ʌŋ/|cle:/kl/', 'This is my uncle.', '这是我的叔叔。', '👨'),
    'aunt': ('/ɑːnt/', 'n.', 'au:/ɑː/|nt:/nt/', 'This is my aunt.', '这是我的阿姨。', '👩'),
    'small': ('/smɔːl/', 'adj.', 'sm:/sm/|all:/ɔːl/', 'The mouse is small.', '老鼠很小。', '🐭'),
    # Unit 3 Our animal friends
    'like': ('/laɪk/', 'v.', 'l:/l/|ike:/aɪk/', 'I like dogs.', '我喜欢狗。', '❤️'),
    'dog': ('/dɒɡ/', 'n.', 'd:/d/|og:/ɒɡ/', 'I have a dog.', '我有一只狗。', '🐶'),
    'pet': ('/pet/', 'n.', 'p:/p/|et:/et/', 'Do you have a pet?', '你有宠物吗？', '🐾'),
    'cat': ('/kæt/', 'n.', 'c:/k/|at:/æt/', 'The cat is cute.', '这只猫很可爱。', '🐱'),
    'fish': ('/fɪʃ/', 'n.', 'f:/f/|i:/ɪ/|sh:/ʃ/', 'I like fish.', '我喜欢鱼。', '🐟'),
    'bird': ('/bɜːd/', 'n.', 'b:/b/|ir:/ɜː/|d:/d/', 'The bird can fly.', '小鸟会飞。', '🐦'),
    'rabbit': ('/ˈræbɪt/', 'n.', 'r:/r/|ab:/æb/|b:不发音|it:/ɪt/', 'I have a rabbit.', '我有一只兔子。', '🐰'),
    'cute': ('/kjuːt/', 'adj.', 'c:/k/|ute:/juːt/', "It's so cute!", '它太可爱了！', '🥰'),
    'fox': ('/fɒks/', 'n.', 'f:/f/|o:/ɒ/|x:/ks/', 'Look at the fox.', '看那只狐狸。', '🦊'),
    'go': ('/ɡəʊ/', 'v.', 'g:/ɡ/|o:/əʊ/', "Let's go to the zoo.", '我们去动物园吧。', '🚶'),
    'Miss': ('/mɪs/', 'n.', 'M:/m/|i:/ɪ/|ss:/s/', 'Good morning, Miss White.', '早上好，怀特老师。', '👩‍🏫'),
    'panda': ('/ˈpændə/', 'n.', 'p:/p/|an:/æn/|da:/də/', 'I like pandas.', '我喜欢熊猫。', '🐼'),
    'red panda': ('/red ˈpændə/', 'n.', 'red:/red/|pan:/pæn/|da:/də/', 'The red panda is cute.', '小熊猫很可爱。', '🦝'),
    'zoo': ('/zuː/', 'n.', 'z:/z/|oo:/uː/', 'We go to the zoo.', '我们去动物园。', '🦓'),
    'lion': ('/ˈlaɪən/', 'n.', 'l:/l/|i:/aɪ/|on:/ən/', 'The lion is big.', '狮子很大。', '🦁'),
    'elephant': ('/ˈelɪfənt/', 'n.', 'el:/el/|e:/ɪ/|ph:/f/|ant:/ənt/', 'The elephant has a long nose.', '大象有长长的鼻子。', '🐘'),
    'monkey': ('/ˈmʌŋki/', 'n.', 'm:/m/|on:/ʌŋ/|k:/k/|ey:/i/', 'Look at the monkey!', '看那只猴子！', '🐒'),
    'tiger': ('/ˈtaɪɡə(r)/', 'n.', 't:/t/|i:/aɪ/|g:/ɡ/|er:/ə(r)/', 'The tiger is fast.', '老虎跑得很快。', '🐯'),
    'animal': ('/ˈænɪml/', 'n.', 'an:/æn/|i:/ɪ/|mal:/ml/', 'I like animals.', '我喜欢动物。', '🐾'),
    'fast': ('/fɑːst/', 'adj.', 'f:/f/|a:/ɑː/|st:/st/', 'The rabbit is fast.', '兔子跑得很快。', '💨'),
    'giraffe': ('/dʒəˈrɑːf/', 'n.', 'g:/dʒ/|i:/ə/|r:/r/|affe:/ɑːf/', 'The giraffe is tall.', '长颈鹿很高。', '🦒'),
    'tall': ('/tɔːl/', 'adj.', 't:/t/|all:/ɔːl/', 'The tree is tall.', '这棵树很高。', '🌲'),
    # Unit 4 Plants around us
    'air': ('/eə(r)/', 'n.', 'air:/eə(r)/', 'Plants need air.', '植物需要空气。', '🌬️'),
    'apple': ('/ˈæpl/', 'n.', 'ap:/æp/|ple:/pl/', 'I like apples.', '我喜欢苹果。', '🍎'),
    'banana': ('/bəˈnɑːnə/', 'n.', 'ba:/bə/|na:/nɑː/|na:/nə/', 'I like bananas.', '我喜欢香蕉。', '🍌'),
    'farm': ('/fɑːm/', 'n.', 'f:/f/|ar:/ɑː/|m:/m/', 'We go to the farm.', '我们去农场。', '🚜'),
    'grape': ('/ɡreɪp/', 'n.', 'gr:/ɡr/|ape:/eɪp/', 'I like grapes.', '我喜欢葡萄。', '🍇'),
    'orange': ('/ˈɒrɪndʒ/', 'n./adj.', 'or:/ɒr/|an:/ɪn/|ge:/dʒ/', 'I have an orange.', '我有一个橙子。', '🍊'),
    'flower': ('/ˈflaʊə(r)/', 'n.', 'fl:/fl/|ow:/aʊ/|er:/ə(r)/', 'The flower is red.', '这朵花是红色的。', '🌸'),
    'garden': ('/ˈɡɑːdn/', 'n.', 'g:/ɡ/|ar:/ɑː/|den:/dn/', 'This is our garden.', '这是我们的花园。', '🏡'),
    'grass': ('/ɡrɑːs/', 'n.', 'gr:/ɡr/|a:/ɑː/|ss:/s/', 'The grass is green.', '草是绿色的。', '🌿'),
    'need': ('/niːd/', 'v.', 'n:/n/|ee:/iː/|d:/d/', 'We need air and water.', '我们需要空气和水。', '🙏'),
    'new': ('/njuː/', 'adj.', 'n:/n/|ew:/juː/', 'I have a new friend.', '我有一个新朋友。', '🆕'),
    'plant': ('/plɑːnt/', 'n./v.', 'pl:/pl/|a:/ɑː/|nt:/nt/', "Let's plant a tree.", '我们来种一棵树吧。', '🪴'),
    'school': ('/skuːl/', 'n.', 'sch:/sk/|oo:/uː/|l:/l/', 'This is my school.', '这是我的学校。', '🏫'),
    'tree': ('/triː/', 'n.', 'tr:/tr/|ee:/iː/', 'Look at the tree.', '看那棵树。', '🌳'),
    'water': ('/ˈwɔːtə(r)/', 'n./v.', 'wa:/wɔː/|ter:/tə(r)/', 'Water the flowers, please.', '请给花浇水。', '💧'),
    'sun': ('/sʌn/', 'n.', 's:/s/|un:/ʌn/', 'Plants need the sun.', '植物需要阳光。', '☀️'),
    'give': ('/ɡɪv/', 'v.', 'g:/ɡ/|i:/ɪ/|ve:/v/', 'Trees give us apples.', '树给我们苹果。', '🎁'),
    'them': ('/ðem/', 'pron.', 'th:/ð/|em:/em/', 'I like them.', '我喜欢它们。', '👉'),
    'us': ('/ʌs/', 'pron.', 'us:/ʌs/', 'Plants help us.', '植物帮助我们。', '🧑‍🤝‍🧑'),
    # Unit 5 The colourful world
    'blue': ('/bluː/', 'adj.', 'bl:/bl/|ue:/uː/', 'The sky is blue.', '天空是蓝色的。', '🔵'),
    'colour': ('/ˈkʌlə(r)/', 'n.', 'c:/k/|o:/ʌ/|l:/l/|our:/ə(r)/', 'What colour is it?', '它是什么颜色的？', '🎨'),
    'green': ('/ɡriːn/', 'adj.', 'gr:/ɡr/|ee:/iː/|n:/n/', 'The tree is green.', '树是绿色的。', '🟢'),
    'make': ('/meɪk/', 'v.', 'm:/m/|ake:/eɪk/', 'Blue and yellow make green.', '蓝色和黄色混在一起变成绿色。', '🖌️'),
    'purple': ('/ˈpɜːpl/', 'adj.', 'p:/p/|ur:/ɜː/|ple:/pl/', 'Red and blue make purple.', '红色和蓝色混在一起变成紫色。', '🟣'),
    'red': ('/red/', 'adj.', 'r:/r/|ed:/ed/', 'The apple is red.', '苹果是红色的。', '🔴'),
    'bear': ('/beə(r)/', 'n.', 'b:/b/|ear:/eə(r)/', 'The bear is brown.', '熊是棕色的。', '🐻'),
    'brown': ('/braʊn/', 'adj.', 'br:/br/|own:/aʊn/', 'I have a brown dog.', '我有一只棕色的狗。', '🟤'),
    'duck': ('/dʌk/', 'n.', 'd:/d/|u:/ʌ/|ck:/k/', 'The duck is yellow.', '鸭子是黄色的。', '🦆'),
    'sea': ('/siː/', 'n.', 's:/s/|ea:/iː/', 'The sea is blue.', '大海是蓝色的。', '🌊'),
    'yellow': ('/ˈjeləʊ/', 'adj.', 'y:/j/|el:/el/|l:不发音|ow:/əʊ/', 'The banana is yellow.', '香蕉是黄色的。', '🟡'),
    'draw': ('/drɔː/', 'v.', 'dr:/dr/|aw:/ɔː/', "Let's draw a cat.", '我们来画一只猫吧。', '✏️'),
    'pink': ('/pɪŋk/', 'adj.', 'p:/p/|in:/ɪŋ/|k:/k/', 'I like pink.', '我喜欢粉色。', '🩷'),
    'some': ('/sʌm/', 'adj.', 's:/s/|o:/ʌ/|me:/m/', 'I have some apples.', '我有一些苹果。', '🍎'),
    'black': ('/blæk/', 'adj.', 'bl:/bl/|a:/æ/|ck:/k/', 'The panda is black and white.', '熊猫是黑白相间的。', '⚫'),
    'white': ('/waɪt/', 'adj.', 'wh:/w/|ite:/aɪt/', 'The rabbit is white.', '这只兔子是白色的。', '⚪'),
    # Unit 6 Useful numbers
    'five': ('/faɪv/', 'num.', 'f:/f/|ive:/aɪv/', 'I have five apples.', '我有五个苹果。', '5️⃣'),
    'old': ('/əʊld/', 'adj.', 'o:/əʊ/|ld:/ld/', 'How old are you?', '你几岁了？', '🎂'),
    'year': ('/jɪə(r)/', 'n.', 'y:/j/|ear:/ɪə(r)/', "I'm nine years old.", '我九岁了。', '📅'),
    'four': ('/fɔː(r)/', 'num.', 'f:/f/|our:/ɔː(r)/', 'I have four books.', '我有四本书。', '4️⃣'),
    'one': ('/wʌn/', 'num.', 'one:/wʌn/', 'I have one cat.', '我有一只猫。', '1️⃣'),
    'three': ('/θriː/', 'num.', 'th:/θ/|r:/r/|ee:/iː/', 'I see three birds.', '我看见三只鸟。', '3️⃣'),
    'two': ('/tuː/', 'num.', 'tw:/t/|o:/uː/', 'I have two hands.', '我有两只手。', '2️⃣'),
    'six': ('/sɪks/', 'num.', 's:/s/|i:/ɪ/|x:/ks/', 'I have six pens.', '我有六支笔。', '6️⃣'),
    'ten': ('/ten/', 'num.', 't:/t/|en:/en/', 'Count to ten.', '数到十。', '🔟'),
    'eight': ('/eɪt/', 'num.', 'eigh:/eɪ/|t:/t/', "I'm eight years old.", '我八岁了。', '8️⃣'),
    'nine': ('/naɪn/', 'num.', 'n:/n/|ine:/aɪn/', "It's nine o'clock.", '现在九点了。', '9️⃣'),
    'seven': ('/ˈsevn/', 'num.', 's:/s/|e:/e/|v:/v/|en:/n/', 'I have seven apples.', '我有七个苹果。', '7️⃣'),
    'cake': ('/keɪk/', 'n.', 'c:/k/|ake:/eɪk/', 'Here is a birthday cake.', '这是一个生日蛋糕。', '🎂'),
    'cut': ('/kʌt/', 'v.', 'c:/k/|ut:/ʌt/', "Let's cut the cake.", '我们来切蛋糕吧。', '🔪'),
    'eat': ('/iːt/', 'v.', 'ea:/iː/|t:/t/', "Let's eat the cake.", '我们来吃蛋糕吧。', '🍰'),
    "o'clock": ('/əˈklɒk/', 'adv.', "o':/ə/|cl:/kl/|ock:/ɒk/", "It's seven o'clock.", '现在七点了。', '🕖'),
}


def detail(word):
    """一个词的手册详情（内置的；没有返回 None —— 由 AI 补全）。"""
    d = _D.get(word) or _D.get((word or '').lower())
    if not d:
        return None
    ipa, pos, split, ex, ex_cn, pic = d
    parts = []
    for p in split.split('|'):
        c, _, s = p.partition(':')
        parts.append({'c': c, 's': s})
    return {'ipa': ipa, 'pos': pos, 'split': parts, 'ex': ex, 'ex_cn': ex_cn, 'pic': pic}


def known_words():
    return list(_D)


# ═══════════════ 每日听写 ═══════════════
MODES = ('listen', 'c2e', 'e2c')            # 听音写英文 / 看中文写英文 / 看英文写中文
MODE_NAME = {'listen': '听音写单词', 'c2e': '看中文写英文', 'e2c': '看英文写中文'}
REVIEW_DAYS = (1, 2, 4, 7, 15, 30)         # 写错的词：第 1、2、4、7、15、30 天再考（写对一次往后挪一格，写错回到第 1 格）
DICT_N = 10


def norm_en(s):
    s = unicodedata.normalize('NFKC', str(s or '')).replace('’', "'").replace('‘', "'").strip().lower()
    return re.sub(r'\s+', ' ', s)


def cn_meanings(cn):
    """「（口语）妈妈；母亲」→ ['妈妈', '母亲']（去掉括号里的说明）。"""
    out = []
    for p in re.split(r'[；;，,、/]', str(cn or '')):
        p = re.sub(r'（[^）]*）|\([^)]*\)', '', p).strip()
        if p:
            out.append(p)
    return out


def _cn_core(s):
    s = unicodedata.normalize('NFKC', str(s or ''))
    s = re.sub(r'[\s\.,，。！!？?、;；:："“”\'‘’()（）\[\]]', '', s)
    return s


def check(mode, word, cn, ans):
    """判对错。英文：不分大小写、空格和撇号写法；中文：写出任何一个意思就算对（「友好」对「友好的」也算，去掉末尾的「的」）。"""
    if mode in ('listen', 'c2e'):
        a, w = norm_en(ans).replace(' ', ''), norm_en(word).replace(' ', '')
        return bool(a) and a == w
    a = _cn_core(ans)
    if not a:
        return False
    a2 = a[:-1] if a.endswith('的') and len(a) > 1 else a
    for m in cn_meanings(cn):
        mc = _cn_core(m)
        mc2 = mc[:-1] if mc.endswith('的') and len(mc) > 1 else mc
        if a in (mc, mc2) or a2 in (mc, mc2):
            return True
        if len(a2) >= 2 and (a2 in mc or mc2 in a):       # 「奶奶」对「奶奶；姥姥」、「我的妈妈」对「妈妈」
            return True
    return False


def pick_today(words, state, today, n=DICT_N, rnd=None):
    """今天听写哪几个词：先复习到期的（写错过的，最多一半），再按课本顺序出没考过的新词，还不够就挑考得最久远的。
    words: [(英文, 中文)]（按课本顺序，学到哪就给到哪）；state: {英文: {'box', 'due', 'last', 'right', 'wrong'}}。
    返回 [{'w', 'cn', 'mode'}]，题型三种轮着来。"""
    rnd = rnd or random.Random(today)
    seen = set()
    pool = []
    for w, c in words:
        if w not in seen and w.strip():
            seen.add(w)
            pool.append((w, c))
    if not pool:
        return []
    due = [(w, c) for w, c in pool if (state.get(w) or {}).get('due') and state[w]['due'] <= today and (state[w].get('box') or 0) < len(REVIEW_DAYS)]
    due.sort(key=lambda x: (state[x[0]].get('due'), -(state[x[0]].get('wrong') or 0)))
    pick = due[:max(1, n // 2)] if due else []
    for w, c in pool:
        if len(pick) >= n:
            break
        if w not in state and (w, c) not in pick:
            pick.append((w, c))
    if len(pick) < n:
        rest = [x for x in pool if x not in pick]
        rest.sort(key=lambda x: (state.get(x[0]) or {}).get('last') or '')
        pick += rest[:n - len(pick)]
    rnd.shuffle(pick)
    out = []
    for i, (w, c) in enumerate(pick[:n]):
        mode = MODES[i % 3]
        if mode == 'e2c' and not cn_meanings(c):
            mode = 'listen'
        out.append({'w': w, 'cn': c, 'mode': mode})
    return out


def after_answer(st, ok, today):
    """写完一个词，更新它的复习进度（艾宾浩斯：对了往后挪，错了从头来）。"""
    st = dict(st or {})
    st['last'] = today
    if ok:
        st['right'] = int(st.get('right') or 0) + 1
        box = int(st.get('box') or 0) + (1 if st.get('due') else len(REVIEW_DAYS))   # 新词一次写对 = 记住了，不用复习
        st['box'] = box
        if box < len(REVIEW_DAYS):
            from datetime import datetime, timedelta
            st['due'] = (datetime.strptime(today, '%Y-%m-%d') + timedelta(days=REVIEW_DAYS[box])).strftime('%Y-%m-%d')
        else:
            st.pop('due', None)
    else:
        st['wrong'] = int(st.get('wrong') or 0) + 1
        st['box'] = 0
        from datetime import datetime, timedelta
        st['due'] = (datetime.strptime(today, '%Y-%m-%d') + timedelta(days=REVIEW_DAYS[0])).strftime('%Y-%m-%d')
    return st


def score(items):
    n = len(items) or 1
    return int(round(100.0 * sum(1 for x in items if x.get('ok')) / n))
