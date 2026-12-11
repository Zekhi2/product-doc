.. _sec-dir:

目录、路径与遍历
================

目录 API 有两套用法：按顺序遍历（``f_opendir`` 系列），以及按通配符查找（``f_findfirst`` 系列）。两者共用 ``DIR`` 与 ``FILINFO``。

.. index::
   single: f_opendir
   single: f_readdir

遍历目录
--------

.. c:function:: FRESULT f_opendir(DIR *dp, const TCHAR *path)

   打开目录用于遍历。

   :param dp: 调用者提供的目录对象。
   :param path: 目录路径；指向文件会返回 ``FR_NO_FILE``。
   :return: ``FR_OK`` 表示成功。

   目录对象里记录了起始簇、目录大小与当前项偏移。打开操作本身不读取目录内容，
   也不占用额外的扇区缓存。

.. c:function:: FRESULT f_readdir(DIR *dp, FILINFO *fno)

   读取下一个目录项。

   :param fno: 输出文件名、属性、大小与时间；传 ``NULL`` 表示"回到开头"。
   :return: ``FR_OK`` 表示读到一个项或已到末尾。

   判断"是否读完"看返回值是 ``FR_OK`` 但 ``fno->fname[0] == 0``，而不是看错误码。
   已删除项、卷标项、``.`` 与 ``..`` 会被自动跳过。

.. c:function:: FRESULT f_closedir(DIR *dp)

   关闭目录对象。遍历不产生缓存，因此不需要同步。

.. code-block:: c
   :caption: 列出根目录下的所有条目

   DIR dir;
   FILINFO fno;
   if (f_opendir(&dir, "0:/") == FR_OK)
   {
       while (f_readdir(&dir, &fno) == FR_OK && fno.fname[0])
       {
           printf("%c %8lu %s\n",
                  (fno.fattrib & AM_DIR) ? 'd' : 'f',
                  (unsigned long)fno.fsize, fno.fname);
       }
       f_closedir(&dir);
   }

.. note::

   ``FILINFO.fname`` 的长度由 ``FF_LFN_BUF`` 决定，``altname`` 由 ``FF_SFN_BUF`` 决定。
   缓冲区开小了不只是"名字被截断"：名字放不下时这一项会用 ``?`` 占位，表现为"文件名读出来是乱码或问号"。

通配符查找
----------

.. c:function:: FRESULT f_findfirst(DIR *dp, FILINFO *fno, const TCHAR *path, const TCHAR *pattern)

   打开目录并找第一个匹配项，等价于 ``f_opendir`` 加一次 ``f_findnext``。

   :param path: 目录路径。
   :param pattern: 通配模式，支持 ``?`` 与 ``*``，前者匹配任意一个字符，后者匹配任意长度。

.. c:function:: FRESULT f_findnext(DIR *dp, FILINFO *fno)

   在已打开的目录里继续找下一个匹配项。

   匹配区分大小写。模式里的 ``*`` 可以出现在中间，例如 ``"*.txt"``、
   ``"log*.csv"``。实现上使用"遇到通配符就切分支递归"的算法，递归深度上限为 4，
   防止病态模式把栈打穿。

.. code-block:: c
   :caption: 遍历目录下所有 .txt

   DIR dir; FILINFO fno;
   if (f_findfirst(&dir, &fno, "0:/logs", "*.txt") == FR_OK)
   {
       while (fno.fname[0])
       {
           /* 处理 fno.fname */
           if (f_findnext(&dir, &fno) != FR_OK) break;
       }
       f_closedir(&dir);
   }

创建与删除目录
--------------

.. c:function:: FRESULT f_mkdir(const TCHAR *path)

   新建目录。新目录的第一个簇里会自动生成 ``.`` 与 ``..`` 两项，其中 ``..`` 指向父目录
   （父目录是根时簇号写 0），这样即使是 FAT12/16 的固定根目录也能被正确回退。

删除与改名用的是 :c:func:`f_unlink` 与 :c:func:`f_rename`，两者的完整说明在「文件读写」章。
这里只补充与目录相关的两点：目录必须为空（只剩 ``.`` 与 ``..``）才能删，否则返回
``FR_DENIED``；把目录移到另一个父目录下时，其内部的 ``..`` 会被自动改写。

路径规则
--------

路径由盘号、若干段名字、分隔符组成。规则细节：

- **盘号**：``"0:"``、``"1:"``，或 ``FF_STR_VOLUME_ID`` 打开后的 ``"SD:"``、``"/flash"``。
  省略盘号时用当前盘（``FF_FS_RPATH`` 打开）或 0 号盘。
- **分隔符**：``'/'`` 与 ``'\\'`` 等价，可以混用。
- **相对路径**：需要 ``FF_FS_RPATH >= 1``，支持 ``.``、``..`` 与 ``f_chdir``。
- **名字长度**：短名最多 8.3；开长名后可达 255 个字符（UTF-16 计），
  但一个目录项只能放 13 个字符，所以长名会拆成多个 LFN 项。
- **非法字符**：``" * / : < > ? \ |`` 以及 0x00~0x1F 都不允许出现在名字里。
- **大小写**：FAT 本身不区分大小写，``f_open("A.TXT")`` 能打开 ``a.txt``；
  但 ``f_findnext`` 的模式匹配区分大小写。

.. list-table:: 路径写法与结果
   :header-rows: 1
   :widths: 27 33 40

   * - 写法
     - 前提
     - 含义
   * - ``"0:/dir/a.txt"``
     - 无
     - 绝对路径
   * - ``"0:a.txt"``
     - 无
     - 0 号盘根目录下的 a.txt
   * - ``"a.txt"``
     - ``FF_FS_RPATH>=1``
     - 当前目录下的 a.txt
   * - ``"../a.txt"``
     - ``FF_FS_RPATH>=1``
     - 上一级目录
   * - ``"SD:/a.txt"``
     - ``FF_STR_VOLUME_ID>=1``
     - 用卷标字符串指定盘

当前目录
--------

.. c:function:: FRESULT f_chdrive(const TCHAR *path)

   切换当前盘（只影响省略盘号的路径），不做挂载。

.. c:function:: FRESULT f_chdir(const TCHAR *path)

   切换当前目录。目录的起始簇会被记到 ``fs->cdir``；exFAT 下还会更新内部的目录链，
   以便 ``f_getcwd`` 能直接拼出完整路径。

.. c:function:: FRESULT f_getcwd(TCHAR *buff, UINT len)

   取当前工作目录的完整路径。

   :param buff: 输出缓冲区。
   :param len: 缓冲区容量（按 TCHAR 计）。
   :return: 缓冲区不够时返回 ``FR_NOT_ENOUGH_CORE``。

   FAT 卷的实现方式是"从当前目录逐级向上找 ``..``，再回父目录反查自己的名字"，
   层级越深越慢；exFAT 则靠挂载期间维护的目录链，速度快得多。这也是 ``FF_PATH_DEPTH``
   只在 exFAT + 相对路径时才有意义的原因。
