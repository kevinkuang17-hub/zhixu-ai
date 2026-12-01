#!/usr/bin/env python3
"""把 LockQuiz 电脑端的题库引擎（bank/phonics/textbooks/questions）同步到 CRM（lq_*.py），网页版答题用。
用法：python3 tools/lq_sync_engine.py /path/to/LockQuiz"""
import os
import sys

src_dir = sys.argv[1] if len(sys.argv) > 1 else None
if not src_dir or not os.path.isdir(src_dir):
    sys.exit(__doc__)
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for f in ("bank", "phonics", "textbooks", "questions"):
    s = open(os.path.join(src_dir, f + ".py"), encoding="utf-8").read()
    if f == "questions":
        s = s.replace("import bank\nimport phonics\nimport textbooks\n",
                      "import lq_bank as bank\nimport lq_phonics as phonics\nimport lq_textbooks as textbooks\n")
    head = ("# -*- coding: utf-8 -*-\n# ★ 本文件由 LockQuiz 电脑端 %s.py 原样同步（只改了 import 名）—— 网页版答题（iPad/手机）服务端出题用。\n"
            "#   题库/出题/判题/解题过程的口径以电脑端为准：改动请在电脑端改，再用 tools/lq_sync_engine.py 同步过来，不要只改这一份。\n" % f)
    open(os.path.join(here, "lq_%s.py" % f), "w", encoding="utf-8").write(head + s.replace("# -*- coding: utf-8 -*-\n", "", 1))
    print("已同步 lq_%s.py" % f)
