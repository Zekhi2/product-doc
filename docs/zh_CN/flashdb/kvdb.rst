.. _sec-kvdb:

KVDB：键值存储
==============

KVDB 提供「字符串键 → 任意二进制值」的映射，是 FlashDB 最常用的引擎。本章按使用顺序讲：初始化时给默认键值、增删查改、遍历，以及运行期可调整的控制命令。所有接口都在 ``flashdb.h`` 中声明，实现在 ``fdb_kvdb.c``。

初始化
------

.. c:function:: fdb_err_t fdb_kvdb_init(fdb_kvdb_t db, const char *name, const char *path, struct fdb_default_kv *default_kv, void *user_data)

   初始化 KVDB 实例。

   :param db: 调用者提供的 :c:struct:`fdb_kvdb` 实例，不能被释放。
   :param name: 数据库名称，仅用于日志。
   :param path: FAL 模式下是分区名（如 ``"flashdb_kv"``）；文件模式下是存放目录。
   :param default_kv: 默认键值表，可为 ``NULL``；首次格式化或调用 :c:func:`fdb_kv_set_default` 时写入。
   :param user_data: 用户数据，保存在公共基类里，库不解释其含义。
   :return: :c:type:`fdb_err_t`，``FDB_NO_ERR`` 表示成功。

   初始化依次完成：绑定后端与扇区参数（``_fdb_init_ex``）、找最旧扇区、清缓存、加载并校验已有数据（``_fdb_kv_load``），必要时恢复中断的 GC 与未完成的删除。重复调用是幂等的——检测到 ``init_ok`` 后直接返回成功。

默认键值表
~~~~~~~~~~

默认键值通过 :c:struct:`fdb_default_kv` 传入，它把一组默认项交给库，在格式化之后逐条写入。注意默认项里的 ``value_len`` 为 0 时按 C 字符串处理（取 ``strlen``），非 0 时按二进制长度处理——这是兼容旧版本的约定。

.. code-block:: c
   :caption: 定义并初始化带默认值的 KVDB

   static struct fdb_default_kv_node default_kv_node[] = {
       {"boot_count", (void *)"0", 0},         /* value_len=0，按字符串写入 */
       {"device_id",  (void *)"ABC123", 0},
   };
   static struct fdb_default_kv default_kv = {
       .kvs = default_kv_node,
       .num = sizeof(default_kv_node) / sizeof(default_kv_node[0]),
   };
   static struct fdb_kvdb kvdb;

   fdb_err_t err = fdb_kvdb_init(&kvdb, "env", "flashdb_kv", &default_kv, NULL);
   if (err != FDB_NO_ERR)
   {
       /* 处理初始化失败：分区不存在、布局不合法等 */
   }

:c:function:: fdb_err_t fdb_kv_set_default(fdb_kvdb_t db)

   恢复出厂设置：格式化所有扇区，重新写入默认键值表。

   .. warning::

      该操作会**清空数据库中所有键值**，不可撤销。调用前确认业务上允许丢失全部配置。

增删改查
--------

库提供两套读写接口：字符串版（``fdb_kv_get`` / ``fdb_kv_set``）适合配置项，blob 版（``fdb_kv_get_blob`` / ``fdb_kv_set_blob``）适合任意二进制数据。两套接口操作的是同一份数据。

.. c:function:: fdb_err_t fdb_kv_set(fdb_kvdb_t db, const char *key, const char *value)

   设置字符串键值。内部把 ``value`` 包成 blob（长度为 ``strlen(value)``）后调用 :c:func:`fdb_kv_set_blob`。

   :param value: 值字符串；传 ``NULL`` 等价于调用 :c:func:`fdb_kv_del` 删除该键。
   :return: 写入结果，空间不足返回 ``FDB_SAVED_FULL``。

.. c:function:: fdb_err_t fdb_kv_set_blob(fdb_kvdb_t db, const char *key, fdb_blob_t blob)

   设置二进制键值。同名键存在时走「建新→删旧」流程（见「存储布局与掉电安全」），掉电安全由多阶段状态保证。

   :param blob: 由 :c:func:`fdb_blob_make` 构造，``buf`` 为数据源、``size`` 为字节数。

.. c:function:: size_t fdb_kv_get_blob(fdb_kvdb_t db, const char *key, fdb_blob_t blob)

   按键读取二进制值到 ``blob->buf``。

   :return: 实际读入的字节数；键不存在返回 0。读取长度取 ``blob->size`` 与值实际长度中较小者，同时把真实长度写回 ``blob->saved.len``。

   调用者应先增大 ``blob->size`` 读取一次，从 ``saved.len`` 得知真实长度后再分配缓冲区读第二次——这与标准 C 库 ``snprintf`` 的两遍用法类似。

.. c:function:: char *fdb_kv_get(fdb_kvdb_t db, const char *key)

    convenience 接口：读取字符串值，返回指向内部静态缓冲区的指针。

   .. warning::

      该函数**已废弃且不可重入**：返回值指向函数内的静态数组，长度上限为 ``FDB_STR_KV_VALUE_MAX_SIZE`` （默认 128），下次调用会覆盖它；值不是可打印字符串时返回 ``NULL``。新代码请用 :c:func:`fdb_kv_get_blob`。

