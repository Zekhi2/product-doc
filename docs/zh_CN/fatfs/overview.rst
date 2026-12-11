.. _sec-overview:

架构与工作对象
==============

FatFs 的分层非常克制：一个文件系统层，加上一层必须由移植者补齐的磁盘接口层。理解这三层之间的边界，比记住 API 更有用。

分层与调用关系
--------------

.. code-block:: none
   :caption: FatFs 的层次结构

   应用（你的代码）
     |  f_open / f_read / f_write / f_opendir ...
     v
   ff.c  文件系统层：路径解析、目录项、FAT 表、簇分配、缓存
     |  disk_initialize / disk_status / disk_read / disk_write / disk_ioctl
     v
   diskio.c  移植层：把"逻辑扇区读写"接到真实设备（SD、SPI Flash、NAND、RAM 盘）
     |
     v
   物理介质

这条边界只有一个约定：设备能被"按扇区号随机读写"。文件系统层不关心那是 SD 卡还是内存盘，移植层也不关心上层怎么组织目录。

三个工作对象
------------

FatFs 不使用堆。所有运行时状态都由调用者提供静态或局部的结构体，这一点对资源紧张的 MCU 很关键。

.. c:struct:: FATFS

   卷对象，一个已挂载的逻辑盘对应一个。体积最大，因为里面带着扇区窗口缓存。

   .. c:member:: BYTE fs_type

      卷类型：0 表示未挂载，1~4 分别是 FAT12、FAT16、FAT32、exFAT。

   .. c:member:: BYTE pdrv

      该卷所在的物理盘号，由挂载时根据逻辑盘号映射得到。

   .. c:member:: WORD csize

      每簇的扇区数。簇是分配的最小单位，``csize * 扇区大小`` 就是一簇的字节数。

   .. c:member:: DWORD n_fatent

      FAT 表项数，等于"簇数 + 2"。因为簇号从 2 开始，0 和 1 被保留。

   .. c:member:: LBA_t volbase

      卷起始扇区；``fatbase``、``dirbase``、``database`` 分别是 FAT 区、根目录区、数据区的起始扇区。

   .. c:member:: BYTE win[]

      扇区窗口。BPB、FAT、目录这些元数据都先读进这里再修改，是整份代码的核心缓存。

   .. c:member:: WORD id

      挂载标识。每次重新挂载都会变，用来识别"打开后又被重新挂载"的过期对象。

.. c:struct:: FIL

   文件对象。调用者分配，``f_open`` 初始化，``f_close`` 之后失效。

   .. c:member:: FSIZE_t fptr

      当前读写位置（文件内字节偏移），即 ``f_tell()`` 的返回值。

   .. c:member:: DWORD clust

      当前偏移所在的簇号，用来避免每次都从文件头沿 FAT 链走。

   .. c:member:: BYTE buf[]

      文件私有的扇区缓存。Tiny 配置（``FF_FS_TINY=1``）下没有这个成员，改用卷窗口。

   .. c:member:: DWORD *cltbl

      快速定位用的簇链映射表（CLMT），由应用通过 ``f_lseek(fp, CREATE_LINKMAP)`` 生成。

.. c:struct:: DIR

   目录对象，遍历时记录"读到哪一项"。

   .. c:member:: DWORD dptr

      当前目录项在目录内的字节偏移，32 字节一项。

   .. c:member:: BYTE fn[12]

      当前段的 8.3 名，第 12 个字节是名字状态位（``NS_*``），记录是否超长、是否需要建长名项等。

.. c:struct:: FILINFO

   目录项信息的输出结构：文件大小、DOS 日期时间、属性，以及长名 ``fname[]`` 与短名 ``altname[]``。

.. list-table:: 对象体积与放置建议
   :header-rows: 1
   :widths: 24 31 45

   * - 对象
     - 典型体积
     - 放置建议
   * - ``FATFS``
     - 数百字节（含 ``FF_MAX_SS`` 的窗口）
     - 每卷一个，放静态区；不要让它在栈上反复创建
   * - ``FIL``
     - 数十字节，Tiny 配置下再加 ``FF_MAX_SS``
     - 每个打开的文件一个，用完即关，避免长期占用
   * - ``DIR``
     - 数十字节
     - 遍历期间保持有效即可
   * - ``FILINFO``
     - ``FF_LFN_BUF + FF_SFN_BUF`` 左右
     - 关掉长名时可省几百字节

返回值与错误处理
----------------

所有 API 统一返回 ``FRESULT``。它把"磁盘出错""名字非法""对象失效"这些本该靠 errno 区分的状态压进一个枚举，调用方只需判断是否为 ``FR_OK``。

.. list-table:: 最常遇到的状态码
   :header-rows: 1
   :widths: 31 69

   * - 返回值
     - 常见成因
   * - ``FR_OK``
     - 成功
   * - ``FR_DISK_ERR``
     - 底层 ``disk_read`` / ``disk_write`` 返回了错误
   * - ``FR_NOT_READY``
     - 设备未初始化或没有介质（``STA_NOINIT`` / ``STA_NODISK``）
   * - ``FR_NO_FILE``
     - 文件名在目录里找不到
   * - ``FR_NO_PATH``
     - 路径中间某一级目录不存在
   * - ``FR_INVALID_NAME``
     - 名字含非法字符、为空，或把目录当成文件打开
   * - ``FR_DENIED``
     - 权限不足（只读属性、目录已满、磁盘已满）
   * - ``FR_EXIST``
     - 用 ``FA_CREATE_NEW`` 打开但对象已存在
   * - ``FR_NOT_ENABLED``
     - 该逻辑盘还没用 ``f_mount`` 注册过
   * - ``FR_NO_FILESYSTEM``
     - 盘上没有可识别的 FAT 卷（未格式化或分区不对）
   * - ``FR_INVALID_OBJECT``
     - 文件或目录对象已失效，最常见的原因是卷被重新挂载
   * - ``FR_TIMEOUT``
     - 可重入配置下拿不到卷互斥量
   * - ``FR_LOCKED``
     - 文件共享策略拒绝（``FF_FS_LOCK`` 生效时）

.. note::

   两个容易混淆的返回值：``FR_NO_FILE`` 是"最后一级找不到"，``FR_NO_PATH`` 是"路径中间断了"。前者可以配合 ``FA_CREATE_ALWAYS`` 直接创建，后者通常说明目录写错了。

内存与线程
----------

- **不动态分配**：除了 ``FF_USE_LFN=3`` 的长名缓冲和 ``f_mkfs`` 的可选工作区，FatFs 不在运行时申请内存。所有缓存都固定在对象里。
- **不是线程安全**：默认配置下，同一卷被多个任务同时访问会互相破坏。要做多任务访问，打开 ``FF_FS_REENTRANT`` 并实现四个互斥量函数，见「配置与移植」章。
- **卷级操作除外**：即使打开了可重入，``f_mount``、``f_mkfs``、``f_fdisk`` 也不是可重入的，必须在所有文件操作都停止时调用。

版本与配置
----------

``ff.h`` 里用 ``FF_DEFINED`` 记录接口版本，``ffconf.h`` 里用 ``FFCONF_DEF`` 记录配置版本，两者必须相等，否则编译时直接报 `Wrong configuration file`。这条检查专门用来防止"换了新的 ``ff.c`` 却忘了换 ``ffconf.h``"这类隐蔽问题。

本手册对应的版本是 R0.16：``ff.h`` 中 ``FF_DEFINED`` 为 80386，``ff.c`` 的头部标注为 R0.16 w/patch 2。
