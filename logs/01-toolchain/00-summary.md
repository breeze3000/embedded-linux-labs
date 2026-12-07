# Lab 2 / P1 —— Crosstool-NG ARM 交叉工具链构建总结

- 执行日期：2026-12-06
- 构建主机：WSL2 Ubuntu 22.04 (x86_64)，内核 6.18.33.2-microsoft-standard-WSL2
- 目标三元组：`arm-training-linux-musleabihf`
- 构建工具：crosstool-NG（源码位于 `/home/user/embedded-linux-labs/build/ctng-src`）
- 构建耗时：34m45s，退出码 `BUILD_RC=0`

## 1. 结论

工具链构建成功并通过运行级验证：生成的 `hello` 为 32 位 ARM EABI5 动态可执行文件，解释器为 `/lib/ld-musl-armhf.so.1`；
经 `qemu-arm -L <sysroot>` 运行输出 `Hello world!`，返回码 0。静态变体同样返回 0。

## 2. 关键参数（与实验 2 要求对照）

| 要求 | 实际配置 | 状态 |
|---|---|---|
| C 库 musl | `CT_LIBC_MUSL=y`，`CT_LIBC="musl"` | 满足 |
| 工具链别名 `arm-linux` | `CT_TARGET_ALIAS="arm-linux"` | 满足 |
| 内核头文件不新于 6.1 | `CT_LINUX_V_6_1=y`，`CT_LINUX_VERSION="6.1.175"`，实际头文件 `LINUX_VERSION_CODE=393647`（= 6.1.175） | 满足 |
| 安装于 `$HOME/x-tools` | `/home/user/x-tools/arm-training-linux-musleabihf` | 满足 |

其他版本：binutils 2.47、gcc 16.2.0、musl 1.2.6，CPU cortex-a9 / 32 位 / neon / hard-float，启用 C++。

## 3. 落盘位置与占用

- 工具链根：`/home/user/x-tools/arm-training-linux-musleabihf`，合计 **317M**
  - `bin` 约 55–73M、`lib` 28M、`libexec` 114M、`arm-training-linux-musleabihf/`（含 sysroot）120M，其中 `sysroot` 85M
- 收尾软链：`bin/arm-linux-gcc -> arm-training-linux-musleabihf-gcc`
- sysroot：`/home/user/x-tools/arm-training-linux-musleabihf/arm-training-linux-musleabihf/sysroot`
- 验证产物留存：`/home/user/embedded-linux-labs/lab/lab1/toolchain-hello/{hello.c,hello,hello.static}`

## 4. 验证证据

`file` 输出：

```
hello: ELF 32-bit LSB executable, ARM, EABI5 version 1 (SYSV), dynamically linked,
       interpreter /lib/ld-musl-armhf.so.1, not stripped
hello.static: ELF 32-bit LSB executable, ARM, EABI5 version 1 (SYSV), statically linked,
       with debug_info, not stripped
```

运行输出：

```
$ qemu-arm -L /home/user/x-tools/arm-training-linux-musleabihf/arm-training-linux-musleabihf/sysroot hello
Hello world!
QEMU_RC=0

$ qemu-arm hello.static
Hello world!
STATIC_RC=0
```

不加 `-L` 时按预期报 `arm-binfmt-P: Could not open '/lib/ld-musl-armhf.so.1': No such file or directory`（RC=255），
说明动态链接的 musl 解释器必须通过 sysroot 解析，属正常现象。

## 5. 日志清单（本目录）

| 文件 | 大小 | 内容 |
|---|---|---|
| `00-summary.md` | 本文件 | 构建总结与验证证据 |
| `01-bootstrap-build.log` | 11K | crosstool-NG 源码下载与 bootstrap 构建 |
| `01-ctng-config-snapshot.config` | 28K | `.config` 快照 |
| `02-build.log` | 3.2M | 主体构建输出 |
| `03-build.log` | 8.0K | 收尾构建阶段与 BUILD_RC |
| `04-verify.log` | 4.0K | 工具链目录、别名、组件版本核对 |
| `05-hello-verify.log` | 4.0K | hello 编译、file/readelf、qemu-arm 运行 |
| `06-final-config.txt` | 522B | 关键配置项摘录 |
| `07-verify-rerun.log` | — | 独立复跑验证（file + qemu-arm + 目录占用） |

## 6. 复现命令

```bash
export PATH=/home/user/x-tools/arm-training-linux-musleabihf/bin:$PATH
arm-linux-gcc -o hello hello.c
file hello
qemu-arm -L "$(arm-linux-gcc -print-sysroot)" ./hello
```