# -*- coding: utf-8 -*-
import os
import sys

# 把上两级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('../..'))
from conf_common import *  # noqa: F401, F403

project = 'My Hardware Technical Manual'
language = 'en'

# 本书元信息：沿用 docs/conf_common.py 的 DOC_META 默认值，
# 需要独立版本号时写 apply_doc_meta(globals(), release='v1.1.0')。
apply_doc_meta(globals())

# 目录类标题按当前构建语言注入（英文：Contents / List of Figures / List of Tables）
set_latex_labels(language)
# 正文首行缩进：英文 1.5em，标题后的首段不缩进
set_body_indent(language)

latex_documents = [
    ('index', 'my_manual_en.tex', tex_escape(project), author, 'manual'),
]
