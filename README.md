# 潮汐聚落 · Tidal Settlement

**Unreal Engine 5.8 技术美术原型**。场景以一座可步行的滨水聚落为载体，展示潮位如何同时改变海面、建筑地台边缘的浪花与退潮后的湿痕。

[下载 Windows 64 位试玩版 v0.1.0](https://github.com/kiola248/TidalSettlement/releases/tag/v0.1.0) ｜ [工程操作与测试记录](README.txt)

![高潮时波峰翻过地台上沿并抛出水滴](docs/images/shore-surge.png)

## 可以体验什么

- **可步行的样条聚落** — 拖动道路样条后重建道路、建筑地台和入口台阶。试玩使用第三人称角色，沿道路和台阶观察不同视角下的水面。
- **潮汐海面与近远景分级** — FFT 与解析波结合，近岸保留波形和局部反射。浅水能看到水下结构，深水保留蓝绿色的吸收与散射层次。
- **地台接触与退潮湿痕** — 近岸泡沫随波浪和潮位变化，露出水面的石材保留湿痕，并随时间恢复较干的色泽与粗糙度。
- **卷浪、越沿飞溅与落水涟漪** — `Terrace_00` 是参数化卷浪原型。强入射波抬起水带，越过地台上沿后才抛出二次水滴。落水涟漪和碎沫使用可按距离裁剪的地台分组，主水面还叠加了局部高度场涟漪。

## 技术实现

| 层级 | 实现 |
| --- | --- |
| 编辑器工具 | 道路样条、地台和入口重建主要由 UE 编辑器 Python 工具生成，工程中的关卡和资源可直接在 UE 中编辑。 |
| 运行时控制 | `BP_TidalWater` 控制潮位、波浪参数和共享撞击数据。水带与二次飞溅读取同一次撞击的高度和强度。 |
| 材质与渲染 | UE 材质与 Custom HLSL 实现水面、岸边交互、湿痕和粒状飞溅。近岸飞溅在波浪采样前剔除必定不可见的候选，涟漪只在触发时计算激波。 |
| 验证 | Windows 开发版已确认能加载主关卡。项目也做过编辑器内固定镜位对照及 GPU 阶段采样。 |

![退潮后地台表面留下随时间消退的湿痕](docs/images/ebb-wetness.png)

## 运行与编辑

1. **试玩** — 解压 Release 下载的 ZIP，运行根目录的 `TidalSettlement.exe`。WASD 移动，鼠标转向，空格跳跃。
2. **打开工程** — 克隆本仓库，使用 UE 5.8 打开 `TidalSettlement.uproject`。主关卡为 `/Game/TidalSettlement/Maps/L_Tidal_Blockout`。
3. **调整水面** — 在场景大纲选择 `BP_TidalWater` 实例调整潮位和近岸泡沫。在 `MPC_CurlImpact` 的 Scalar Parameters 中调整卷浪高度、翻卷幅度、越沿阈值和水滴寿命。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| `Content/` | UE 关卡、蓝图、材质、网格和角色资产 |
| `Scripts/` | 编辑器生成、材质更新和验证脚本，包含写入 Custom 材质节点的 HLSL |
| `Config/` | 引擎、输入、布局及水面参数配置 |
| `SourceAssets/` | 可重新导入的源几何 |

GitHub 的语言栏按可识别的文本代码字节统计，因此主要显示 Python。运行时的蓝图、关卡和材质图存放在 UE 的二进制资产中，嵌在 Python 字符串里的 HLSL 也随 `.py` 文件归类。 [GitHub Linguist 统计说明](https://github.com/github-linguist/linguist/blob/main/docs/how-linguist-works.md)
