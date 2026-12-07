# 讲义中的 /etc/ld.so.conf 与 ld.so.cache 在本实验中的实际做法

## 1. 讲义指向的机制（glibc）

Bootlin 讲义"交叉编译用户态库"一节要求：共享库装到目标机后，需让动态加载器能找到它，常规做法是

```
# 在 /etc/ld.so.conf 或 /etc/ld.so.conf.d/*.conf 中登记库目录
/opt/vendor/lib
# 之后生成缓存
ldconfig            # 生成 /etc/ld.so.cache，运行期由 ld.so 直接查表
```

原理：glibc 的 ld.so 运行期读取 `/etc/ld.so.cache` 中的"库名 -> 路径"映射表，`ldconfig` 负责扫描 conf 登记的目录并重建该缓存。改了库目录却不跑 `ldconfig`，加载就会失败。

## 2. 本实验的实际情况：不是 glibc

本项目工具链在实验 2 用 Crosstool-NG 自建，C 库是 musl 1.2.6，loader 为 `/lib/ld-musl-armhf.so.1`。musl 的动态加载器没有 `ld.so.conf` / `ld.so.cache` / `ldconfig` 这一套：

| 机制 | glibc | 本实验 musl |
|---|---|---|
| 库目录配置 | `/etc/ld.so.conf` + `/etc/ld.so.conf.d/*.conf` | `/etc/ld-musl-armhf.path`（文件名由 loader 名派生） |
| 缓存文件 | `/etc/ld.so.cache`（二进制，ldconfig 生成） | 无缓存，运行期每次直接读文本 |
| 重建命令 | `ldconfig` | 不需要，改完立即生效 |
| 目标机实测 | — | `ls /etc/ld.so.conf` -> No such file；`ls /sbin/ldconfig /usr/sbin/ldconfig` -> No such file |

### 2.1 本实验写入的实际文件

目标机 `/etc/ld-musl-armhf.path`（45 B，位于只读 SquashFS 根内；源文件 `build/sdrootfs/etc/ld-musl-armhf.path`）：

```
/lib:/usr/local/lib:/usr/lib:/opt/vendor/lib
```

- 格式：单行、冒号分隔的目录列表（亦支持多行）。
- `/opt/vendor/lib` 是本次为 zlib 新增的第三方库目录，用于演示"共享库放在非默认路径"。
- musl 找不到该文件时回退默认搜索路径 `/lib:/usr/local/lib:/usr/lib`。
- 生效方式：loader 每次启动进程时读取，无任何 `ldconfig` 步骤。

### 2.2 用行为等价验证（而不是只列出文件）

| 序号 | 操作 | 观测结果 | 说明 |
|---|---|---|---|
| 1 | `ldd /usr/bin/zlib-demo-dyn` | `libz.so.1 => /opt/vendor/lib/libz.so.1` | 库不在默认目录仍被解析，path 文件生效 |
| 2 | `LD_LIBRARY_PATH=/data/l2 ldd /usr/bin/zlib-demo-dyn` | `libz.so.1 => /data/l2/libz.so.1` | 环境变量优先级高于 path 文件，与 glibc 语义一致 |
| 3 | chroot 到只含 loader + libc + 程序的最小树（无 libz、无 path） | `Error loading shared library libz.so.1: No such file or directory`，退出码 127 | 等价于 glibc 下"库没登记且没跑 ldconfig" |
| 4 | 把 `libz.so.1.3.1` 放进该 chroot 的 `/usr/lib` 后再跑 | 成功，退出码 0 | 等价于 glibc 下"装到默认目录无需额外配置" |

## 3. 若换成 glibc 工具链，本环节应如何做（对照记录，未执行）

```
# 目标机上
echo /opt/vendor/lib > /etc/ld.so.conf.d/vendor.conf
ldconfig                       # 生成/更新 /etc/ld.so.cache
ldconfig -p | grep libz        # 确认缓存中已有条目
```

要点：
- `ldconfig` 必须由目标机执行（ABI、库格式需匹配），不能用宿主机的代替；
- 交叉编译时 `ldconfig` 属 C 库运行时组件，需从 sysroot 一并安装到 target；
- 只读 SquashFS 根上无法执行 `ldconfig`（写不了 `/etc/ld.so.cache`），必须改为"库放默认目录"、或在构建镜像阶段预生成 cache、或把 conf/cache 放到可写区并在启动早期挂载。这也是本实验用 musl 文本 path 文件更省事的原因。

## 4. 结论

- 讲义要求的目标——让目标机能找到非默认路径的共享库——已达成并通过行为验证；
- 机制随 C 库不同：glibc 走 `ld.so.conf` + `ldconfig` -> `ld.so.cache`；musl 走 `/etc/ld-musl-armhf.path`（文本、无缓存、无需重建）；
- 只读根场景下 musl 方案明显更适配；若必须用 glibc，需要额外处理 `/etc/ld.so.cache` 的可写性。
