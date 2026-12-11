.. _sec-appendix-api:

附录 A　API 速查表
==================

按功能分组列出全部接口。签名里的省略号表示参数见正文；返回值除特别说明外都是 ``FRESULT``。

挂载与卷
--------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 接口
     - 说明
   * - ``f_mount(fs, path, opt)``
     - 注册或卸载逻辑盘；``opt=0`` 为延迟挂载
   * - ``f_mkfs(path, opt, work, len)``
     - 格式化，创建 FAT/FAT32/exFAT 卷
   * - ``f_fdisk(pdrv, ptbl, work)``
     - 给物理盘写分区表
   * - ``f_getfree(path, nclst, fatfs)``
     - 查询空闲簇数并回传卷对象
   * - ``f_getlabel(path, label, vsn)``
     - 读卷标与卷序列号
   * - ``f_setlabel(label)``
     - 设置卷标
   * - ``f_setcp(cp)``
     - 运行时切换 OEM 码页（仅 ``FF_CODE_PAGE==0``）

文件
----

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 接口
     - 说明
   * - ``f_open(fp, path, mode)``
     - 打开或创建文件
   * - ``f_close(fp)``
     - 关闭文件（内部先同步）
   * - ``f_read(fp, buff, btr, br)``
     - 读数据，返回实读字节数
   * - ``f_write(fp, buff, btw, bw)``
     - 写数据，返回实写字节数
   * - ``f_lseek(fp, ofs)``
     - 移动指针；越界时扩展文件；``CREATE_LINKMAP`` 生成 CLMT
   * - ``f_truncate(fp)``
     - 截断到当前指针位置
   * - ``f_sync(fp)``
     - 把缓存与目录项落盘
   * - ``f_expand(fp, fsz, opt)``
     - 预分配连续空间
   * - ``f_forward(fp, func, btf, bf)``
     - 直接把数据转发给回调，不经用户缓冲
   * - ``f_stat(path, fno)``
     - 取文件或目录信息
   * - ``f_rename(old, new)``
     - 改名或移动
   * - ``f_unlink(path)``
     - 删除文件或空目录
   * - ``f_chmod(path, attr, mask)``
     - 修改属性位
   * - ``f_utime(path, fno)``
     - 修改最后修改时间

目录与路径
----------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 接口
     - 说明
   * - ``f_opendir(dp, path)``
     - 打开目录用于遍历
   * - ``f_readdir(dp, fno)``
     - 读下一个目录项；``fno`` 传 ``NULL`` 表示回到开头
   * - ``f_closedir(dp)``
     - 关闭目录对象
   * - ``f_findfirst(dp, fno, path, pattern)``
     - 打开目录并找第一个匹配项
   * - ``f_findnext(dp, fno)``
     - 找下一个匹配项（区分大小写）
   * - ``f_mkdir(path)``
     - 创建目录
   * - ``f_chdrive(path)``
     - 切换当前盘
   * - ``f_chdir(path)``
     - 切换当前目录
   * - ``f_getcwd(buff, len)``
     - 取当前目录完整路径

字符串 I/O
----------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 接口
     - 说明
   * - ``f_gets(buff, len, fp)``
     - 读一行，到末尾且未读到内容返回 ``NULL``
   * - ``f_putc(c, fp)``
     - 写一个字符，失败返回 EOF
   * - ``f_puts(str, fp)``
     - 写一个字符串，返回写入字符数
   * - ``f_printf(fp, str, ...)``
     - 精简 printf 到文件

状态与便捷宏
------------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 宏
     - 含义
   * - ``f_eof(fp)``
     - 指针是否已到文件末尾
   * - ``f_error(fp)``
     - 最近一次操作的错误码
   * - ``f_tell(fp)``
     - 当前读写位置
   * - ``f_size(fp)``
     - 文件大小
   * - ``f_rewind(fp)``
     - 指针回到文件头
   * - ``f_rewinddir(dp)``
     - 目录遍历回到开头
   * - ``f_rmdir(path)``
     - 等价 ``f_unlink(path)``
   * - ``f_unmount(path)``
     - 等价 ``f_mount(NULL, path, 0)``

由用户实现的函数
----------------

.. list-table::
   :header-rows: 1
   :widths: 54 46

   * - 函数
     - 何时必需
   * - ``get_fattime()``
     - ``FF_FS_NORTC == 0``，返回 DOS 格式时间
   * - ``ff_memalloc()`` / ``ff_memfree()``
     - ``FF_USE_LFN == 3``，长名缓冲改用堆
   * - ``ff_mutex_create/delete/take/give()``
     - ``FF_FS_REENTRANT == 1``，卷级互斥
   * - ``disk_initialize()`` 等五个
     - 始终必需，见「配置与移植」章

标志与常量
----------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 常量
     - 含义
   * - ``FA_READ`` / ``FA_WRITE``
     - 读权限 / 写权限
   * - ``FA_CREATE_NEW`` / ``CREATE_ALWAYS``
     - 必须新建 / 总是新建并截断
   * - ``FA_OPEN_ALWAYS`` / ``OPEN_APPEND``
     - 有则打开无则创建 / 打开后指针移到末尾
   * - ``AM_DIR`` / ``AM_RDO``
     - 目录属性 / 只读属性
   * - ``AM_HID`` / ``AM_SYS`` / ``AM_ARC``
     - 隐藏 / 系统 / 存档属性
   * - ``FS_FAT12/16/32`` / ``FS_EXFAT``
     - 卷类型取值（``fs_type``）
   * - ``FM_FAT`` / ``FM_FAT32`` / ``FM_EXFAT``
     - 格式化时指定的文件系统类型
   * - ``FM_ANY`` / ``FM_SFD``
     - 自动选择类型 / 整盘不分区的形式
   * - ``CREATE_LINKMAP``
     - ``f_lseek`` 的特殊偏移，用于生成 CLMT
