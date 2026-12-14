# 桑多涅 · 互动立绘播放器

用支持 WebGL 2 的浏览器打开 `index.html` 即可离线使用。拖脸转头，拖动手套调整手势，点击「听语音」播放一句台词，再点「停止」可打断。语音播放时同步显示字幕和口型。

**仅限非商业体验。** 播放器内含角色素材、录音和音乐，整包不适用源码许可。请查看[使用范围](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/blob/main/LICENSE.md)。

## 用 npm 在本机预览

需要有该私有包的读取权限。首次使用时登录 GitHub Packages，密码处输入具有 `read:packages` 权限的 GitHub 个人访问令牌（classic）。

```sh
npm login --scope=@furinaaa-cancan --registry=https://npm.pkg.github.com --auth-type=legacy
npx @furinaaa-cancan/sandrone-live2d@1.0.0
```

在浏览器打开终端打印的本机地址。预览服务只监听 `127.0.0.1`，按 Ctrl+C 退出。播放器没有运行时依赖。

如已安装此包，可将 `node_modules/@furinaaa-cancan/sandrone-live2d/index.html` 单独复制到其他目录使用。包内不含 PSD、原始分层文件和制作工具。
