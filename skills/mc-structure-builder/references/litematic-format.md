# Litematica `.litematic` 格式（v7.1）备忘

本页记录本工具库写出/校验文件所依据的格式事实。实现对目标：**Minecraft 26.3（MinecraftDataVersion 5023）+ Litematica 0.29.3**（2026-12 会话中对照官方 jar 核对过字段）。未在真实客户端加载实测；换版本时务必重新核对 DataVersion 与方块状态。

## 1. 容器与根结构

- 文件 = **gzip 压缩的未命名 NBT**（大端）。根是 TAG_Compound（空名字）。
- 根字段：
  | 字段 | 类型 | 说明 |
  |---|---|---|
  | `MinecraftDataVersion` | Int | 目标 MC 版本的数据版本，26.3 = **5023**（已验证）；其他版本必须按目标版本存档的 `level.dat` 核对 |
  | `Version` | Int | **7** |
  | `SubVersion` | Int | **1** |
  | `Metadata` | Compound | 见下 |
  | `Regions` | Compound | 区域名 → 区域 Compound |

- `Metadata`：`Name`、`Author`、`Description`（String），`RegionCount`（Int），`TotalVolume`（Int，所有区域体积和），`TotalBlocks`（Int，**非空气**方块总数），`TimeCreated`、`TimeModified`（Long，毫秒时间戳），`EnclosingSize`（Compound `{x,y,z}` Int，包围盒）。
- 每个区域（`Regions/<regionName>`）：
  | 字段 | 类型 | 说明 |
  |---|---|---|
  | `BlockStatePalette` | List&lt;Compound&gt; | 每项 `{Name: "minecraft:xxx"}`，可选 `Properties: {key: value}`（全部为 String） |
  | `BlockStates` | LongArray | 位压缩的调色板索引 |
  | `TileEntities` | List | 可空 `[]` |
  | `Entities` | List | 可空 `[]` |
  | `Position` | Compound `{x,y,z}` | 区域原点（本地坐标，写出用 `{0,0,0}`） |
  | `Size` | Compound `{x,y,z}` | 区域尺寸（本库只写正尺寸） |

## 2. 方块顺序与位打包

- 索引顺序：`index = x + z*sizeX + y*sizeX*sizeZ`（**x 最快，其次 z，最后 y**）；等价于数组 `[y, x, z]` 经 `transpose(0,2,1)` 后展平。
- 调色板 **索引 0 约定为 `minecraft:air`**，空气格也要写入（值为 0）。
- `bits = max(2, (P-1).bit_length())`，P = 调色板条目数（含空气）。例：P=51 → 6 bit；P=62 → 6 bit。
- 位流是**跨 64 位 long 连续**的：第 i 个值占第 `i*bits` 到 `(i+1)*bits-1` 位（最低位在前），一个值可以跨两个 long。每个 long 在 NBT 中按 **大端** 存储（Java long）；而位流在数值内按小端位序填充。
- 总 long 数 `ceil(N*bits/64)`，N = 区域体积；末尾不足一 long 的位补 0。
- `TotalBlocks` = 解码后索引 ≠ 0 的格数 = 非空气方块数，必须与 `Metadata.TotalBlocks` 一致。

## 3. 调色板规则

- 状态字符串格式：`minecraft:name` 或 `minecraft:name[prop=value,prop2=value2]`；写成 `Properties` 子 Compound。
- 只写**目标版本存在**的方块。**任何状态都可以写**——完整方块、楼梯、台阶、墙、栅栏、栅栏门、门、活板门、玻璃板、地毯、植被、灯具、红石元件，以及水/熔岩等流体方块（`minecraft:water[level=0]`、`minecraft:lava[level=0]`）；不要因为怕出错而只用无属性完整方块。
- 带属性的状态（楼梯/门/活板门/含水流体等）要按目标版本**写全属性**，不要依赖默认值，并注意版本间属性名/取值差异；属性名按 key 排序规范化，不能重复。
- 调色板内状态名不得重复；`mcgen` 的 `Grid` 会按规范化后的完整状态去重。
- 常见坑：1.21+ 部分方块（如床、告示牌）带 `facing`、`powered` 等属性；楼梯/门/活板门带形状属性；双层方块（门占上下两格、床占两格、高花占两格）要成对放置；`mcgen` 校验器只能检查语法与结构，不能离线判断方块 ID/属性是否存在于目标版本。
- 完整语汇与状态示例见 `block-palette.md`。

## 4. 校验要做的事（`validate_litematic.py` 已实现）

1. gzip 可解；NBT 完整解析且字节全部消耗。
2. `Version=7`、`SubVersion=1`、`MinecraftDataVersion` 与期望一致（传 `--data-version` 时）。
3. `Metadata.RegionCount/TotalVolume/TotalBlocks/EnclosingSize` 与区域实际值一致；传 `--size X,Y,Z` 时包围盒必须精确等于该尺寸。
4. 调色板每项只含 `Name` / `Properties`，状态唯一、属性键值合法；索引 0 为 air（警告）。
5. `BlockStates` 长度 = `ceil(N*bits/64)`；解码每个索引 < P；统计非空气数并与元数据对比。
6. 建议另用项目 `build_stats` 对比解码计数（本库 `validate_litematic` 返回 `counts`，可与 `Grid.stats()` 比对）。

## 5. 备注

- 巨型结构（亿级方块）要分块打包；`mcgen` 按 64 的倍数分块写入，内存与文件大小线性增长。
- 区域 `Size` 不必是 16 的倍数（本库按任意尺寸写出）。
- 换 MC 版本时：先确认 `MinecraftDataVersion`，再确认调色板方块/属性在该版本存在，最后重新跑校验与游戏内加载实测。
