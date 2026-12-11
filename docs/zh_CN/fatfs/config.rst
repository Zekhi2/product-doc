.. _sec-config:

配置与移植
==========

FatFs 的"移植"其实是两件事：改 ``ffconf.h`` 做功能裁剪，写 ``diskio.c`` 接上设备。本章按这两件事展开，最后列出几个高频踩坑点。

配置体系的入口
--------------

.. code-block:: none
   :caption: 三个文件的分工

   ff.h        接口与类型，用 FF_DEFINED 记录接口版本
   ffconf.h    编译期配置，用 FFCONF_DEF 记录配置版本
   ff.c        实现，编译时校验两者相等

``ff.h`` 里有一句 ``#if FF_DEFINED != FFCONF_DEF`` 的保护。它挡住的是最常见的一种事故：换了新的 ``ff.c``，却把旧工程里的 ``ffconf.h`` 一起拷了过来，结果结构体布局对不上，运行时随机崩溃。

功能裁剪
--------

资源紧张的 MCU 通常这样裁剪：先关掉用不到的功能，再按需打开。

.. list-table:: 功能开关
   :header-rows: 1
   :widths: 28 21 51

   * - 宏
     - 取值
     - 影响
   * - ``FF_FS_READONLY``
     - 0 / 1
     - 为 1 时去掉所有写 API 与写路径代码，代码量显著下降
   * - ``FF_FS_MINIMIZE``
     - 0~3
     - 0 全功能；1 去掉 stat/getfree/unlink/mkdir/truncate/rename；2 再去掉目录遍历；3 再去掉 lseek
   * - ``FF_USE_FIND``
     - 0 / 1 / 2
     - 打开 ``f_findfirst`` / ``f_findnext``；2 时连短名也参与匹配
   * - ``FF_USE_MKFS``
     - 0 / 1
     - 打开 ``f_mkfs`` 与 ``f_fdisk``；体积较大，产品常关
   * - ``FF_USE_FASTSEEK``
     - 0 / 1
     - 打开 CLMT 快速定位
   * - ``FF_USE_EXPAND``
     - 0 / 1
     - 打开 ``f_expand`` 预分配
   * - ``FF_USE_CHMOD``
     - 0 / 1
     - 打开 ``f_chmod`` / ``f_utime``
   * - ``FF_USE_LABEL``
     - 0 / 1
     - 打开 ``f_getlabel`` / ``f_setlabel``
   * - ``FF_USE_FORWARD``
     - 0 / 1
     - 打开 ``f_forward``
   * - ``FF_USE_STRFUNC``
     - 0 / 1 / 2
     - 0 关闭；1 打开字符串 I/O；2 额外做 LF 到 CRLF 的换行转换

.. note::

   裁剪是有代价的：关掉 ``FF_USE_MKFS`` 之后，现场就没法格式化一张未格式化的卡；
   关掉 ``FF_FS_MINIMIZE`` 里某一级，对应的 API 会直接在编译期消失，应用里若还引用就会报链接错误。这是"按需裁剪"该有的样子，但要一次配好，别在发布前才发现少了个函数。

名字、编码与长文件名
--------------------

.. list-table:: 命名相关配置
   :header-rows: 1
   :widths: 27 73

   * - 宏
     - 说明
   * - ``FF_CODE_PAGE``
     - 8.3 名的 OEM 码页：936 简体中文、437 美式、932 日文等；0 表示全部编进来、运行时用 ``f_setcp`` 切换
   * - ``FF_USE_LFN``
     - 0 关闭长名；1 静态缓冲（不可重入）；2 栈上缓冲；3 堆缓冲
   * - ``FF_MAX_LFN``
     - 长名工作缓冲区大小（UTF-16 码元，12~255），建议 255
   * - ``FF_LFN_UNICODE``
     - API 字符串编码：0 当前 ANSI/OEM 码页、1 UTF-16、2 UTF-8、3 UTF-32
   * - ``FF_LFN_BUF``
     - ``FILINFO.fname`` 的容量，太小会导致长名读不出来
   * - ``FF_SFN_BUF``
     - ``FILINFO.altname`` 的容量，最小 12
   * - ``FF_FS_RPATH``
     - 0 只支持绝对路径；1 支持相对路径与 ``f_chdir``；2 额外支持 ``f_getcwd``
   * - ``FF_PATH_DEPTH``
     - exFAT 当前目录链的最大深度，只影响 exFAT 的相对路径

``FF_CODE_PAGE`` 与 ``FF_LFN_UNICODE`` 是两个层次：前者是"磁盘上 8.3 名用什么码页"，
后者是"应用看到的字符串用什么编码"。它们选错不会报错，只会表现为"中文文件名打不开"
或"能打开但读出来是乱码"。

卷、扇区与分区
--------------

.. list-table:: 卷与介质相关配置
   :header-rows: 1
   :widths: 32 68

   * - 宏
     - 说明
   * - ``FF_VOLUMES``
     - 逻辑盘数量（1~10），每增加一个就多一份 ``FATFS`` 的内存开销（含扇区窗口）
   * - ``FF_STR_VOLUME_ID``
     - 1 允许 ``"SD:"`` 这样的字符串盘号；2 允许 ``"/flash"`` 的 Unix 风格
   * - ``FF_MULTI_PARTITION``
     - 1 时用 ``VolToPart[]`` 把逻辑盘映射到"物理盘 + 分区号"，并启用 ``f_fdisk``
   * - ``FF_MIN_SS`` / ``FF_MAX_SS``
     - 支持的最小/最大扇区大小；两者相等时扇区大小是编译期常量，最省代码
   * - ``FF_LBA64``
     - 1 时扇区地址改为 64 位（必须同时开 exFAT），才能访问 2 TB 以上的盘
   * - ``FF_MIN_GPT``
     - 容量达到多少个扇区时，``f_mkfs`` / ``f_fdisk`` 自动改用 GPT
   * - ``FF_USE_TRIM``
     - 1 时删除文件会向设备发 ``CTRL_TRIM``，SSD 与 eMMC 上能延长寿命

