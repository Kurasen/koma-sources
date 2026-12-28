# Koma 书源库（Kurasen）

个人维护的 [Koma](https://github.com/honjow/Koma) 漫画书源库，目前收录「拷贝漫画」。

## 书源列表

| 书源 | 站点 | 源 ID | 版本 | 最低 Koma 版本 |
| --- | --- | --- | --- | --- |
| 拷贝漫画 | <https://www.mangacopy.com/> | `com.kurasen.copymanga.koma` | 0.1.0 | 1.4.1 |

## 添加订阅

1. 打开 Koma 的「浏览」，点右上角的 **＋** 进入「书源管理」。
2. 打开右上角的更多菜单，选择「订阅地址」。
3. 点右上角的「添加」，粘贴下方订阅地址，再点「添加」。名称留空即可。
4. 返回「书源管理」，切换到「可安装」，找到「拷贝漫画」并点「安装」。

### 订阅地址

GitHub 直连：

```
https://github.com/Kurasen/koma-sources/releases/latest/download/index.json
```

加速地址（GitHub 访问较慢时使用）：

```
https://gh-proxy.org/https://github.com/Kurasen/koma-sources/releases/latest/download/index.json
```

### 本地安装

从[最新发行版](https://github.com/Kurasen/koma-sources/releases/latest)下载 `copymanga-<版本>.koma`，在「书源管理」右上角的更多菜单中选择「本地导入」。请勿导入名称带 `LICENSE` / `NOTICE` 的附属文件。

## 功能

- **搜索**：关键词搜索，或直接粘贴 `mangacopy.com/comic/<作品>` 链接。
- **栏目**：最新、热门，以及日榜 / 周榜 / 月榜 / 总榜、日漫 / 韩漫 / 美漫、已完结、短篇。
- **作品详情**：标题、作者、状态、地区与题材标签、简介、原站链接。
- **章节**：读取原站全部分组目录（默认分组优先，其余分组保持原站顺序），支持分页。
- **阅读**：按原站页序返回 1500 宽原图地址（可在设置中切换 1200 / 800 省流），逐页解析，不在进入阅读器前预载整章。
- **评论**：读取作品与章节的原站评论。
- **设置**：
  - 线路：`api.mangacopy.com`（默认）、`api.copy3000.com`、`api.copy4000.com`；
  - 繁简设置：繁体（默认）/ 简体，仅影响书目文字显示；
  - 阅读画质：高清 1500（默认）/ 均衡 1200 / 省流 800，调整阅读页图片宽度；
  - User-Agent：默认 Firefox 114，可自行修改；
  - 最新栏目：模式（最新 / 榜单）、榜单频道、排序、地区、状态、题材。题材与「已完结」走 JSON API，韩漫 / 美漫 / 短篇走网页列表并在失败时自动尝试其他镜像线路。

## 仓库结构

```
sources.json                 书源登记表（名称、目录、分级、最低 Koma 版本）
sources/copymanga/           拷贝漫画书源（Rust → WASM）
sdk/                         Koma Rust 书源 SDK
tools/koma-source-dev/       本地运行器，用于联网冒烟测试
scripts/build.py             编译、打包并生成 dist/release/ 分发文件
scripts/smoke_test.py        联网冒烟测试
```

## 本地构建

依赖：Rust（含 `wasm32-unknown-unknown` 目标）、Python 3 与 Pillow。

```bash
./build.sh                     # 编译、打包，产物在 dist/release/
python scripts/smoke_test.py   # 联网冒烟测试（列表、搜索、详情、章节、页表、图片）
```

`dist/release/` 中的 `index.json`、`*.koma` 与图标即 GitHub Release 资产。推送改动到 `main` 后，GitHub Actions 会自动重新构建并发布 `sources-v<版本>` 发行版，订阅地址保持不变。发布新版本前请同步修改 `sources/copymanga/Cargo.toml`、`metadata.json` 的 `version` 和 `changelog.json`。

## 致谢与许可

- 拷贝漫画书源基于 [erosTeam/koma-sources](https://github.com/erosTeam/koma-sources) 的 `copymanga` 书源（Apache License 2.0）改编并重新发布，保留其 `LICENSE` 与 `NOTICE` 归属。
- 上游实现参考了 [coffee522/extensions-copymanga](https://github.com/coffee522/extensions-copymanga)（Apache-2.0）。
- 简体转换资源来自 `com.luhuiguo:chinese-utils:1.0`（Apache-2.0），原始 `simp.txt` / `simplified.txt` 未修改。
- 漫画、图片及相关内容的权利归原权利人所有。
