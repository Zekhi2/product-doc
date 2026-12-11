.. _sec-mount:

挂载与卷管理
============

挂载是"把一块物理介质变成一个可用的逻辑盘"的过程：注册工作区、初始化设备、找到 FAT 卷、解析 BPB。本节还包括格式化与容量查询，它们都围绕"卷"这个层次。

.. index::
   single: f_mount
   single: 挂载

注册逻辑盘
----------

.. c:function:: FRESULT f_mount(FATFS *fs, const TCHAR *path, BYTE opt)

   把一个逻辑盘号与一个 ``FATFS`` 工作区关联起来，或解除关联。

   :param fs: 调用者提供的卷工作区；传 ``NULL`` 表示卸载该盘。
   :param path: 盘号或盘号前缀，如 ``"0:"``、``"SD:"``。不需要是完整路径。
   :param opt: 0 表示延迟挂载，第一次真正访问文件时才解析 BPB；1 表示立即挂载。
   :return: ``FR_OK`` 表示成功。

   卸载时会清掉该卷的文件锁表、销毁互斥量，并把 ``fs_type`` 置 0；工作区本身仍然归调用者所有。

.. note::

   延迟挂载（``opt=0``）的好处是启动时不碰磁盘，坏处是"盘有问题"这件事会推迟到第一次 ``f_open`` 才暴露。产品上通常两种都用：开机时延迟挂载，界面进入文件浏览前再显式调用一次 ``f_mount(fs, "0:", 1)``。

挂载流程
--------

``f_mount`` 只做登记；真正的解析在 ``mount_volume()`` 里，每次文件 API 进来都会先经过它一遍，已挂载的卷走快速返回路径。

.. code-block:: none
   :caption: mount_volume 的主要步骤

   解析逻辑盘号  ->  取卷互斥量（可重入配置）
   已挂载且设备仍在线？ -> 是：检查写保护后直接返回
   初始化物理盘（disk_initialize），核对写保护
   取扇区大小（可变扇区配置）
   find_volume()  ->  分辨 SFD / MBR / GPT，找到 FAT 卷的引导扇区
   解析 BPB        ->  volbase / fatbase / dirbase / database / csize / n_fatent
   读 FSINFO 或分配位图  ->  空闲簇数、下一次分配建议位置
   分配挂载 ID（Fsid）

分区形式的识别顺序在 ``check_fs()`` 与 ``find_volume()`` 里：先看 0 号扇区是不是 FAT 引导扇区（整盘一个卷的 SFD 情形）；不是则看是不是 0xEE 的保护性 MBR（GPT），最后按 MBR 的四个主分区逐个试探。FatFs 不支持扩展分区与逻辑分区，一个盘最多认四个主分区。

.. list-table:: 各种分区形式下 FatFs 的行为
   :header-rows: 1
   :widths: 24 45 31

   * - 形式
     - 识别方式
     - 可访问卷
   * - SFD
     - 0 号扇区直接是 FAT 引导扇区
     - 整盘一个卷
   * - MBR
     - 0 号扇区有分区表，四个主分区
     - 按 ``part`` 参数选一个
   * - GPT
     - 0xEE 保护性 MBR + GPT 头
     - 只认"MS 基本数据分区"类型

``FF_MULTI_PARTITION`` 打开后，逻辑盘号与"物理盘 + 分区号"的对应关系由 ``VolToPart[]`` 表决定；否则逻辑盘号就等于物理盘号，且分区号自动搜索。

容量与卷标
----------

.. c:function:: FRESULT f_getfree(const TCHAR *path, DWORD *nclst, FATFS **fatfs)

   查询剩余空闲簇数。

   :param path: 盘号前缀或任意路径，用来定位卷。
   :param nclst: 输出空闲簇个数。
   :param fatfs: 输出该卷的 ``FATFS`` 指针，便于用 ``csize`` 换算成字节。
   :return: ``FR_OK`` 表示成功。

   空闲字节数等于 ``*nclst * fs->csize * 扇区大小``。FAT32 优先读 FSINFO 里的计数，
   若 ``FF_FS_NOFSINFO`` 打开了对应位则强制全表扫描；exFAT 用分配位图统计。

