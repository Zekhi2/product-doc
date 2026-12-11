.. _sec-file:

文件读写
========

文件 API 的用法与标准 C 的 ``fopen`` / ``fread`` 很像，但有三处必须自己管好：打开模式、指针位置、关闭前同步。

.. index::
   single: f_open
   single: 文件读写

打开与关闭
----------

.. c:function:: FRESULT f_open(FIL *fp, const TCHAR *path, BYTE mode)

   打开或创建文件。

   :param fp: 调用者提供的空文件对象。
   :param path: 文件路径，绝对或相对（取决于 ``FF_FS_RPATH``）。
   :param mode: 访问权限与打开方式的组合，见下表。
   :return: ``FR_OK`` 表示成功；失败时 ``fp`` 会被置为无效对象。

.. list-table:: 打开模式组合
   :header-rows: 1
   :widths: 30 70

   * - 标志
     - 语义
   * - ``FA_READ``
     - 只读权限，可与下面任一打开方式组合
   * - ``FA_WRITE``
     - 写权限，同样可组合
   * - ``FA_OPEN_EXISTING``
     - 只打开已存在的文件（默认值，等于 0），不存在则返回 ``FR_NO_FILE``
   * - ``FA_CREATE_NEW``
     - 必须新建；已存在则返回 ``FR_EXIST``
   * - ``FA_CREATE_ALWAYS``
     - 总是新建：已存在则先截断（释放原有簇链）
   * - ``FA_OPEN_ALWAYS``
     - 有则打开，无则创建
   * - ``FA_OPEN_APPEND``
     - 打开后把读写指针移到文件末尾（内部置 ``FA_SEEKEND``）

``f_open`` 里做了几件容易被忽略的事：检查同名对象是不是目录（是则拒绝）、检查只读属性（写模式打开只读文件返回 ``FR_DENIED``）、按 ``FF_FS_LOCK`` 登记共享锁、把目录项位置记到 ``fp->dir_sect`` / ``fp->dir_ptr`` 以便后面回写文件大小。``FA_OPEN_APPEND`` 还会顺着簇链一路走到文件尾，代价与文件大小成正比，超大文件慎用。

.. c:function:: FRESULT f_close(FIL *fp)

   关闭文件：先把缓存与目录项落盘（内部调用 ``f_sync``），再释放共享锁、让对象失效。

   :return: ``FR_OK`` 表示成功。

   即使不调用 ``f_close`` 也不会立刻损坏卷，但缓存里的数据可能还没写回；掉电敏感的场景请显式关闭或同步。

读写
----

.. c:function:: FRESULT f_read(FIL *fp, void *buff, UINT btr, UINT *br)

   从当前指针位置读数据。

   :param buff: 接收缓冲区。
   :param btr: 想读的字节数。
   :param br: 实际读到的字节数（到文件尾时可能小于 ``btr``）。
   :return: ``FR_OK`` 表示成功。

   实现上优先走"整扇区直读"：一次能读满多个扇区时直接调用 ``disk_read`` 到用户缓冲区；
   不足一个扇区的零头才从文件缓存里拷。因此读大块数据几乎不产生额外拷贝。

.. c:function:: FRESULT f_write(FIL *fp, const void *buff, UINT btw, UINT *bw)

   向当前指针位置写数据。

   :param buff: 待写入的数据。
   :param btw: 想写的字节数。
   :param bw: 实际写入的字节数（磁盘满时会小于 ``btw``）。
   :return: ``FR_OK`` 表示成功。

   越过簇边界时用 ``create_chain`` 延伸簇链；磁盘满（新簇分配返回 0）就提前结束，
   并把已写入量通过 ``bw`` 告诉调用者。注意：写成功只代表数据进了缓存，
   要保证落盘还需 ``f_sync``。

.. c:function:: FRESULT f_sync(FIL *fp)

   把文件的缓存数据、大小与时间戳写回介质。

   :return: ``FR_OK`` 表示成功。

   典型用法是"写完一批关键数据就同步一次"，把掉电丢数据的窗口从"整个文件"缩小到"最后一批"。

.. code-block:: c
   :caption: 典型的写入流程

   FIL fp;
   UINT bw;
   if (f_open(&fp, "0:/log.txt", FA_WRITE | FA_OPEN_ALWAYS) == FR_OK)
   {
       f_lseek(&fp, f_size(&fp));      /* 追加到末尾 */
       f_write(&fp, buf, len, &bw);
       f_sync(&fp);                    /* 关键数据先落盘 */
       f_close(&fp);
   }

定位、扩展与截断
----------------

