.. _sec-tsdb:

TSDB：时序日志
==============

TSDB 保存一串带时间戳的日志（TSL，Time Series Log），适合记录传感器采样、事件流水等「只增不改」的数据。与 KVDB 不同，TSDB 的写入是纯追加，历史记录不会被覆盖，空间用尽后按滚动策略从头复用。实现在 ``fdb_tsdb.c``。

初始化
------

.. c:function:: fdb_err_t fdb_tsdb_init(fdb_tsdb_t db, const char *name, const char *path, fdb_get_time get_time, size_t max_len, void *user_data)

   初始化 TSDB 实例。

   :param db: 调用者提供的 :c:struct:`fdb_tsdb` 实例。
   :param name: 数据库名称，用于日志。
   :param path: FAL 模式下是分区名，文件模式下是目录。
   :param get_time: 获取时间戳的函数指针 :c:type:`fdb_get_time`，不能为 ``NULL``。
   :param max_len: 单条日志数据的最大长度，必须小于扇区大小。
   :param user_data: 用户数据。
   :return: :c:type:`fdb_err_t`，``FDB_NO_ERR`` 表示成功。

   初始化检查所有扇区头、确定最旧与当前扇区、读取最后时间戳 ``last_time``。若扇区头损坏且未设置 ``not_formatable``，会自动格式化全部扇区。默认 ``rollover = true``。

.. code-block:: c
   :caption: 定义时间回调并初始化 TSDB

   static time_t get_time(void)
   {
       return (time_t)rtc_get_timestamp();   /* 返回秒级时间戳 */
   }
   static struct fdb_tsdb tsdb;

   fdb_err_t err = fdb_tsdb_init(&tsdb, "sensor", "flashdb_ts", get_time, 64, NULL);

追加日志
--------

.. c:function:: fdb_err_t fdb_tsl_append(fdb_tsdb_t db, fdb_blob_t blob)

   追加一条日志，时间戳由 :c:member:`fdb_tsdb.get_time` 回调获取。

   :param blob: 由 :c:func:`fdb_blob_make` 构造，``buf`` 为数据、``size`` 为长度。
   :return: ``FDB_NO_ERR`` 成功；``FDB_WRITE_ERR`` 表示被拒绝（见下）。

.. c:function:: fdb_err_t fdb_tsl_append_with_ts(fdb_tsdb_t db, fdb_blob_t blob, fdb_time_t timestamp)

   追加一条带指定时间戳的日志。用于从外部系统导入历史数据，或时间源与 ``get_time`` 不同的场合。

.. warning::

   追加有两条硬性约束，违反时日志被直接丢弃并返回 ``FDB_WRITE_ERR``：

   1. 数据长度不得超过 ``max_len`` （定义 ``FDB_TSDB_FIXED_BLOB_SIZE`` 后必须恰好等于该固定值）；
   2. 时间戳必须严格大于最后一条日志的时间戳（``cur_time > last_time``）。相同时间戳也会被拒绝。

   时间戳类型是 :c:type:`fdb_time_t`，默认 32 位（到 2038 年），定义 ``FDB_USING_TIMESTAMP_64BIT`` 后为 64 位。

迭代
----

TSDB 提供三种迭代，全部通过回调逐个处理日志。回调返回 ``true`` 可提前终止迭代。

.. c:function:: void fdb_tsl_iter(fdb_tsdb_t db, fdb_tsl_cb cb, void *arg)

   正序迭代：从最旧扇区到当前扇区，扇区内从旧到新。

.. c:function:: void fdb_tsl_iter_reverse(fdb_tsdb_t db, fdb_tsl_cb cb, void *cb_arg)

   逆序迭代：从当前扇区往最旧扇区回溯，适合「取最近 N 条」的场景。

.. c:function:: void fdb_tsl_iter_by_time(fdb_tsdb_t db, fdb_time_t from, fdb_time_t to, fdb_tsl_cb cb, void *cb_arg)

   按时间区间迭代。特殊的约定是：**当 ``from > to`` 时自动变为逆序迭代**，区间解释为 ``[to, from]``。函数先用扇区首尾时间过滤掉无关扇区，再在扇区内二分定位起点（``search_start_tsl_addr``），比全表扫描快得多。

   :param from: 区间起点时间戳。
   :param to: 区间终点时间戳；小于 ``from`` 表示逆序。
   :param cb: 回调函数 :c:type:`fdb_tsl_cb`，返回 ``true`` 终止。

.. c:type:: bool fdb_tsl_cb(fdb_tsl_t tsl, void *arg)

   迭代回调原型。``tsl`` 指向当前日志，``arg`` 是迭代时传入的用户参数。返回 ``true`` 停止迭代。

