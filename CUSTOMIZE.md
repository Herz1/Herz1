# 个人主页维护（同人 CD 版 HZ-0283）

GitHub 会把公开同名仓库 `Herz1/Herz1` 的 `README.md` 展示在个人主页。切换回原版见 [EDITIONS.md](EDITIONS.md)。

- 文字、曲目、链接：编辑 `README.md`。曲目单 `SIDE A`、制作环境 `CREDITS`、隐藏轨 `TRACK 00`、`BONUS` 贪吃蛇都在里面。
- 横幅 `assets/header-{light,dark}.svg` 与奥付模板 `scripts/colophon.{light,dark}.svg` 由 `scripts/build_artwork.py` 生成。
  所有文字都转成了路径（GitHub 用 `<img>` 显示 SVG，不能加载网络字体），所以改文案要重新生成：

  ```sh
  pip install fonttools
  python scripts/build_artwork.py --jp ShipporiMinchoB1-ExtraBold.ttf --sc SourceHanSerifSC-SemiBold.otf
  python scripts/refresh_snapshot.py --local
  ```

  配色在 `build_artwork.py` 的 `THEMES`（亮 / 暗各一套）。动画都支持系统的「减少动态效果」。
- 奥付每天由 Actions 重版：刷次编号、日期和公开仓库数由 `scripts/refresh_snapshot.py` 填进模板，输出 `assets/colophon-*.svg`。
- 贪吃蛇：<https://github.com/Platane/snk>，朱红配色写在 `.github/workflows/profile.yml`。

## 自动刷新

`.github/workflows/profile.yml` 每天新加坡时间 04:17 运行（GitHub 定时任务可能延迟；仓库长期无活动时 GitHub 可能暂停定时任务，到 Actions 重新启用即可）。
手动刷新：Actions → Refresh profile artwork → Run workflow。只用 GitHub 自带的仓库令牌，不需要额外密钥。