.. c:function:: FRESULT f_lseek(FIL *fp, FSIZE_t ofs)

   移动读写指针，并在需要时扩展文件。

   :param ofs: 目标偏移（从文件头算起）。
   :return: ``FR_OK`` 表示成功。

   三个要点：

   - 向后越过文件末尾时，文件会被扩展，新区域填 0（这是 FAT 的语义，写入前不必手动清零）；
   - 定位按簇跳跃，不会逐字节移动，因此大文件寻址也很快；
   - 传 ``CREATE_LINKMAP``（即 ``(FSIZE_t)-1``）时改为生成 CLMT 簇链映射表，供 ``FF_USE_FASTSEEK`` 加速后续定位。

.. c:function:: FRESULT f_truncate(FIL *fp)

   把文件截断到当前指针位置，释放其后的簇链。

   :return: ``FR_OK`` 表示成功。

   常用于"原地重写文件"：定位到 0、截断、再写入，比"删除重建"少了目录项层面的抖动。

.. c:function:: FRESULT f_expand(FIL *fp, FSIZE_t fsz, BYTE opt)

   为文件预分配一段连续空间（``FF_USE_EXPAND``）。

   :param fsz: 期望的文件大小。
   :param opt: 1 表示立即写 FAT 链，0 表示只做预留。

   音视频录制、数据记录仪这类"先占空间再顺序写"的场景用它，可以避免写到一半发现碎片化
   或磁盘不足。返回成功后文件大小即为 ``fsz``。

.. c:function:: FRESULT f_forward(FIL *fp, UINT (*func)(const BYTE*, UINT), UINT btf, UINT *bf)

   把文件数据直接转发给回调函数，不经过用户缓冲区。

   :param func: 回调，参数为数据指针与长度，返回需要消费的字节数。
   :param btf: 想转发的字节数。
   :param bf: 实际转发的字节数。

   用于"边读边发"的场景（串口、网络、DMA），省掉一次内存拷贝。

目录项层面的操作
----------------

下面这些 API 只动目录项与时间戳，不涉及文件内容。

.. c:function:: FRESULT f_stat(const TCHAR *path, FILINFO *fno)

   取文件或目录的信息。

   :param fno: 输出缓冲区；传 ``NULL`` 时只检查对象是否存在。

.. c:function:: FRESULT f_unlink(const TCHAR *path)

   删除文件或空目录。

   :return: ``FR_DENIED`` 表示只读属性、目录非空，或被共享锁占用。

   删除顺序是"先抹目录项，再释放簇链"，中途掉电最多留下无法访问的孤儿簇，不会破坏目录结构。

.. c:function:: FRESULT f_rename(const TCHAR *path_old, const TCHAR *path_new)

   改名或移动对象。

   同一目录内改名只是重写目录项；跨目录移动则是"在新目录登记一份 + 删掉旧的"。
   改名目录时，还要修正它内部 ``..`` 项指向的父目录簇号。

.. c:function:: FRESULT f_chmod(const TCHAR *path, BYTE attr, BYTE mask)

   修改属性位。

   :param attr: 要设置的属性（``AM_RDO`` / ``AM_HID`` / ``AM_SYS`` / ``AM_ARC``）。
   :param mask: 只修改这几位，其余保持不变。

.. c:function:: FRESULT f_utime(const TCHAR *path, const FILINFO *fno)

   修改"最后修改时间"。

   :param fno: 只需填 ``fdate`` / ``ftime`` 两个字段。

字符串 I/O
----------

打开 ``FF_USE_STRFUNC`` 后可以用一组"像 stdio 一样"的函数，它们内部都经过缓冲，只在
缓冲区满或关闭时才发现写盘动作。

.. c:function:: int f_putc(TCHAR c, FIL *fp)

   写一个字符；成功返回字符本身，失败返回 EOF。

.. c:function:: int f_puts(const TCHAR *str, FIL *fp)

   写一个字符串；返回写入的字符数，失败返回 EOF。

.. c:function:: int f_printf(FIL *fp, const TCHAR *str, ...)

   精简版 ``printf``，支持 ``%d`` ``%u`` ``%x`` ``%s`` ``%c`` 以及可选的浮点格式。

   ``FF_PRINT_FLOAT`` 决定是否编入浮点输出（会显著增加代码体积），``FF_PRINT_LLI`` 决定是否支持 64 位整数。

.. c:function:: TCHAR* f_gets(TCHAR *buff, int len, FIL *fp)

   读一行：读满 ``len - 1`` 个字符或遇到换行即返回；到文件尾且一个字都没读到时返回 ``NULL``。

.. warning::

   ``f_gets`` 遇到 ``'\n'`` 会把它一起放进缓冲区。逐行解析时记得自己去掉行尾的
   ``\r\n``，否则比较字符串时会莫名不相等。
