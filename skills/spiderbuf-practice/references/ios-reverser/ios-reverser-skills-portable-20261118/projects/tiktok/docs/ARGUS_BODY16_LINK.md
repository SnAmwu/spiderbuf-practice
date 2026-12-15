有位置但无显式绑定

位置：`projects/tiktok/artifacts/r65_writes_061324.json` 的 `pages` 里 `va` 为 `0x220000000` 的 `hex`，页内偏移 `0x60` 起 16 字节为 `0x00`。该 `hex` 是整页 4096 字节，不是 body 字段，也不是长度为 16 的字节数组。这 16 字节落在偏移 `0x43` 至 `0x90` 的连续 0 里，共 77 字节。

打开过：

- `projects/tiktok/docs/ARGUS_COMPLETE_INPUTS.md`
- `projects/tiktok/docs/ARGUS_FRAME_F13_SM3.md`
- `projects/tiktok/docs/ARGUS_FRAME_INPUTS.md`
- `projects/tiktok/docs/ARGUS_FRAME_FROM_QUERY.md`
- `projects/tiktok/artifacts/r65_writes_061324.json`
- `projects/tiktok/artifacts/r43_arena16m.log`
- `projects/tiktok/artifacts/r61_disp_061324.log`
- `projects/tiktok/artifacts/replay_snap_20261010_061324.json`
