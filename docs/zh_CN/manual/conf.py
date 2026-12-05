# -*- coding: utf-8 -*-
import os
import sys

# 把上两级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('../..'))
from conf_common import *  # noqa: F401, F403

project = 'My Hardware Technical Manual'
language = 'zh_CN'

# 本书元信息：全部沿用 docs/conf_common.py 的 DOC_META 默认值。
# 要改版本号/封面系列名，在这里写差异项即可，例如
#     apply_doc_meta(globals(), release='v1.1.0', doc_target='SERIES-X1')
# 必须排在 latex_documents 之前（那一行会用到 author）。
apply_doc_meta(globals())

# 目录类标题按当前构建语言注入（中文：目录 / 插图目录 / 表格目录）
set_latex_labels(language)
# 正文首行缩进：中文两格，标题后的首段也缩进
set_body_indent(language)

# 定义生成的 PDF 文件名与封面标题：(入口文件, 输出tex名, 封面标题, 作者, 文档类型)
latex_documents = [
    ('index', 'my_manual_zh.tex', tex_escape(project), author, 'manual'),
]
