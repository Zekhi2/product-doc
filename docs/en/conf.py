# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.abspath('..'))
from conf_common import *  # noqa: F401, F403

project = 'My Hardware Technical Manual'
language = 'en'

# 目录类标题按当前构建语言注入（英文：Contents / List of Figures / List of Tables）
set_latex_labels(language)

latex_documents = [
    ('index', 'my_manual_en.tex', project, author, 'manual'),
]