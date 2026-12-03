# 武戏导演（v2.0 · 高速攻防融合版）

面向 AI 视频生成模型（如 Seedance 2.5 等多参考图模型）的中文武戏与玄幻高速打斗提示词 Skill。

以实测有效的「狐火赤刃」为 30 秒节奏骨架、「天王镇山门」为五要素段落写法，并无冲突融合高速攻防编排的 **8 步连续因果链、前摇压缩、Transition Recovery 借力变招、接触镜头进出路径、真实受力传导、动作内微表情与金属火花物理红线**，内置确定性机械校验脚本 `scripts/check_prompt.py`。

## 核心能力

- **30 秒导演简写（默认）**：读图五问 → 静态开头（多图唯一场景锁背景）→ 7–8 段五要素正文（最后 1/3 集中升级与扩散），末行固定 `严禁画面生成字幕。`
- **粗稿两阶段扩写编译**：把粗糙剧本、小说片段或一句话打斗草稿先重构攻防因果与受力，再编译成高成功率视频提示词
- **5–15 秒高速冷兵器短镜精修**：支持写实近战 2–5 段紧凑拆招（每段 2–4 秒，可省去玄幻能量/技能段），内置 10 秒实测通过标杆稿《竹林枪剑》
- **多段长片 / 请神斗法 / 旧案改写 / 视频反推**：完整保留 11 篇按需读取参考文档与实测避坑教训

## 目录结构

```text
wuxi-action-director/
├── SKILL.md                              # v2.0 主控指令（三步路由与冲突仲裁）
├── agents/openai.yaml                    # 界面元数据（已通过官方 quick_validate）
├── scripts/check_prompt.py               # 机械校验脚本（--final / --short / --expected-duration / --multi-scene）
├── references/
│   ├── high-speed-choreography.md        # 高速攻防编排引擎 + 冲突消解表 + 10秒标杆例稿
│   ├── fox-skeleton.md                   # 30秒节奏骨架范本
│   ├── tianwang-skeleton.md              # 五要素段落与终结范本
│   ├── camera-captions.md                # 中文体感镜头小字与朝向
│   ├── vfx-speed-scene.md                # 特效、速度、鱼群结构与遮天写法
│   ├── vfx-sound-faxiang.md              # 能量贴附、延迟爆发与法相流程
│   ├── long-story.md                     # 多段长片续接与台词规范
│   ├── case-rewrite.md                   # 旧提示词防坑替换表
│   ├── video-reconstruction.md           # 视频逐帧反推流程
│   ├── lessons.md                        # 历次实测避坑教训库
│   ├── examples-zhanlong.md              # 长片与法宝斗法范例
│   └── examples-yizhong.md               # 视频反推范例
└── assets/case-images/                   # 范例参考图
```

## 安装方式

### 方式一：直接下载 Release 安装包（推荐）

前往本仓库 **Releases → v2.0.0** 下载：
- `wuxi-action-director-v2.0.zip`（通用解压安装包）
- `wuxi-action-director-v2.0.skill`（Claude / Antigravity 单文件 Skill 安装包）

解压后将 `wuxi-action-director/` 放入对应工具的技能目录即可：
- **Codex**：`~/.codex/skills/wuxi-action-director/`
- **Claude Code**：`~/.claude/skills/wuxi-action-director/`
- **项目本地**：`<你的项目>/project-skills/wuxi-action-director/`

### 方式二：Git 克隆安装

```bash
git clone https://github.com/mato132/wuxi-director.git
cp -r wuxi-director/wuxi-action-director ~/.codex/skills/
```

## 机械校验脚本用法

```bash
# 30 秒单篇或长片末段
python3 wuxi-action-director/scripts/check_prompt.py 稿件.md --final --expected-duration 30

# 长片中间段（钩子收尾）
python3 wuxi-action-director/scripts/check_prompt.py 稿件.md --expected-duration 30

# 5–15 秒写实高速短镜精修
python3 wuxi-action-director/scripts/check_prompt.py 稿件.md --short --final --expected-duration 10

# 视频反推含原片多场景硬切
python3 wuxi-action-director/scripts/check_prompt.py 稿件.md --final --multi-scene
```
