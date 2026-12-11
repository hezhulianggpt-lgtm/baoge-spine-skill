# 序列打包配置

运行 `python scripts/build_sequence.py config.json [--runtime compatible/spine.js] [--force]`。所有相对路径相对配置文件；输出目录不得覆盖源文件目录。Python 需要 Pillow。真实 runtime 由用户本地提供，仓库不附带。

示例见 [sequence.example.json](../assets/sequence.example.json)，请复制到项目中再填真实路径。每个源动作必须有配置，不能漏项。

- `source`：导出的 Spine 3.8 JSON；当前工具拒绝其他主次版本，不改版本字符串。
- `output`：全新生成目录。非空目录需要显式 `--force`，不会递归删除内容。
- `name`：输出三文件共同名，只用英文、数字、下划线、短横线。
- `parentBone`：新增序列骨骼的父骨骼。默认原骨架第一根。`placement` 和附件单位均是该父级局部坐标，需考虑原 root 的 scale/rotation。
- `placement`：所有方向骨骼的共同局部 `[x,y]`。不直接假设脚底位于 (0,0)。
- `unitsPerPixel`：源图一个像素对应父级局部单位。原 root scale=.5 时，局部 .4 对应世界 .2。
- `atlas`：`cell`（默认256）、`columns`（默认8）、`padding`（默认6）、`maxSize`（默认4096）。单页图集采用2次幂尺寸，容量不足则报错，不裁小动作蒙混。
- `animations` 的键必须覆盖原动画名。每项 `direction` 决定使用哪个新增插槽；名称不限定 front/back。

图片来源二选一：`frames` 为固定画布的 PNG 路径数组；或 `sheet` 配合 `columns`、`rows`，按行切分。不同帧画布尺寸不同会拒绝，等分网格因除不尽而相差1像素会在右/下补透明边，不移动角色。

每动作 `anchor` 为共享的源画布像素 `[x,y]`，默认取首帧前景包围盒中下点。`scale` 默认1，动作整体统一缩放。`normalizeHeightTo` 可指定同方向另一动作，以首帧高度求一次额外缩放。不逐帧求倍率。

`reuse` 可复用另一动作图像与锚点；`order` 指定0起始帧序号（可重复），例如出场借用起跳/落地姿态。不把这种复用宣称成新绘原画。`translate`、`color` 可分别给新方向骨骼的 Spine 3.8 位移时间轴和插槽颜色时间轴，用于入场移动/淡入；时间不得超过原动作时长。

零时长项用 `state: true` 与显式 `hideDirections`，如隐藏 front 而不影响 back。它不是新绘制帧；如果原状态需要显示某姿态或更复杂状态，本工具不会猜测，必须先扩展并验证映射。

`--runtime` 自动调用 Node.js 真实核心校验，保存 runtime-check.json，并复制本地兼容 runtime 到输出预览目录（不进入最小资源 zip）。生成的 preview.html 直接加载本次三文件；可通过 `python -m http.server 8777 --directory build` 启动本地预览。该页验证核心附件计算与画面，不等于 Cocos 组件验证。预览默认循环便于检查；游戏是否循环由调用者按 manifest 的 loop 标记决定。

如源骨架包含路径约束、非默认 skin、非图像附件或 deform timeline，工具会拒绝直接转换，要求先明确挂点、路径、皮肤或变形语义。不要删除检查来绕过这种错误。
