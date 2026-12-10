# 日志脱敏记录

发布前对 `logs/` 下全部文本日志、`scripts/` 与 `docs/` 做统一脱敏。
目标是去掉"这台机器是谁的"这类环境指纹，同时**不改动命令与命令输出本身的语义**。

## 1. 替换规则与实际命中

| # | 规则 | 原值（示例） | 替换为 | 命中次数 |
|---|---|---|---|---|
| 1 | 本地用户 ID | 32 位大写十六进制串 | `LOCALUSERID` | 6 |
| 2 | 会话 ID | `conv_` 开头的会话标识 | `SESSIONID` | 6 |
| 3 | Windows 家目录（WSL 路径） | `/mnt/c/Users/<user>` | `/home/user` | 6 |
| 4 | Windows 家目录（反斜杠路径） | `C:\Users\<user>` | `C:\Users\user` | 0 |
| 5 | Linux 家目录 | `/home/<user>` | `/home/user` | 3597 |
| 6 | 用户名（兜底，含 `owner=`、`ps` 输出） | `<user>` | `user` | 285 |
| 7 | 主机名 | 出现在 `uname`、`root@<host>`、autoconf hostname | `wsl-host` | 32 |
| 8 | 网卡 MAC | QEMU 默认网卡地址 | `52:54:00:00:00:01` | 88 |
| 9 | FAT 文件系统 UUID | `XXXX-XXXX` 形式 | `0000-0000` | 6 |
| 10 | ext4 数据分区 UUID | 36 位 UUID | `00000000-0000-4000-8000-000000000003` | 2 |
| 11 | 文件系统 UUID（u1） | 36 位 UUID | `00000000-0000-4000-8000-000000000001` | 2 |
| 12 | 文件系统 UUID（u2） | 36 位 UUID | `00000000-0000-4000-8000-000000000002` | 2 |
| 13 | 磁盘标识符 | `0x` 加 8 位十六进制 | `0x00000000` | 11 |

说明：为避免二次泄露，本文件不重复记录被替换的原值本身；原始值仅存在于仓库之外的备份归档中。
替换按上表顺序执行（先长后短），避免路径前缀被短规则截断产生残缺路径。

## 2. 覆盖范围

| 项 | 数值 |
|---|---|
| 扫描文件数（`logs/`、`scripts/`、`docs/` 中的文本文件） | 166 |
| 实际被修改的文件 | 100（全部位于 `logs/`） |
| 脚本文件 | 14 个被改写，但均为**路径参数化**而非占位符替换（见第 3 节） |
| 跳过的非文本文件 | ELF 产物、`.pyc`、无法按 UTF-8 解码的二进制；这些已被 `.gitignore` 排除 |

## 3. 脚本的处理方式：参数化而非脱敏

脚本不做字符串替换，而是去掉硬编码的家目录，改成运行时可推导 / 可覆盖：

| 原写法 | 现写法 |
|---|---|
| `BASE=/home/<user>/embedded-linux-labs` | `BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"` |
| `TC=/home/<user>/x-tools/arm-training-linux-musleabihf/bin` | `TC="${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/bin"` |
| `SYSROOT=/home/<user>/x-tools/.../sysroot` | `SYSROOT="${TOOLCHAIN:-$HOME/x-tools/...}/arm-training-linux-musleabihf/sysroot"` |
| `ip tuntap add dev tap0 mode tap user <user>` | `... user "${SUDO_USER:-$USER}"` |
| `lab12.gdb` 内联绝对路径 | `@APP_DBG@` / `@SYSROOT@` 占位符，由 `run-lab12.sh` 运行时注入 |
| Python 脚本 `BASE = "/home/<user>/..."` | `BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))` |

这样仓库克隆到任意路径都能直接跑，同时不残留任何本机路径。
改写后已做语法校验：`bash -n` 与 `python3 -m py_compile` 全部通过。

## 4. 未改动的内容（有意保留）

- 命令本身与其输出文本（`make`、`qemu-system-arm`、`tftp`、`mount`、`gdbserver` 等），
  这些是实验可复现性的核心证据。
