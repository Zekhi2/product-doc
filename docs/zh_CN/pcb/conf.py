# -*- coding: utf-8 -*-
import os
import sys

# 把上两级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('../..'))
from conf_common import *  # noqa: F401, F403

project = 'PCB & 3D Printing: From Schematic to Finished Product'
language = 'zh_CN'

# 本书元信息：版本号与封面系列名独立于 manual 书，只写差异项，
# 作者/版权/组织名/网址自动继承 DOC_META 默认值。
apply_doc_meta(
    globals(),
    release='v1.0.0',
    # doc_target='',
)

set_latex_labels(language)
# 正文首行缩进：中文两格，标题后的首段也缩进
set_body_indent(language)

latex_documents = [
    ('index', 'pcb_zh.tex', tex_escape(project), author, 'manual'),
]
