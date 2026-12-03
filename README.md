# 自动采集点播源并转换为 M3U8 订阅

## 使用步骤
1. 解压本压缩包（注意确保隐藏文件夹 `.github` 一同解压出来）。
2. 在 GitHub 创建一个新的 **Public（公开）** 仓库（默认主分支为 `main`）。
3. 将解压后的 `fantaiying_to_m3u.py`、`README.md` 和 `.github` 文件夹一起上传到新仓库根目录并提交。
4. 进入仓库顶部的 **Actions** 页面 -> 点击左侧 **Convert Fantaiying to M3U8** -> 点击右侧 **Run workflow** 手动运行一次测试。
5. 运行成功后，在仓库 **Settings -> Pages** 中选择 Branch 为 `main` 并保存，即可获得永久订阅链接：
   `https://你的用户名.github.io/你的仓库名/vod_playlist.m3u8`