系统配置
--------

.. list-table:: 系统级配置
   :header-rows: 1
   :widths: 28 72

   * - 宏
     - 说明
   * - ``FF_FS_TINY``
     - 1 时 ``FIL`` 不再带私有扇区缓存，改用卷窗口；省内存但切换文件时窗口频繁换入换出
   * - ``FF_FS_EXFAT``
     - 1 时支持 exFAT，文件大小变 64 位，目录项改为 85/C0/C1 结构
   * - ``FF_FS_NORTC``
     - 1 时没有 RTC，所有时间戳统一用 ``FF_NORTC_*`` 指定的固定值
   * - ``FF_FS_CRTIME``
     - 1 时 ``FILINFO`` 里额外提供创建时间
   * - ``FF_FS_NOFSINFO``
     - bit0 置位表示不信任 FSINFO 的空闲簇数（强制全表扫描）；bit1 表示不信任"下次分配位置"
   * - ``FF_FS_LOCK``
     - 大于 0 时启用文件共享锁，值为可同时打开的受控对象数
   * - ``FF_FS_REENTRANT``
     - 1 时启用可重入，需要四个互斥量函数；``FF_FS_TIMEOUT`` 是取锁超时（OS tick）

移植层：五个函数
----------------

``diskio.h`` 定义的全部契约就是下面五个函数，再加上几个 ``disk_ioctl`` 命令。

.. list-table:: 必须实现的磁盘接口
   :header-rows: 1
   :widths: 36 64

   * - 函数
     - 要点
   * - ``disk_initialize(pdrv)``
     - 上电、时钟、卡识别；失败返回带 ``STA_NOINIT`` 的状态
   * - ``disk_status(pdrv)``
     - 只报告状态位，不要做耗时操作——几乎每个 API 都会先调它
   * - ``disk_read(pdrv, buf, sector, count)``
     - 必须支持任意起点与多扇区连续读
   * - ``disk_write(pdrv, buf, sector, count)``
     - 只读配置下不会被调用；写保护返回 ``RES_WRPRT``
   * - ``disk_ioctl(pdrv, cmd, buf)``
     - 按命令实现，不支持的命令返回 ``RES_PARERR``

.. list-table:: FatFs 会真正调用的 ioctl 命令
   :header-rows: 1
   :widths: 30 46 24

   * - 命令
     - 用途
     - 何时必需
   * - ``CTRL_SYNC``
     - 把设备写缓存刷到介质
     - 非只读配置
   * - ``GET_SECTOR_COUNT``
     - 介质扇区总数
     - ``FF_USE_MKFS==1``
   * - ``GET_SECTOR_SIZE``
     - 扇区字节数
     - ``FF_MAX_SS != FF_MIN_SS``
   * - ``GET_BLOCK_SIZE``
     - 擦除块大小（扇区数），供 FAT 对齐
     - ``FF_USE_MKFS==1``
   * - ``CTRL_TRIM``
     - 通知设备某段扇区已作废
     - ``FF_USE_TRIM==1``

还需要由工程实现的用户函数（按配置决定是否必需）：

- ``get_fattime()``：``FF_FS_NORTC==0`` 时必须有，返回 DOS 格式的 32 位时间；
- ``ff_memalloc()`` / ``ff_memfree()``：``FF_USE_LFN==3`` 时必须有；
- ``ff_mutex_create/delete/take/give()``：``FF_FS_REENTRANT==1`` 时必须有，示例在 ``ffsystem.c``。

移植检查清单
------------

.. list-table:: 上线前逐项确认
   :header-rows: 1
   :widths: 25 75

   * - 检查项
     - 说明
   * - 扇区大小一致
     - ``FF_MIN_SS`` / ``FF_MAX_SS`` 与设备的实际扇区大小必须匹配，否则挂载会失败或读到错位数据
   * - 码页一致
     - ``FF_CODE_PAGE`` 与目标卷创建时使用的码页一致，否则中文 8.3 名会打不开
   * - 长名缓冲够大
     - ``FF_MAX_LFN`` 与 ``FF_LFN_BUF`` 至少覆盖实际文件名长度
   * - 互斥量成对
     - 可重入配置下 ``take`` 必须与 ``give`` 配对，失败路径也不能漏
   * - 掉电安全
     - 关键数据写入后显式 ``f_sync``；``disk_ioctl(CTRL_SYNC)`` 要真的把缓存刷下去
   * - 磁盘满处理
     - ``f_write`` 返回 ``FR_OK`` 但 ``bw < btw`` 表示写满，必须当成错误处理
   * - 版本一致
     - ``ff.c``、``ff.h``、``ffconf.h`` 三件套同批更新

.. warning::

   两个最常见的现场故障都与"缓存"有关。其一是 ``disk_write`` 只把数据交给设备的写缓存就返回成功，掉电后 FAT 与数据不一致；其二是 ``f_write`` 之后直接断电，没有 ``f_sync``，缓存里的最后一个扇区丢失。前者要在移植层实现真正的 ``CTRL_SYNC``，后者要在应用层养成同步习惯。
