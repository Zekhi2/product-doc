# -*- coding: utf-8 -*-
import os
import sys

# 把上两级目录（docs/）加入搜索路径，以便导入 conf_common.py
sys.path.insert(0, os.path.abspath('../..'))
from conf_common import *  # noqa: F401, F403

project = 'TinyUSB 嵌入式 USB 协议栈源码手册'
language = 'zh_CN'

# 本书元信息：版本号跟随源码（tusb_option.h 的 TUSB_VERSION_*），
# 封面左上角系列名标为嵌入式 USB 协议栈，作者/版权/组织名/网址继承 DOC_META。
apply_doc_meta(
    globals(),
    release='v0.21.0',
    doc_target='Embedded USB Stack',
)

# 目录类标题按当前构建语言注入（中文：目录 / 插图目录 / 表格目录）
set_latex_labels(language)
# 正文首行缩进：中文两格，标题后的首段也缩进
set_body_indent(language)

# (入口文件, 输出tex名, 封面标题, 作者, 文档类型)
latex_documents = [
    ('index', 'tinyusb_zh.tex', tex_escape(project), author, 'manual'),
]
