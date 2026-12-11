.. _sec-appendix-glossary:

附录 B　术语表
==============

.. 注意：不要在这里另加 ``.. index::`` 手工索引条目。
   glossary 指令会为每个术语自动生成索引项，手工再加一条会让 makeindex
   认为是两条不同记录，索引页出现同页重复页码。

.. glossary::
   :sorted:

   卷（Volume）
      一块被格式化成 FAT 文件系统的逻辑存储单位，对应磁盘上的一个分区或整盘（SFD）。
      在 FatFs 里由 ``FATFS`` 对象表示。

   逻辑盘 / 物理盘
      逻辑盘是应用看到的盘号（``"0:"``、``"1:"``）；物理盘是实际的设备号（``pdrv``）。
      两者默认一一对应，启用 ``FF_MULTI_PARTITION`` 后可以多对多。

   BPB
      BIOS Parameter Block，引导扇区里描述卷几何结构的一组字段：扇区大小、每簇扇区数、
      FAT 份数、根目录项数、卷总扇区数等。FatFs 按字节偏移读取它。

   VBR
      Volume Boot Record，卷引导记录，即卷的第一个扇区。FAT 的 BPB 就在其中。

   簇（Cluster）
      数据分配的最小单位，由 ``csize`` 个连续扇区组成。簇号从 2 开始，0 与 1 被保留。

   簇链
      一个文件占用的簇通过 FAT 表串成的单向链，每个表项记录下一簇的簇号，
      末尾用结尾标记（EOC）结束。

   EOC
      End Of Chain，簇链结束标记：FAT12 为 0xFF8 以上、FAT16 为 0xFFF8 以上、
      FAT32 为 0x0FFFFFF8 以上，exFAT 为 0x7FFFFFFF。

   扇区窗口
      ``FATFS.win[]``，大小为 ``FF_MAX_SS``。所有元数据（BPB、FAT、目录）都先读进这个窗口
      再修改，由 ``move_window()`` 切换、``sync_window()`` 写回。

   SFN
      Short File Name，8.3 格式的短名：最多 8 字节名字 + 3 字节扩展名，空格填充。

   LFN
      Long File Name，长文件名。每个 LFN 目录项存放 13 个 UTF-16 字符，
      多个项按序号倒序排在对应 SFN 项之前，并携带 SFN 的校验和以确认归属。

   NSFLAG
      ``dp->fn[11]`` 里的名字状态位，记录这一段名字是否超长（``NS_LOSS``）、
      是否需要建长名项（``NS_LFN``）、是否是最后一段（``NS_LAST``）等。

   CLMT
      Cluster Link Map Table，簇链映射表。由 ``f_lseek(fp, CREATE_LINKMAP)`` 生成，
      记录每段连续簇的起点与长度，用于 ``FF_USE_FASTSEEK`` 快速定位。

   SFD
      Super Floppy Disk，整盘只有一个卷、没有分区表的形式。U 盘与 SD 卡上的单卷常见这种布局。

   GPT
      GUID Partition Table，新一代分区表。FatFs 只认其中的"MS 基本数据分区"类型，
      需要 ``FF_LBA64`` 与 exFAT 支持才能启用。

   分配位图
      exFAT 用来记录簇占用情况的位图，每个簇一位。与 FAT 表相比查找连续空闲区更快。

   流扩展项
      exFAT 目录项集合中的 C0 项，记录文件大小（64 位）、起始簇、是否连续分配等流信息。

   可重入
      同一卷可以被多个任务并发访问而不互相破坏。由 ``FF_FS_REENTRANT`` 打开，
      依靠用户实现的四个互斥量函数实现。

   文件共享锁
      ``FF_FS_LOCK`` 大于 0 时启用的机制：同一文件被写打开时拒绝其它打开，
      读打开时允许并发读，删除/改名与写打开互斥。

   延迟挂载
      ``f_mount(fs, path, 0)`` 只登记工作区、不解析 BPB，直到第一次真正访问该盘才挂载。
      可以缩短启动时间，但把"盘有问题"的发现时间推后了。

   同步
      把缓存里的数据与目录项写回介质。``f_sync`` 做文件级同步，
      ``disk_ioctl(CTRL_SYNC)`` 要求设备把写缓存也刷下去，两者缺一不可。
