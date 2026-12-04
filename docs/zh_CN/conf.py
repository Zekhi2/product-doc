# -*- coding: utf-8 -*-
import os
import sys

# 把上一级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('..'))
from conf_common import *  # noqa: F401, F403

project = '我的硬件技术手册'
language = 'zh_CN'

# 目录类标题按当前构建语言注入（中文：目录 / 插图目录 / 表格目录）
set_latex_labels(language)

# 定义生成的 PDF 文件名与封面标题：(入口文件, 输出tex名, 封面标题, 作者, 文档类型)
latex_documents = [
    ('index', 'my_manual_zh.tex', project, author, 'manual'),
]