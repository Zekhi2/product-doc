# -*- coding: utf-8 -*-
import os
import sys

# 把上两级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('../..'))
from conf_common import *  # noqa: F401, F403

project = 'Bespoke Nimble 决策模型源码手册'
language = 'zh_CN'

# 本书元信息：版本号跟随 Nimble 发布版本，封面左上角系列名标为 Inference & ML，
# 作者/版权/组织名/网址继承 docs/conf_common.py 的 DOC_META 默认值。
apply_doc_meta(
    globals(),
    release='v4.1',
    doc_target='Inference & ML',
)

# 目录类标题按当前构建语言注入（中文：目录 / 插图目录 / 表格目录）
set_latex_labels(language)
# 正文首行缩进：中文两格，标题后的首段也缩进
set_body_indent(language)

# (入口文件, 输出tex名, 封面标题, 作者, 文档类型)
latex_documents = [
    ('index', 'nimble_zh.tex', tex_escape(project), author, 'manual'),
]
