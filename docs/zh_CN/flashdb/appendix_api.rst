.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出 ``flashdb.h`` 中的全部公共接口，与头文件一一对应。函数签名、参数与行为细节见正文各章，这里只做速查。

实例初始化与控制
----------------

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``fdb_err_t fdb_kvdb_init(db, name, path, default_kv, user_data)``
     - 初始化 KVDB 实例
   * - ``void fdb_kvdb_control(db, cmd, arg)``
     - 读取/设置 KVDB 参数（扇区大小、锁、文件模式等）
   * - ``fdb_err_t fdb_kvdb_check(db)``
     - 校验所有 KV 节点的 CRC
   * - ``fdb_err_t fdb_kvdb_deinit(db)``
     - 反初始化 KVDB
   * - ``fdb_err_t fdb_tsdb_init(db, name, path, get_time, max_len, user_data)``
     - 初始化 TSDB 实例
   * - ``void fdb_tsdb_control(db, cmd, arg)``
     - 读取/设置 TSDB 参数（含 rollover、最后时间）
   * - ``fdb_err_t fdb_tsdb_deinit(db)``
     - 反初始化 TSDB

Blob 接口
---------

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``fdb_blob_t fdb_blob_make(blob, value_buf, buf_len)``
     - 把内存块包装成 blob（不拷贝数据）
   * - ``size_t fdb_blob_read(db, blob)``
     - 按 blob 中记录的地址读回数据

KVDB 读写
---------

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - 接口
     - 说明
   * - ``fdb_err_t fdb_kv_set(db, key, value)``
     - 设置字符串键值；``value`` 为 NULL 时删除
   * - ``fdb_err_t fdb_kv_set_blob(db, key, blob)``
     - 设置二进制键值
   * - ``char *fdb_kv_get(db, key)``
     - 读取字符串值（已废弃、不可重入）
   * - ``size_t fdb_kv_get_blob(db, key, blob)``
     - 读取二进制值，返回实际长度
   * - ``fdb_kv_t fdb_kv_get_obj(db, key, kv)``
     - 取节点对象（含状态、CRC、地址）
   * - ``fdb_blob_t fdb_kv_to_blob(kv, blob)``
     - 把 KV 对象转换成 blob
   * - ``fdb_err_t fdb_kv_del(db, key)``
     - 删除键
   * - ``fdb_err_t fdb_kv_set_default(db)``
     - 恢复默认键值（清空全部数据）
   * - ``void fdb_kv_print(db)``
     - 打印全部键值与占用空间（调试用）
   * - ``fdb_kv_iterator_t fdb_kv_iterator_init(db, itr)``
     - 初始化 KV 迭代器
   * - ``bool fdb_kv_iterate(db, itr)``
     - 推进迭代器到下一个有效 KV

TSDB 读写
---------

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - 接口
     - 说明
   * - ``fdb_err_t fdb_tsl_append(db, blob)``
     - 追加日志，时间戳由 ``get_time`` 回调取得
   * - ``fdb_err_t fdb_tsl_append_with_ts(db, blob, timestamp)``
     - 追加带指定时间戳的日志
   * - ``void fdb_tsl_iter(db, cb, arg)``
     - 正序遍历全部日志
   * - ``void fdb_tsl_iter_reverse(db, cb, arg)``
     - 逆序遍历全部日志
   * - ``void fdb_tsl_iter_by_time(db, from, to, cb, arg)``
     - 按时间区间遍历；``from > to`` 时为逆序
   * - ``size_t fdb_tsl_query_count(db, from, to, status)``
     - 统计区间内指定状态的日志条数
   * - ``size_t fdb_tsl_max_blob_count(db)``
     - 估算可容纳的日志条数上限
   * - ``fdb_err_t fdb_tsl_set_status(db, tsl, status)``
     - 修改日志状态
   * - ``fdb_blob_t fdb_tsl_to_blob(tsl, blob)``
     - 把日志对象转换成 blob
   * - ``void fdb_tsl_clean(db)``
     - 清空全部日志（不可恢复）

工具
----

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``uint32_t fdb_calc_crc32(crc, buf, size)``
     - 计算/增量计算 CRC32，首次 ``crc`` 传 0

类型与状态码
------------

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - 类型/枚举
     - 说明
   * - ``fdb_err_t``
     - 公共错误码，见「架构与核心对象」一章
   * - ``fdb_time_t``
     - 时间戳类型，默认 int32_t，64 位模式为 int64_t
   * - ``fdb_get_time``
     - 取时间戳的函数指针类型
   * - ``fdb_kv_status_t``
     - KV 节点六态状态
   * - ``fdb_tsl_status_t``
     - TSL 节点六态状态（含两个用户自定义态）
   * - ``fdb_sector_store_status_t``
     - 扇区存储状态：UNUSED / EMPTY / USING / FULL
   * - ``fdb_sector_dirty_status_t``
     - 扇区脏状态，GC 的触发依据
   * - ``fdb_db_type``
     - 数据库类型：``FDB_DB_TYPE_KV`` / ``FDB_DB_TYPE_TS``
