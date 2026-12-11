# 完整姿态序列图提示词与检查

## 首条动作提示词模板

将方括号替换为当前角色的真实约束，不默认加入感染、项圈等其他角色特征。

> Generate ONE [N]-frame [action] sprite sheet in exactly [columns] columns × [rows] rows, chronological row-major. Reference 1 locks character identity and [camera direction]; reference 2, if provided, locks the approved animation's painting style. Fixed camera, light, scale and registration across all cells. Draw complete changing poses, not cutout rotations or rubber warping. [Describe concrete contact/anticipation/push-off/flight/recovery phases.] Exactly [limb count] anatomical limbs; preserve [actual equipment/markings] only at their real locations. Stable body volume and near/far occlusion. Every animal/character including ears, tail, props and feet must fit in its own equal cell with at least 10% empty padding on every side. Actual zero-alpha background, no matte/checkerboard, cast shadows, text, numbering or borders.

四足跑步补充：两条前腿都经过前伸、支撑、后扫和回收，不允许远侧前腿始终蜷缩。后腿有可辨认的蹬伸与屈髋、屈跗变化。尾巴始终从骨盆根部延伸；摆幅跟随躯干，不从头或背中部悬挂。伤口在腿上时，不再画到躯干形成第二份。

扑击补充：准备 → 下沉蓄力 → 后肢蹬地 → 前肢前伸与单个下颌张开 → 接触/闭合 → 前肢承重 → 后肢回收 → 恢复。背向时嘴被头自然遮挡，不为了“看到嘴”把头转成另一个视角。

## 有针对性的返工

- 遮挡/肢体错误：保持角色与画风，明确修正哪条腿在哪几帧经过哪一相位。
- 裁断边缘：重生成留白与完整末端。事后补透明边框不能恢复已经被裁掉的尾尖。
- 伪透明：要求实际 zero alpha，检查文件像素；有 alpha 通道不等于背景透明。
- 角色体积/头部漂移：修正绘图的一致性，不用逐帧缩放掩盖。
- 循环突变：对照末帧与首帧姿态，改变关键帧或明确节奏，不用大量重复帧冒充流畅。

## 检查记录

分别记录：完整肢体、装备唯一、标记位置、尾根、前后遮挡、接地、重心、循环、画风和小尺寸辨识度。技术脚本只能检查像素/数据事实，不能替代这些视觉判断。若只完成一个方向，不声称整套完成。
