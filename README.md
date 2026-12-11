# baoge-spine-skill

宝哥 Spine 动画生成技能：将完整角色姿态序列图变为真实的 Spine 3.8 运行资源，并用目标运行时及 Cocos 组件验收。

本流程来自实际制作中的有效路线：直接绘制整套姿态，避免单张角色拆件后出现腿部牵拉、重复装备、伤疤错位和尾根错误。它主要生成 **序列帧式 Spine 动画**；不把它冒充专业分层骨骼工程。

## 安装与使用

需要 Python 3.10+；真实核心验证另需 Node.js 和本地兼容 Spine 3.8 runtime。将仓库克隆至 Codex 的 skills 目录，目录名保持 `baoge-spine-skill`：

```sh
git clone https://github.com/hezhulianggpt-lgtm/baoge-spine-skill.git ~/.codex/skills/baoge-spine-skill
python -m pip install -r ~/.codex/skills/baoge-spine-skill/scripts/requirements.txt
```

在 Codex 中调用：

> 使用 $baoge-spine-skill，沿用这张角色母版，保留原资源的所有动作与事件，制作整套可验收的 Spine 动画。

读取 [SKILL.md](SKILL.md)。有旧骨骼时先审计，按 [配置说明](references/config.md) 打包；验证方式见 [Cocos 验证](references/cocos.md)。仓库不包含感染犬原画、游戏项目、官方 Spine/Cocos 引擎或第三方运行时。运行时需要从使用者自己的合法环境提供。

## 自检

```sh
python scripts/selftest.py
# 在已有兼容 Spine 3.8 核心的环境中再运行真实运行时验证：
python scripts/selftest.py --runtime /path/to/spine.js
```

Python 自检检查时长/事件保留、图集切分、状态映射、透明和裁切错误；真实运行时检查另算。生成的预览能暂停、切速和逐帧查看。

输出 `.json + .atlas + .png`，不自动产生原生可编辑 `.spine`。原生工程需要官方 Spine 编辑器/CLI 导入保存。序列帧通常增加纹理内存，工具会报告解码大小，不宣称已通过真机性能测试。

开发验证：16 项自检通过；已使用本地真实 Spine 3.8 核心验证，并以实际角色资源重放了 32 帧、7 接口及 Cocos Creator 2.4.11 WebGL 组件模板。测试原画和引擎均不在仓库中，未做真机性能基准。
