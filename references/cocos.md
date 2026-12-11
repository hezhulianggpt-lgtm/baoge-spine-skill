# Cocos Creator 2.4.11 实播验证

这是实际测试过的 3.8 核心/2.4.11 组件流程。其他 Creator/Spine 版本另用匹配组件与数据，不宣称已验证。

## 最小核心与组件分开

`validate_runtime.cjs` 加载本地合法 Spine 3.8 CommonJS 核心，检查动作、事件、有限坐标、序列覆盖与状态组合。它不创建 Cocos 场景，不验证 WebGL，也不判断美术。

输出的 `preview.html` 使用相同核心计算 region 顶点，再以 Canvas 绘制，是实际 JSON/atlas/PNG 状态，但仍不是 `sp.Skeleton`。

## 实际组件页

将本技能的 `assets/cocos-preview.html` 和 `assets/cocos-preview.js` 复制至生成目录，提供 `cocos-config.json`：

```json
{
  "engineUrl": "/your-build/cocos2d-js-min.js",
  "internalBundleUrl": "/your-build/assets/internal",
  "internalVersion": "copy-from-your-build-settings",
  "name": "m001"
}
```

从目标构建自己的 settings 和 internal/config 文件读取版本，不复制别的项目 hash。通过同源 HTTP 服务运行，不用 file://。

关键：`cc.assetManager.init` 后先 `loadBundle(internalBundleUrl, {version})`，再 `cc.game.run`。漏载 internal 内置 Spine 材质会出现“组件、动作、纹理都加载了但零绘制”。需要确认 `cc.Material.getBuiltinMaterial('2d-spine')` 非空。

创建相机时设置 `clearFlags=COLOR|DEPTH|STENCIL`（2.4.11 为7），否则未绘制区域可能一直黑。为 `sp.SkeletonData` 设置本次 skeletonJson/atlasText/textures/textureNames；`premultipliedAlpha=false` 适配本工具输出的 straight-alpha PNG。使用 realtime 模式测试事件。

观察浏览器截图的实际出画，不只看 `window.ready`。WebGL 的 `canvas.toDataURL()` 可能因未保留绘图缓冲返回空图；这不能直接证明没渲染，使用真实页面截图确认。若无 WebGL 环境，如实标记未验证，不能改用 Canvas 后仍宣称组件验证通过。

逐项播放所有动作、切换与暂停，再测事件、状态覆盖。完整战斗场景仍需检查移动脚滑、挂点/伤害像素位置、混合过渡和真机性能。保留骨骼名字不等于这些检查已完成。