.. c:function:: fdb_err_t fdb_kv_del(fdb_kvdb_t db, const char *key)

   删除键。键不存在返回 ``FDB_KV_NAME_ERR``。删除是「标记删除 + 扇区置脏」，空间由后续 GC 回收。

对象级接口
----------

有时需要拿到节点的元信息（状态、CRC、地址）而不只是值，这时用对象级接口。

.. c:function:: fdb_kv_t fdb_kv_get_obj(fdb_kvdb_t db, const char *key, fdb_kv_t kv)

   查找键并把节点信息填充到调用者提供的 :c:struct:`fdb_kv` 结构体，成功返回 ``kv``，未找到返回 ``NULL``。

.. c:function:: fdb_blob_t fdb_kv_to_blob(fdb_kv_t kv, fdb_blob_t blob)

   把 KV 对象转换成 blob，回填 ``meta_addr``、``addr``、``len``，便于随后用 :c:func:`fdb_blob_read` 直接读值。

遍历
----

KVDB 支持应用驱动的遍历：由调用者提供迭代器，逐次调用推进。相比一次性读取，遍历期间可临时启用读缓存，适合加载配置表到内存。

.. c:function:: fdb_kv_iterator_t fdb_kv_iterator_init(fdb_kvdb_t db, fdb_kv_iterator_t itr)

   初始化迭代器：把当前节点地址清零，从 ``oldest_addr`` 所在扇区头部开始。

.. c:function:: bool fdb_kv_iterate(fdb_kvdb_t db, fdb_kv_iterator_t itr)

   推进迭代器到下一个有效 KV（状态为 WRITE 且 CRC 正确），结果放在 ``itr->curr_kv``。

   :return: 还有下一个有效 KV 时返回 ``true``；遍历完所有扇区返回 ``false``。

   迭代器同时统计 ``iterated_cnt``、``iterated_obj_bytes``、``iterated_value_bytes``，遍历结束可直接读取用于容量分析。

.. code-block:: c
   :caption: 遍历全部键值并打印

   struct fdb_kv_iterator itr;
   fdb_kv_iterator_init(&kvdb, &itr);
   while (fdb_kv_iterate(&kvdb, &itr))
   {
       struct fdb_kv *kv = &itr.curr_kv;
       printf("%.*s : %u bytes\n", kv->name_len, kv->name, kv->value_len);
   }
   printf("total %u KVs, %u bytes values\n",
          itr.iterated_cnt, (unsigned)itr.iterated_value_bytes);

:c:function:: void fdb_kv_print(fdb_kvdb_t db)

   调试接口：遍历并打印所有键值与占用的 Flash 空间。值不是可打印字符串时只显示 blob 地址与长度。

完整性检查
----------

.. c:function:: fdb_err_t fdb_kvdb_check(fdb_kvdb_t db)

   遍历所有扇区与节点并逐一校验 CRC，用于上电自检或诊断数据损坏。发现错误返回 ``FDB_READ_ERR``。该接口只读，不会自动修复。

控制命令
--------

:c:func:`fdb_kvdb_control` 在运行期读写数据库参数，命令常量定义在 ``fdb_def.h``。

.. c:function:: void fdb_kvdb_control(fdb_kvdb_t db, int cmd, void *arg)

   :param cmd: 控制命令，见下表。
   :param arg: 命令参数指针，类型随命令而变。

.. list-table:: KVDB 控制命令
   :header-rows: 1
   :widths: 40 60

   * - 命令
     - 作用与调用时机
   * - ``FDB_KVDB_CTRL_SET_SEC_SIZE``
     - 设置扇区大小；必须在初始化前调用，否则断言失败。
   * - ``FDB_KVDB_CTRL_GET_SEC_SIZE``
     - 读取当前扇区大小到 ``arg`` （``uint32_t *``）。
   * - ``FDB_KVDB_CTRL_SET_LOCK``
     - 注入加锁回调；参数为函数指针。
   * - ``FDB_KVDB_CTRL_SET_UNLOCK``
     - 注入解锁回调；参数为函数指针。
   * - ``FDB_KVDB_CTRL_SET_FILE_MODE``
     - 切换到文件模式；必须在初始化前调用。
   * - ``FDB_KVDB_CTRL_SET_MAX_SIZE``
     - 文件模式下设置数据库最大容量；初始化前调用。
   * - ``FDB_KVDB_CTRL_SET_NOT_FORMAT``
     - 设置「不允许格式化」；初始化前调用。置位后数据损坏时初始化失败而非自动清空。

.. note::

   除 ``LOCK`` / ``UNLOCK`` 外，上表命令几乎都要求在 :c:func:`fdb_kvdb_init` 之前调用（这是硬性要求），因为扇区大小、容量、模式都参与初始化布局计算，运行中修改会破坏已有数据。源码里用 ``FDB_ASSERT(db->parent.init_ok == false)`` 强制这一点。

反初始化
--------

.. c:function:: fdb_err_t fdb_kvdb_deinit(fdb_kvdb_t db)

   释放读缓存、清除 ``init_ok`` 标志。反初始化后需要再次调用 :c:func:`fdb_kvdb_init` 才能使用。
