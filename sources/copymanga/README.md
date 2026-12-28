# 拷贝漫画

## 简介

拷贝漫画的繁体中文漫画书库，保留各作品原站分组的分话目录，可切换简体显示书目文字。

本目录是 Kurasen 个人书源库中的拷贝漫画书源（源 ID `com.kurasen.copymanga.koma`），基于
[erosTeam/koma-sources](https://github.com/erosTeam/koma-sources) 的 `copymanga` 书源
（Apache License 2.0）改编并重新打包发布，保留上游 LICENSE、NOTICE 与素材归属。协议实现
参考 coffee522/extensions-copymanga 的 Apache-2.0 commit
655896cce1dd8a235c10d4c9d4b370d7f265c651。

零参 `source_info` 固定使用基准简介；`metadata.localization` 提供 `source.description` 的
繁中、简中、英、日、韩文案，供支持本地化的宿主显示。

## 功能

- 热门推荐、最新偏好、关键词搜索（含作品链接识别）、排行频道、地区/状态/题材及四种排序；
- 21 条分页、动态题材、三个 API/Web 域名对、详情、所有分组的完整目录分页；
- 原 words/contents 稳定排序后的完整原图页表（统一 1500 宽）；
- 原站作品与章节评论。

默认繁体；简体转换使用原依赖 com.luhuiguo:chinese-utils:1.0 的完整原始 simp.txt /
simplified.txt，Rust 独立实现最长词组优先转换，两份资源字节未改，归属见 NOTICE、LICENSE。

默认域对为 api.mangacopy.com / www.mangacopy.com；另有 copy3000、copy4000 对。HTML 列表只解析
`.exemptComicList .exemptComic-box` 的受限数据 literal，包含单/双引号、标识键、布尔/空值和转义；
不执行网页 eval、函数或任意 JavaScript。

## 宿主适配与差异

- Koma 没有 Mihon Sort.Selection，采用四值 select 表达完全相同的两种排序乘升降方向。
- 作品分级未由网页逐作提供，保持 unknown。
- 章节上传日用现 dateUpload ABI，保原参考 +08:00 的日期语义。完整分组按原 JSON 成员顺序处理，
  default 优先、组内逆序；没有用有序字典按字母重排分组。
- 页表遵守 Koma 不丢页边界：words/contents 长度不等或坏图行时整次返回解析失败；有效重复图片
  保留各自位置和 PageID。
- 无效的旧 latest 偏好按原 allowedValue 回退；明确的搜索筛选输入保持严格类型/取值校验。
- `search/comic` 的关键词请求与目录分支分离，不消费目录题材、地区或榜单字段。
  `get_filters` 返回空列表，最新栏目的原有设置和旧请求的目录分支仍由现有逻辑处理。
- API 访问要求 `source_http_copymanga_api_v1` 或 `source_http_profiles_v1`。默认线路
  `api.mangacopy.com` 声明 `firefox133` 浏览器兼容传输：空正文 GET 复用连接、TLS 会话与 DNS，
  支持 HTTP/2 多路复用；系统代理存在或原生依赖不可用时宿主按原预算回退到系统网络栈。
  其余镜像线路保留 `fresh_http11`（HTTP/1.1、独立连接、无 Cookie 和缓存）。未声明能力时，
  源在 API 联网前返回 unsupported。HTTP 210 以提供方拒绝处理，不改请求身份；所选线路传输失败
  或返回 210 时，源按顺序回退到其余镜像线路重试同一请求。
- “最新模式”沿公共设置表单切换排行与普通排序、地区、状态、题材的可见性。User-Agent 的空白
  输入在保存前拒绝，旧空值由 getter 回退到原默认值。
- 作品的原站链接跟随已保存域名；标题栏普通网页入口的动态映射须经宿主正常入口验证。
- 支持 `source_manga_list_info_v1` 时，作品卡片按原站实际返回独立显示作者、状态、更新日期、
  人气和题材。榜单名次取外层 sort，不以分页位置推算，不增加详情请求。

## 构建

使用原 ABI 编译参数、大小优化和 LTO。图片 URL 中唯一的分辨率正则只编入它使用的 Unicode
大小写和十进制数字类别，表达式及替换规则保持一致。安装包在打包前检查实际 WASM 是否超过
Native 1 MiB 上限。最低 App 为 Koma 1.4.1。

## 版本

- 0.1.4：默认线路 `api.mangacopy.com` 改用宿主浏览器兼容传输（`firefox133`，复用连接、TLS 会话与 DNS，支持 HTTP/2 多路复用），列表/搜索等已建立的连接可直接用于详情页、目录和页表，减少每次 API 请求重新握手的数秒等待；默认线路传输失败或返回 210 时自动回退到其余镜像线路（仍为独立 HTTP/1.1 连接），手动选择的镜像线路也支持失败回退。
- 0.1.3：详情页在支持 `source_detail_chapter_context_v1` 的宿主上，`get_manga` 批量获取作品信息与默认分组首页目录并通过 `chapterContext` 交给 `get_chapters` 复用，详情页少一轮网络请求；移除「阅读画质」设置，统一使用 1500 宽图片（原站 1200 宽对新章节大量 404，导致页面无法加载）。
- 0.1.2：详情目录在宿主支持 `source_http_batch_v1` 时并行请求（comic2 与默认分组首页、其余分组首页分批并行）；新增「阅读画质」设置（1500 默认 / 1200 / 800）；网页列表请求 12 秒超时上限。
- 0.1.1：修复最新栏目地区/状态/题材筛选失败；题材与已完结改走 JSON API，网页列表失败时自动尝试其余镜像。
- 0.1.0：本仓库首个发布版本，功能与上游 `copymanga` 0.1.18 一致；源 ID 为
  `com.kurasen.copymanga.koma`。