.. c:function:: FRESULT f_getlabel(const TCHAR *path, TCHAR *label, DWORD *vsn)

   读卷标与卷序列号。

   :param label: 卷标输出缓冲区，可为 ``NULL``，表示只取序列号。
   :param vsn: 卷序列号输出，可为 ``NULL``。

.. c:function:: FRESULT f_setlabel(const TCHAR *label)

   设置卷标。FAT 卷改写根目录里的卷标项（没有就创建），exFAT 改写专门的一条目录项。

   :param label: 新卷标，需符合当前文件系统对长度与字符集的要求。

格式化
------

.. c:function:: FRESULT f_mkfs(const TCHAR *path, const MKFS_PARM *opt, void *work, UINT len)

   在指定盘上创建一个 FAT/FAT32/exFAT 卷。

   :param path: 盘号前缀，如 ``"0:"``。
   :param opt: 格式化参数（见下表）；传 ``NULL`` 表示全部用默认值。
   :param work: 工作缓冲区，至少 ``FF_MAX_SS`` 字节；``NULL`` 时在堆配置下临时申请。
   :param len: 工作缓冲区长度。
   :return: ``FR_OK`` 表示成功。

   ``f_mkfs`` 不是"清空文件"，而是重写卷结构：分区表（如需）→ 引导扇区 → FSINFO → FAT 表 → 根目录。它会按容量与簇大小的合理性自动选择 FAT12/16/32，除非在 ``opt`` 里写死。

.. list-table:: MKFS_PARM 的字段
   :header-rows: 1
   :widths: 24 76

   * - 字段
     - 说明
   * - ``fmt``
     - ``FM_FAT`` / ``FM_FAT32`` / ``FM_EXFAT`` 可组合，``FM_ANY`` 表示自动；``FM_SFD`` 表示不做分区表
   * - ``n_fat``
     - FAT 份数，0 表示默认 1 份（小于 2 MB 的卷）或 2 份
   * - ``align``
     - 数据区起始扇区的对齐粒度，0 表示自动（按簇大小对齐）
   * - ``n_root``
     - 根目录项数，0 表示默认（FAT12/16 约 512 项，FAT32 不适用）
   * - ``au_size``
     - 簇大小（字节），0 表示按卷容量自动选择

.. c:function:: FRESULT f_fdisk(BYTE pdrv, const LBA_t ptbl[], void *work)

   给物理盘写分区表，把一个盘切成若干主分区。

   :param pdrv: 物理盘号。
   :param ptbl: 分区大小表，最多四项（单位：扇区），遇 0 结束。
   :param work: 工作缓冲区，至少 ``FF_MAX_SS`` 字节。

   大容量盘（容量不小于 ``FF_MIN_GPT`` 个扇区）会自动改用 GPT，这也是 ``FF_LBA64`` 打开后才有的能力。

.. warning::

   ``f_mkfs`` 与 ``f_fdisk`` 会直接改写介质上的结构数据，且不可恢复。格式化前请确认盘号正确——把 ``"0:"`` 和 ``"1:"`` 弄反是这个 API 最常见的误操作。

容量换算示例
------------

.. code-block:: c
   :caption: 打印卷的剩余空间

   FATFS *fs;
   DWORD fre_clust;
   if (f_getfree("0:", &fre_clust, &fs) == FR_OK)
   {
       /* 每簇字节数 = 每簇扇区数 × 扇区字节数 */
       DWORD fre_bytes = (DWORD)(fre_clust * fs->csize) * 512;
       printf("free: %lu KB\n", fre_bytes / 1024);
   }

扇区大小在可变扇区配置下不一定是 512，严格的做法是从 ``FF_MAX_SS`` 与挂载时得到的 ``ssize`` 计算，或直接按 ``FF_MAX_SS`` 估算上界。