- 目标板内部固定参数：`192.168.0.1`（TAP 主机侧）、`192.168.0.100`（目标侧）、
  `10.0.2.15` / `10.0.2.2`（QEMU slirp）。它们由实验手册或 QEMU 默认值决定，
  不含个人信息，且是复现所必需。
- 内核/组件版本号、构建耗时、退出码、sha256 校验值。

## 5. 残留校验

脱敏后对全部目标文件做了一次反向扫描，以下模式命中数均为 **0**：

```
本地用户名                     0    本地主机名                    0
QEMU 原始 MAC                  0    原始 disk identifier          0
本地用户 ID                    0    本地会话 ID                   0
FAT UUID                       0    ext4 / u1 / u2 UUID           0
```

另核查 `machine-id`、`token`、`BEGIN OPENSSH`、`C:\Users\<local>` 等模式，日志中不存在对应内容；
`password` / `passwd` 的命中全部是 BusyBox 配置项名称（如 `FEATURE_SHADOWPASSWDS`、`chpasswd`），
不含任何真实凭据或口令。

## 6. 备份

脱敏与目录调整前的原始 `logs/`、`labs/`、`images/` 脚本已打包归档到仓库之外
（`pre-publish-backup/logs-lab-labs-images-scripts.tar.gz`），便于需要时比对原值；
仓库本身只保存脱敏后的版本。

## 7. 公开整理的后续处理说明

本轮公开整理对文档口径做了两处调整，在此留痕：

1. **许可口径统一为 MIT**。仓库不再声明 `logs/` 为第三方课程材料的衍生作品，
   `LICENSE` 仅保留两节：本项目内容 MIT，构建期取用的第三方组件各自沿用其上游许可。
2. **日志正文不做改写**。`logs/` 中的输出是实际执行记录，其中的测试字符串
   （如调试程序打印的自定义提示语）按执行时原样保留，不作替换；
   文档、README 与许可文件中的来源指代表述已全部清理。
   仅出现在 Buildroot 配置项名中的词（如 `BR2_TOOLCHAIN_EXTERNAL_*`）属上游命名，
   是技术事实，不视为来源指代。

## 补充脱敏（第二轮，公开前收口）

首轮脱敏的声明与仓库实际产物存在偏差，复核发现以下残留，已全部修复：

| 类别 | 位置 | 替换为 |
| --- | --- | --- |
| WSL2 主网卡 MAC | `logs/02-uboot/09-tap-probe.log` | `52:54:00:12:34:56` |
| TAP 虚拟网卡 MAC | `logs/02-uboot/10-tap-setup.log`、`logs/02-uboot/13-network-scripts.log`、`logs/03-kernel/06-tftp-deploy.log`、`logs/03-kernel/08-qemu-cleanup.log` | `52:54:00:12:34:57` |
| 容器主机名 | `logs/00-env.log` | `root@wsl-host` |
| ext4 文件系统 UUID | `logs/07-buildroot/10-build.log` | `00000000-0000-4000-8000-000000000003` |
| 平台工作目录路径 | `logs/03-kernel/06-tftp-deploy.log`、`logs/03-kernel/08-qemu-cleanup.log`、`logs/06-libs/l9-dbg.sh.txt`、`logs/06-libs/l9-demo-run.sh.txt`、`logs/06-libs/l9-wrap.sh.txt` | `/home/user/workspace/temp` |
| 本地仓库绝对路径 | `docs/docker-reproduction-guide.md` | `/home/user/embedded-linux-labs` |

复核方式：对全部跟踪文件检索本机用户名、邮箱、平台路径、主机名、网卡 MAC 与文件系统 UUID，均无命中。

同时修复 `docker/Dockerfile` 的中文注释双重编码损坏。原文件注释行因编码错乱吞掉换行，导致紧随其后的 `ENV HOME / REPO / TOOLCHAIN` 整段被并入注释而失效；现已重写为正确 UTF-8，并恢复该段环境变量定义。