.. code-block:: c
   :caption: 读取某条日志的数据并打印

   static bool print_tsl(fdb_tsl_t tsl, void *arg)
   {
       struct fdb_blob blob;
       char buf[64];
       fdb_tsl_to_blob(tsl, fdb_blob_make(&blob, buf, sizeof(buf)));
       size_t len = fdb_blob_read((fdb_db_t)&tsdb, &blob);
       printf("ts=%lld len=%u\n", (long long)tsl->time, (unsigned)len);
       return false;                 /* 继续迭代 */
   }

   fdb_tsl_iter_by_time(&tsdb, t_start, t_end, print_tsl, NULL);

.. note::

   迭代与追加都在锁内执行，回调期间锁不会释放。回调中不要调用会再次加锁的接口（如 :c:func:`fdb_tsl_append`），否则会死锁；如需处理数据，先拷贝出来，迭代结束后再操作。

状态与统计
----------

.. c:function:: fdb_err_t fdb_tsl_set_status(fdb_tsdb_t db, fdb_tsl_t tsl, fdb_tsl_status_t status)

   修改日志状态。除内置状态外，``FDB_TSL_USER_STATUS1`` 与 ``FDB_TSL_USER_STATUS2`` 供业务自定义（如标记「已上传云端」）。状态写入按写粒度提交，掉电可恢复。

.. c:function:: size_t fdb_tsl_query_count(fdb_tsdb_t db, fdb_time_t from, fdb_time_t to, fdb_tsl_status_t status)

   统计时间区间内指定状态的日志条数。实现是 :c:func:`fdb_tsl_iter_by_time` 加一个计数回调。

.. c:function:: size_t fdb_tsl_max_blob_count(fdb_tsdb_t db)

   按每条日志都取最大长度估算数据库容量上限：``扇区数 × (可用扇区空间 / 单条占用)``。实际可存条数通常更多（数据长度小于 ``max_len`` 时）。

.. c:function:: fdb_blob_t fdb_tsl_to_blob(fdb_tsl_t tsl, fdb_blob_t blob)

   把日志对象转换成 blob，回填 ``meta_addr`` 、 ``addr`` 、 ``len`` 三个字段（分别是索引地址、数据地址、数据长度），随后用 :c:func:`fdb_blob_read` 读出数据。

清理与控制
----------

.. c:function:: void fdb_tsl_clean(fdb_tsdb_t db)

   .. warning::

      清空 TSDB 全部数据，格式化所有扇区并重置时间戳，**不可恢复**。

.. c:function:: void fdb_tsdb_control(fdb_tsdb_t db, int cmd, void *arg)

   TSDB 运行期控制接口，命令常量定义在 ``fdb_def.h``。

.. list-table:: TSDB 控制命令
   :header-rows: 1
   :widths: 40 60

   * - 命令
     - 作用与调用时机
   * - ``FDB_TSDB_CTRL_SET_SEC_SIZE``
     - 设置扇区大小；初始化前调用。
   * - ``FDB_TSDB_CTRL_GET_SEC_SIZE``
     - 读取扇区大小到 ``arg``。
   * - ``FDB_TSDB_CTRL_SET_LOCK`` / ``SET_UNLOCK``
     - 注入加锁/解锁回调。
   * - ``FDB_TSDB_CTRL_SET_ROLLOVER``
     - 设置滚动覆盖开关；必须在初始化后调用（这是硬性要求，与多数命令相反）。
   * - ``FDB_TSDB_CTRL_GET_ROLLOVER``
     - 读取当前滚动覆盖开关。
   * - ``FDB_TSDB_CTRL_GET_LAST_TIME``
     - 读取最后一条日志的时间戳。
   * - ``FDB_TSDB_CTRL_SET_FILE_MODE``
     - 切换到文件模式；初始化前调用。
   * - ``FDB_TSDB_CTRL_SET_MAX_SIZE``
     - 文件模式下设置容量；初始化前调用。
   * - ``FDB_TSDB_CTRL_SET_NOT_FORMAT``
     - 禁止自动格式化；初始化前调用。

.. c:function:: fdb_err_t fdb_tsdb_deinit(fdb_tsdb_t db)

   反初始化，清除 ``init_ok`` 标志。再次使用前需重新初始化。

固定长度 blob
-------------

若所有日志长度相同（如固定结构的传感器采样），可定义 ``FDB_TSDB_FIXED_BLOB_SIZE``。此时索引节点不再存每条日志的地址与长度，而是按序号推算位置，**每条日志节省 8 字节 Flash**。代价是：所有日志长度必须严格等于该值，且该值一旦写入就不能更改，否则旧数据将无法正确解析。详见「移植与配置」一章。
