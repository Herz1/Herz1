# 两个版本：同人 CD 版 / 原版

主页 README 有两个版本，随时可以互相切换：

| 版本 | `EDITION` | 分支 | 内容 |
| --- | --- | --- | --- |
| 同人 CD 版 HZ-0283 | `cd` | `edition-cd` | 封套横幅 + 朱红侧标、Tracklist、隐藏轨、奥付、朱红贪吃蛇 |
| 原版 | `classic` | `edition-classic` | 蓝紫横幅、打字机、图标墙、统计卡、贪吃蛇 / 吃豆人 / 打砖块 / 3D 城市 |

另有标签 `classic-2026-11-29`，永久指向改版前最后一次提交。

## 一键切换（推荐）

Actions → **Switch profile edition** → Run workflow → 选 `cd` 或 `classic`。

它会：先把 main 当前的内容存回它自己的 `edition-*` 分支（你在 main 上改过的内容不会丢）→ 把目标分支的文件换到 main →
重画该版本的图片。工作流文件两版共用，不会被替换。约一分钟后主页生效（GitHub 图片缓存可能再慢几分钟）。

## 手动回退（兜底）

```sh
git fetch origin --tags
git checkout main
git checkout classic-2026-11-29 -- README.md assets scripts CUSTOMIZE.md THIRD_PARTY_NOTICES.md
git rm -q --ignore-unmatch EDITION EDITIONS.md scripts/build_artwork.py scripts/colophon.light.svg scripts/colophon.dark.svg assets/header-light.svg assets/header-dark.svg assets/colophon-light.svg assets/colophon-dark.svg
echo classic > EDITION
git add -A && git commit -m "Back to the classic edition" && git push
```

## 置顶仓库

置顶不在仓库里，切换版本不会改它。改版前主页没有置顶（显示的是 GitHub 自动挑的 Popular repositories）。
CD 版置顶：ensei-techo、project-archive、aemeath-fan-site、denia-fan-site、kaeri-yagi-fan-site-development、hrez1yun。
回到原版时如需还原：个人主页 → Customize your pins → 全部取消勾选。
