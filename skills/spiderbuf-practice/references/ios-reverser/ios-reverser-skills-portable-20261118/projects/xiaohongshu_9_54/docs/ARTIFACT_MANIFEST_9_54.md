# 小红书 9.54 交付工件清单（size + sha256）

> 生成：2026-11-07 22:23（Asia/Shanghai） · 方法：逐文件 hashlib.sha256（8MB 分块），本机实测。
> 口径：交付相关文件全列；`artifacts/backup_*` 为回滚备份原件（大文件已含）；`binary_analysis/discover` 为 397MB 主二进制副本（与 `ipa/` 原件同 hash）。

## 0. 项目入口

| 文件 | size (B) | sha256 |
|---|---|---|
| `README.md` | 7,616 | `82ef45f720896d5b885f9718030d7f62034c4a98913655073f97f49674e4c80b` |

## 1. 文档（docs/）

| 文件 | size (B) | 行数 | sha256 |
|---|---|---|---|
| `docs/ANCHORS_FOR_DYNAMIC.md` | 35,690 | 414 行 | `e036fe22ee2fe4d8b50e6b26620f6e9b57aa342e9ebd3f566f56c25b6cecc940` |
| `docs/ARTIFACT_MANIFEST_9_54.md` | 本清单自身 | — |
| `docs/CRONET_HOOK_CANDIDATES_9_54.md` | 19,098 | 127 行 | `56650cf009cf0a46c498c91849cc4a7140c026cba4a09a89253437a6664de37d` |
| `docs/DIFF_945_954_9_54.md` | 10,675 | 136 行 | `48cb3006d1e84f154acfd2c42f3a14239426099d98540fedb9d144749560aae0` |
| `docs/DYNAMIC_CHAIN_9_54.md` | 63,195 | 504 行 | `a889499d3e60088fa7259d08823557d9ed596a53e9c421057a31840c62226987` |
| `docs/ENDPOINT_MAP_9_54.md` | 22,074 | 244 行 | `cc88765eb772dc045f202ef6eb94cdbaa995e3917e2956988aeb5c9967d8641a` |
| `docs/FINAL_DELIVERY_9_54.md` | 42,867 | 409 行 | `1b5273cfe31921e32ee6b322a5fe2291d9b4f71d5bb316ecf155c0b5c26682d8` |
| `docs/LINEAGE_9_54.md` | 37,359 | 177 行 | `7405f90f14a4d78ca0d83c5c6855e1a96994b6804b147a38c98107f74ae98b48` |
| `docs/SIG_WHITEBOX_9_54.md` | 81,141 | 552 行 | `f555761395e8e8dd1f83ee4bfe24203cf1e89aa17f5f58e31a63a4a71ea5354e` |
| `docs/STATIC_ENTRY_9_54.md` | 49,037 | 436 行 | `475b37e744399dca3b8ab9e7664485bd4cdcb074d283b7f00746dce79eb55b13` |
| `docs/TITINY_FLOW_9_54.md` | 19,531 | 186 行 | `c82e6702bc0883305ea6125815e21a90ce85217a3014d197a7183c7eaf99a974` |
| `docs/VERIFY_SIG_NSIG_9_54.md` | 5,520 | 82 行 | `7edf571ea44a56078338fff7e36baae4df0e0405910fc334b0fd75106c49d21e` |

## 2. 原始 capture（capture/，87 JSONL + 日志）

| 文件 | size (B) | sha256 |
|---|---|---|
| `capture/xhs954_agentcheck_20261107.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_attach_20261107_185218.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_cfrl_20261107_2108.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_confirmfinal_20261107_2101.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_consent_chain_20261107_2046.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_consent_probe_20261107_2120.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_fullzero_after_agree4_20261107_2025.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_login2_20261107_2118.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_restore_apply2_20261107.jsonl` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `capture/xhs954_login2_drive_20261107_2122.jsonl` | 409 | `6cdb88d0d04a5f299d87fc857d40576e19af7fb64c4710b0439adabbe30aba85` |
| `capture/xhs954_mtclick2_20261107_2106.jsonl` | 627 | `17a1c802fe9ab4f1f051c5afdc90785a4ee45f2535821f5bf5b5e7900bd3bfa2` |
| `capture/xhs954_mtclick3_20261107_2107.jsonl` | 709 | `cf046edcb0cdebcf7301adc132c5b4d3043b93244f9dad3cc2e59891bbe2914c` |
| `capture/xhs954_mtclick_20261107_2105.jsonl` | 720 | `2495379d96bfe7d4c4e275158c838c7f34bbc1c87b50978f0ea9810c06e3995a` |
| `capture/xhs954_alert_probe_20261107_2208.jsonl` | 747 | `ef25beae200d4c30ea81eaabea65fb7d35291e00581f9c6df001919a06d54022` |
| `capture/xhs954_dispatch_probe_20261107_2116.jsonl` | 854 | `298dd9291451cbbc129ea7436580760e8e02be4077ac3fdf55f19f198ae476d8` |
| `capture/xhs954_wipe_20261107_1930.jsonl` | 980 | `05daa7fd71f7ba9dfa91977bab1b89e1adacecd51415ca4058c5d6931a83fccd` |
| `capture/xhs954_confirm3_20261107_2043.jsonl` | 1,021 | `b07609fff77d270dee041257611ef9ff88331445a88452c49daf0d0a3763bb8a` |
| `capture/xhs954_confirm2_20261107_2043.jsonl` | 1,093 | `bfde1c3bfc4d12c2e4daa37033f6ff09e83d2c3eeb660b4b3974376adf5f5aa4` |
| `capture/xhs954_alert_probe2_20261107_2209.jsonl` | 1,519 | `8b51f868b50527f80f069af9009a358fb114104ce4d166541253868ef8351d5f` |
| `capture/xhs954_btnprobe_20261107_2049.jsonl` | 1,629 | `3807394fe07ae9c1baab9367298ce851490b725c2a24595291c7b98a6d5255e5` |
| `capture/xhs954_vcprobe_20261107_2054.jsonl` | 1,706 | `6432376092229aa6a5390e5e7fc901b185fd36de0b0b5f09431b4e289420aeb8` |
| `capture/xhs954_tablogin_20261107_2212.jsonl` | 1,755 | `2f717a9f365c684fee7c73ed4ada1da921eae8fe136391bf7c06ef1f659e81de` |
| `capture/xhs954_touch_20261107_2053.jsonl` | 1,883 | `e213cf46a0915bd32e76851d5043c1b1ad47a3afb51c781b800ef8db2a2d7449` |
| `capture/xhs954_tablogin2_20261107_2213.jsonl` | 1,931 | `bc8335e4493fb3abc49c88b58a3ff72a48e25091f3bb3470bd2bb728b893d15e` |
| `capture/xhs954_tablogin3_20261107_2214.jsonl` | 2,028 | `4837d3da5af0d3660e07a13d16117067a7e1777b0452d191b013d4e262e79dc4` |
| `capture/xhs954_click_login_20261107_2114.jsonl` | 3,257 | `bc7a48ba153cf81bfe69177d324803750aa2c07aabed60c8f126eedf325348b6` |
| `capture/xhs954_restore_only_20261107.jsonl` | 3,863 | `2615f590588a821e2b67262a391b2021446af86400b4b7cd766ad487ed3f0693` |
| `capture/xhs954_restore_final_20261107_2156.jsonl` | 3,983 | `4487fe57487b4220be4dc19cfc90acf0ab5a4b76ff1410a9c6766b3e8b535030` |
| `capture/xhs954_restore_apply3_20261107.jsonl` | 3,996 | `f031b54acd0e6b30a6aa566aa8e274489d7887a9fbde25f6c2d7c4e0c6ff0369` |
| `capture/xhs954_introspect_20261107_2044.jsonl` | 4,056 | `2ea6d3703ac9bb62deed4a0245b21674f0824c38bfc59940414c864e261b9d20` |
| `capture/xhs954_zero_gate_20261107_2110.jsonl` | 4,126 | `ad5ed242d4265ea8dfa4769871408b645291b19839f21048258e2ae1a268fca9` |
| `capture/xhs954_second_20261107_1930.jsonl` | 6,921 | `1a60fc8a0aac6d853e23910cabd769c8a951338ec136d29b75f6d3100066d96c` |
| `capture/xhs954_second2_20261107.jsonl` | 9,454 | `32fe896defda29d008fbc0b0827d825860931943528e2c7f6257467ddd08433a` |
| `capture/xhs954_secitem_dumpall_20261107_2205.jsonl` | 12,914 | `19a9e23673506725f42484de1f278c9269231710c75a7c5041416818263a2143` |
| `capture/xhs954_wipe_zero_20261107_2025.jsonl` | 13,989 | `1e905f1bae5216937652886d77be18fb69c216aaacd9797561626dbfbb6fd109` |
| `capture/xhs954_attach_20261107_185751.jsonl` | 15,941 | `27b9db8e2c264b41d4d4ad5ad3e397995cf76a6ab53c8471d40692d4bd3a3528` |
| `capture/xhs954_secitem_attrs_20261107_2207.jsonl` | 20,174 | `1cdc54e7c1e4b83ac83ad9095e8b88e7dbc8de8176cfe9f8582afcee61f34a3a` |
| `capture/xhs954_welcome_probe_20261107_2146.jsonl` | 25,012 | `84d6b445e615b30f03a08b0c420e093eb8f167c6959440df6aa7f93d9fa4c563` |
| `capture/xhs954_zero_consent2_20261107_2035.jsonl` | 36,623 | `e946a2c671af9affd75e08206e6d7f70ffe6b238e274e7598f57e2df1c90f5f5` |
| `capture/xhs954_fullzero_after_agree_20261107_2025.jsonl` | 42,737 | `fe72247908ada9bae29b074e6a24f384597679b90176caf0321cb0f2b5158406` |
| `capture/xhs954_wipe_20261107_1930b.jsonl` | 51,017 | `fea0baab28a67ac2be2c6e4e262b227a521b674437cc66aea8f86570b2bae177` |
| `capture/xhs954_wipe_20261107_1930c.jsonl` | 51,526 | `a7e8c043b375dfd6537fc0755d1663f74f91ce827832ad757d878786a452c172` |
| `capture/xhs954_fullzero_continue_20261107_2025.jsonl` | 65,382 | `3a269a43a001e7ebdf491b58e38e4d25b2a9c126a35c3f1444d749a47a4c4552` |
| `capture/xhs954_fullzero_after_agree3_20261107_2025.jsonl` | 66,532 | `8af1ade792cb0f9b7583d0e3c923518d1bfaf8af70ba1ca5151fac429bf840d2` |
| `capture/xhs954_restore_verify_20261107.jsonl` | 204,687 | `c1518145f46449fb5fbec7eda6c741111be62db0e6d5105dd3322b1801954d70` |
| `capture/xhs954_gate_login_20261107_2137.jsonl` | 291,408 | `88b9644a59cfcd461ce4d5d4d77f23049fcf25e3e4a6be230bea38a09afa2f05` |
| `capture/xhs954_login_click3_20261107_2128.jsonl` | 310,732 | `2d50d87120ae6f7a6ccb867143229a69fbc92b4715cd6f2f90d51673153b9267` |
| `capture/xhs954_login_click2_20261107_2126.jsonl` | 347,602 | `3218146c4e73e1b80fb6557b759a1dec31f417ebdb20aea4ef1a96ec31525121` |
| `capture/xhs954_zero_consent5_20261107_2048.jsonl` | 361,960 | `e0255e8c48dbb3d337fbc6a8864d441b4212415b2aaff74f27c7add45b5e61d2` |
| `capture/xhs954_zero_confirm_20261107_2044.jsonl` | 370,381 | `de4f8c65a9998020dc9f4e879123d07ee7ff9af596d2cfdb85d6924b4995ae52` |
| `capture/xhs954_login_click_20261107_2124.jsonl` | 455,901 | `9e126ce9cb5c42e836a05e02f826ffe6bb70dcb03859bffc18c2699c1556f060` |
| `capture/xhs954_zero_final_20261107_2102.jsonl` | 473,775 | `3f12ef74a93d4e146e15c6f8280b6ee0662e70dfd652bceb0506b8061ad881e3` |
| `capture/xhs954_gate_login3_20261107_2139.jsonl` | 478,132 | `f9ebc0dc6b43f3345c7cb69ca5c805a2b59cdd51d85887ea770f375088aad685` |
| `capture/xhs954_gate_probe_20261107_2137.jsonl` | 478,316 | `8636b82270930d069c63fc689a3dd834d28195a24376252b51fcb26fc9be479e` |
| `capture/xhs954_gate_bypass2_20261107_2136.jsonl` | 480,062 | `db4cdf896bbf9d230fd53c7e8517966b97af71421cbd28bf748ad48f9e426694` |
| `capture/xhs954_attach_20261107_185233.jsonl` | 499,150 | `9942731a855ae465cc87f6a138896964c733d55ae0a7a15b9a0cee0698b8d619` |
| `capture/xhs954_zero_agree_20261107_2040.jsonl` | 513,770 | `5752ae9a49e5acd6f2edf9195584113da6e837eff4f60ebc49ef673cb009f057` |
| `capture/xhs954_fullzero_login2_20261107_2120.jsonl` | 528,927 | `6cb1f54b6ebae7a92984180ebb23dce3ac649eb040585b0c36164edcae311fcc` |
| `capture/xhs954_h3_consent_20261107_2125.jsonl` | 532,140 | `ab7064e56bc896c4c8decad8c6aebbeb856b6d8f8bac6a31c44e0a4410996afe` |
| `capture/xhs954_zero_consent_20261107_2035.jsonl` | 540,588 | `3a642a2af2e8360e935a79088e973159e69c68fdced7085c61648122c5b9faa9` |
| `capture/xhs954_c_accept_20261107_2125.jsonl` | 556,327 | `788e49945b69abd5be7ee245b97c745f0746858c76f66a7e12f7be2760482104` |
| `capture/xhs954_fullzero_login_20261107_2112.jsonl` | 577,570 | `37c84931f6888e7471a872961027a869e9c65ccb9c81c3d31846378d6b826c1c` |
| `capture/xhs954_gate_login2_20261107_2138.jsonl` | 589,773 | `5a4e8a559d0d84cbf4f81d6c302b9a7fdbf0fdabd10ecdca737759eb1448dfd8` |
| `capture/xhs954_gate_click_20261107_2144.jsonl` | 591,469 | `8f751725148699503b371e7d7a372807dda7bfce3892cc2744209e3458f901b3` |
| `capture/xhs954_bypassB_20261107_2133.jsonl` | 593,430 | `7d6e1b499f53bdf05843a827e75be82a4b090651aa4a3c704740fdaae4372215` |
| `capture/xhs954_c4_relaunch_20261107_2122.jsonl` | 625,870 | `093297efefd9ccee9a8c897ba48c6dad8126e2b955f0cf810d5ac2fad17b14d8` |
| `capture/xhs954_gate_login4_20261107_2141.jsonl` | 649,602 | `df232191351c1899c9d22f7b57f2fc114be00c1eb08d45c77aa1f08aac6cbfe7` |
| `capture/xhs954_zero2_20261107_2056.jsonl` | 749,300 | `7f190b6c4ddee9ae8ea114e7dd3576e640ab3843b09f0a1e6a58367d0fb68349` |
| `capture/xhs954_bypassA_20261107_2130.jsonl` | 755,467 | `74921a039b45f24acd4745c14169954dff1dd89e27ec2f5434c5238a35f1fe9b` |
| `capture/xhs954_zero_final2_20261107_2104.jsonl` | 791,649 | `4be8e05d3a8cd2bae334526eecccd360b2354bd3f1a3d5c37d4d030ed599fefd` |
| `capture/xhs954_zero_chain_20261107_2038.jsonl` | 1,435,908 | `a0a3520d22fa20417444763220cea5b8d4a6f8288b7c5f7f46e960371f0d756f` |
| `capture/xhs954_zero_consent6_20261107_2052.jsonl` | 1,773,692 | `660bca26a932e8e99db8c0fa379a97bf6e14270ff65a8eecae664d348dd8c0ea` |
| `capture/xhs954_fullzero_20261107_2025.jsonl` | 1,857,024 | `ecedc1b2df525afa5d1aad0abf7afe57f4de29d90bd6f3a3388c5e7fa8afa71f` |
| `capture/xhs954_gate_recover_relogin_20261107_2210.jsonl` | 1,862,066 | `237a3a25de5fe5128f731e996cce9686d376c5bc15a03dd43a77e7b9a11bb721` |
| `capture/xhs954_restore_verify_final_20261107_2157.jsonl` | 1,863,791 | `a790ced56827211919b444821d14d375fc1e8109de0d434e822631d88caf653d` |
| `capture/xhs954_restored_verify_20261107.jsonl` | 2,216,874 | `6ace6aca2249064c63ff368d386db0f2cfd23ecf662dbe4bea21df79c3b3cc7b` |
| `capture/xhs954_spawn_regbase_20261107.jsonl` | 2,300,871 | `b622645d9f96c52eae01f8a050a796dde4a79b315c127d28f4a86f0435005220` |
| `capture/xhs954_second_plain_20261107.jsonl` | 2,535,138 | `e5c3dda140fc195a721a05be7e340b6a8b13f5a1cdd3a888aafad66aca34d372` |
| `capture/xhs954_relogin2_20261107_2213.jsonl` | 3,116,083 | `7b231d1bdd042a384a49f46ddfcec69c140380bc15c65a1e49c8dd2fcea83b53` |
| `capture/xhs954_zero_relaunch_20261107_2152.jsonl` | 3,150,428 | `bd381a71ab718914c603bb0667f925687671a59b152d709f5b601437dbdb6182` |
| `capture/xhs954_spawn_20261107_190018.jsonl` | 4,828,522 | `94df865293138fc9c86d68667ae9ccadcb4f1d8ff71bca376764ec183a28eeff` |
| `capture/xhs954_zero_20261107_1922.jsonl` | 6,251,509 | `8f3b1b1e06902f48d0de8358c9d5d0da450f9fc5b4618e5744fee0c12218a8cc` |
| `capture/xhs954_probe6_20261107.jsonl` | 6,334,125 | `b7eef7c0c489ad1fdae42770d1536a3ac69cecf2ee58f7c7ff9308660e18b9e2` |
| `capture/xhs954_zero_consent3_20261107_2035.jsonl` | 7,542,173 | `ad0a7c428f752d8df242569ed213e8e4b0fd96533ed9650eee7cd72ea2b08bde` |
| `capture/xhs954_probe5_20261107.jsonl` | 9,952,150 | `75fcfc3157b92fdf3366f93da6ccce6e24b913a588ebf6b04088b217f02b345f` |
| `capture/xhs954_gate_recover_20261107_2148.jsonl` | 364,344,280 | `1236816aee51f21f98b53c8cfe3a1878eff0850bb4dff133704bff2f273d4706` |
| `capture/xhs954_relogin3_20261107_2216.jsonl` | 370,195,710 | `e64ec05db12b7f8e6f45a793d45d4fd97f4e156bb0bb950d55cbe3ed31f7b413` |

## 3. Hooks（hooks/）

| 文件 | size (B) | sha256 |
|---|---|---|
| `hooks/probe_954_attach.js` | 2,920 | `ef68af43a8a6be9e1e93c76f25f1f0edc2e553597f4cc248a802cbdf7b73977d` |
| `hooks/probe_954_objc_methods.js` | 2,628 | `9b59ceeef99d7d0c731546348aa0cfe6c484e8a7fff6f85a6c8653504dde8221` |
| `hooks/xhs954_acceptall_drive.js` | 5,979 | `88fa3e35fd130c85369ebf327619e13745cd11908d5602091a1238711084cea2` |
| `hooks/xhs954_alert_probe.js` | 3,258 | `4265597125302ba19c9f7d08933a72b2b4f6f6f23b7bf86c04d1bdbcd8bcdd67` |
| `hooks/xhs954_anchors.js` | 14,466 | `01ccb7e7ee12e82e515dd285fd050d32bdbeea939f5677c853683c580b071128` |
| `hooks/xhs954_btn_probe.js` | 6,065 | `e556aa580281fc3d615f2c9d4a9805c65cc879e2650e460022008c26828e71a2` |
| `hooks/xhs954_c_accept.js` | 5,436 | `7f1c24c47233800181d74e92a1c6e3b3f15eed6f7aaad6911f11542ccab3981b` |
| `hooks/xhs954_c_accept_capture.js` | 34,437 | `c67f68016995a294e7c4b65723441bab3076d3b3ba3d09e6d22502670064681b` |
| `hooks/xhs954_cfrl_probe.js` | 947 | `9c4b929ac40e89a2c4732b04c7bec866f1450dbbdd2fc30d889f3ab1e54d4568` |
| `hooks/xhs954_checkbox_click.js` | 6,733 | `2763bbe8a84f155cf241dc3038f63a5ee025b34c624bcf567fd556323eeac585` |
| `hooks/xhs954_click_login.js` | 7,935 | `05516c0a8328b6af4f8725bcb5cb97dc2d6bab7143750fc72f3ed2090a8b1d66` |
| `hooks/xhs954_confirm_final.js` | 9,112 | `bc08e0bbf31e6f422fb10150fb89da1a8415f44231ec9b62f619bb3637a28783` |
| `hooks/xhs954_confirm_vc.js` | 4,229 | `d337842a7a206fd02beb5bdd47686a36fd4cb067356890cb16d3e55a4b531704` |
| `hooks/xhs954_confirm_vc2.js` | 5,487 | `f29501074e900845c8163db7fdb2cbbce662d1e14977605de7f8f3c89450f39c` |
| `hooks/xhs954_confirm_vc3.js` | 3,034 | `1b3f9bae9f1e7b40e6e156c608776208e0b35b8204ee88f6ea468bf085240d8a` |
| `hooks/xhs954_confirm_vc4.js` | 4,028 | `03cb3477ef94cd70b955fe1875757c5085a85fe55ebbcaf64aad7d8f3bf4ab03` |
| `hooks/xhs954_confirm_vc5.js` | 4,939 | `df8b6a2349b600dfbf77a19421751b70796c0d7356ff6ba7961209ebe0059b93` |
| `hooks/xhs954_confirm_vc6.js` | 6,617 | `c4a07b7539805a1cba6ccbd79706609a114952c843c26445716430d0348aa9b4` |
| `hooks/xhs954_consent_bypass.js` | 1,639 | `f55791c4bfe6296482c7252f107c682573db2d7c1b399cd5d9206711213525f2` |
| `hooks/xhs954_consent_bypass_capture.js` | 30,554 | `2fc4eac616afc31afdfee148f493c31c5534b20ca6166855154f4a25375b1dbd` |
| `hooks/xhs954_consent_bypassB.js` | 2,133 | `73bfb16938ddbb3db5d86965be34a0d338645681fbced32c5bb86ab8eb6d0277` |
| `hooks/xhs954_consent_bypassB_capture.js` | 31,058 | `9d4bef465e9385b9e4c45686792d9fa0ed56a530eba619332f1c9a7d34ba3c96` |
| `hooks/xhs954_consent_chain_capture.js` | 33,015 | `6cec40af5bcefb0d80ef53eab849e21b09f796c7a0b94bf747ad6a92ffbee744` |
| `hooks/xhs954_consent_introspect.js` | 4,606 | `7cabb43f11cc864350c718bf37e7df8301946b6c539e32f406175f250903a731` |
| `hooks/xhs954_consent_probe.js` | 4,437 | `f8cd031cecd16e94cb22c308e9913ed3accd765a89e8f4ba91027493844ddb36` |
| `hooks/xhs954_consent_tap.js` | 3,354 | `0327bce0bc9726fb32517517f5d832b01adf09f2f4959e762ef7bf61f4a8eaef` |
| `hooks/xhs954_consent_tap2.js` | 5,488 | `d9d3372886e3ea06b90b3186e6e7104ac7eadb9498598a8019f4a5ee0304b9c1` |
| `hooks/xhs954_consent_tap3.js` | 5,686 | `03a3993febb7e62260eaddb8f923bc181d87d4f4195d79a801298bb08868642b` |
| `hooks/xhs954_consent_tap4.js` | 4,682 | `032a9b16f674c2d2eabb6af1170467a0f33cf50283b4f416f04a00baeca9f531` |
| `hooks/xhs954_consent_tap5.js` | 4,578 | `4e1e5b6c4b45f94db04677ab09790eb6741b5d7f6a0099e0a62dd0d0e1c2df3d` |
| `hooks/xhs954_consent_tap6.js` | 5,980 | `3581ed46e765d870e91555735755be61a33350f9145f881487aed217c92b955a` |
| `hooks/xhs954_consent_tap7.js` | 4,095 | `bea8e7aab843c1cbce743fb614aefd8adc7a79e57f2bb9f176f9c8bef58ebc9f` |
| `hooks/xhs954_continue2_capture.js` | 53,353 | `d7bf22f1f1751f6093f11f458e76eb2c852fe3c082c9ce500383ec3de7210049` |
| `hooks/xhs954_continue3_capture.js` | 53,562 | `3b9673a0e44a6508d1d10818166b852b18a5bc357450a6f1b5000f9c581f494b` |
| `hooks/xhs954_continue4_capture.js` | 52,522 | `f67ba0b64a950606d7cdb64404a60f5dabab6e355ba5063c78d948d6fb1f656a` |
| `hooks/xhs954_continue_capture.js` | 50,088 | `4224b8558c5c944dd03a8947ccefc6d275bc8e0f4683a77977d68e6dee6a7553` |
| `hooks/xhs954_dispatch_probe.js` | 1,507 | `2b46f6d1c8305f0883aacc493872ea69dad57c110218c60cda2bd99d2095c490` |
| `hooks/xhs954_fullnet.js` | 28,239 | `1fbb272317a94b3007ac6fd3f5f9887af725edd41d4425d7e93182e64dbc89ef` |
| `hooks/xhs954_fullzero_capture.js` | 46,706 | `8ed5a4b177de1f4a72e35850e707f9274226584c7462d57251121916a68f5bf8` |
| `hooks/xhs954_gate_bypass2.js` | 5,057 | `a56c2c08c58590df2c3db5852297edd286d88913ffb056d806f50cc838f45544` |
| `hooks/xhs954_gate_bypass2_capture.js` | 34,024 | `1d92058f347698cf21165d934c59d8fea5e9b13929f0ec51845f7399fdcead78` |
| `hooks/xhs954_gate_capture.js` | 34,765 | `d341a68c44f6889e7df89609311e2981a0f6b2b61cf98de8bff304e0363c4829` |
| `hooks/xhs954_gate_click.js` | 5,738 | `22dff140403184ff9b94af70db42db5b6ea5541c4bfd20618115b8411546c5d4` |
| `hooks/xhs954_gate_click_capture.js` | 38,130 | `6dc00fcd515b5647b44838100241c35c44f897d790ac89df1d5ed3f5cb76c36c` |
| `hooks/xhs954_gate_hook.js` | 2,357 | `9126dee2248c288a292aa81ff3c6b21700119493df5b71933ebef473eed36b15` |
| `hooks/xhs954_gate_login2_capture.js` | 34,199 | `3c3edbb5d5a7517f693b75e1c83abf3a3f862dda6f73c81c1d9be59c0e3a19d0` |
| `hooks/xhs954_gate_login3_capture.js` | 36,672 | `b7adf256ced04a6bf1f30a0bad0092f6a0823339c2de46a5a55ac2ae994ec798` |
| `hooks/xhs954_gate_login_capture.js` | 37,796 | `a4fe4e9293bd2d91ef89d0301389801d66dfe27c79df34ac080d1325293fda06` |
| `hooks/xhs954_gate_probe.js` | 3,611 | `623a527c76b19db6fc5f0554e59d6bd3e18d9a028aee3254633e8c6f09dd7205` |
| `hooks/xhs954_gate_probe2.js` | 5,735 | `add45c518fee086183507b8c685d7cc76c269e38eb8621cbf8d7807b11fc7f63` |
| `hooks/xhs954_gate_probe_capture.js` | 32,553 | `6f15e9c36f39dd12a8e7e16c0845c3e733b5158ce695967422dc1e623824a966` |
| `hooks/xhs954_gate_recover_capture.js` | 39,486 | `538b5e1b826b13782e7e1cf056fa433f9506da5aff7c73b1501a0ff8c638760a` |
| `hooks/xhs954_login_appear.js` | 2,847 | `54c7684016bcaa96187863e57fd9d702323141a9c4ef3d9e5798de3f20416040` |
| `hooks/xhs954_login_appear2.js` | 5,281 | `fa15b0096744aef62a3177b610f3627acd6d44eabed93a98a06c68a0f1082b71` |
| `hooks/xhs954_login_capture.js` | 38,624 | `ce91dd99cd401a7187f24e2b52a54d998761a6646739760af1094d1f59548ba1` |
| `hooks/xhs954_login_capture2.js` | 42,020 | `7ba819086934fece628f8d8697ca400fedb783b557d29941a967f8d6cbb28786` |
| `hooks/xhs954_login_click.js` | 6,354 | `be6782726cbb327322efbb60e34ff4fb91a7a124d2a1753ce54fd49ccdcbe3b4` |
| `hooks/xhs954_login_click_capture.js` | 35,360 | `4b04175da7fce15d73685f763dd8cf29ffbcfa127bdd139f00757046a2bce366` |
| `hooks/xhs954_login_drive.js` | 9,530 | `216f152db9c8a8529fe7b3f6bbe29824b59d39f66d9a4bc7313c4e0f573ab596` |
| `hooks/xhs954_login_drive2.js` | 13,283 | `b05da15302f0d2f8c7621c98bff55991edb3f8c4c7f83ea9b50fbee259ce44e5` |
| `hooks/xhs954_mainthread_click.js` | 5,286 | `1462177daa023b14d645fb0cf0945aceae4d7f7a8c507ab3967f6dde2be52957` |
| `hooks/xhs954_mtclick3.js` | 5,578 | `910d0a3e73013d8273d5275a5eb41ece649e483cd31099d4279d90d18f86feb6` |
| `hooks/xhs954_probe5.js` | 13,805 | `0d491eff4fe3e387264202bfa0e59da1a117587bd0b729f967f157d821a4ce77` |
| `hooks/xhs954_probe5_capture.js` | 42,975 | `38e34dcfd9f82081758710aeb0d8ff2b7b2b396153bc842d7065c01cd3965d47` |
| `hooks/xhs954_recover_click.js` | 8,057 | `d767b1802d6a042a3963bfcd1935dea804af94a5ea9c65712b69b62d814b4b52` |
| `hooks/xhs954_relogin_capture.js` | 34,166 | `ce47d0155d2c214214c5300245517e1f1b00622fbedb18e7fb31fa722c53ee21` |
| `hooks/xhs954_relogin_click.js` | 5,177 | `06ccb913670f7a1b4f1d1e804a958bf73d9edda38a2bd864f288d64f9828fd5e` |
| `hooks/xhs954_restore.js` | 12,549 | `63c2831e68f0e1956dc043c44c123dfd1eb3ba1fc821a05a8a80f9e810b664d7` |
| `hooks/xhs954_restore_capture.js` | 46,425 | `f8a28d870fd72bee6956038c86c8bc00104908f73fcd858506648950e580875c` |
| `hooks/xhs954_restore_verify_capture.js` | 33,891 | `0a767211abd5bf0ebc3587cf5ad59776a2ea74d58e8786d57c23c7404b34dedf` |
| `hooks/xhs954_secitem_attrs.js` | 7,317 | `1d99a252d4a806731fe76802ab99f3ef48cb6ec2774b8a38eea735202891ee47` |
| `hooks/xhs954_secitem_dumpall.js` | 11,435 | `90ebe391c508d7f260c9675dc2f0095254745e47fb79e1e69a505accf3684d0b` |
| `hooks/xhs954_state_wipe.js` | 11,176 | `c0314fce3674307883474a2f8c06232238ddc3ab932f54017f341644ed567df7` |
| `hooks/xhs954_tablogin.js` | 4,109 | `d13cc63e7350c5a2f1cde8e42a47e21bf65ffeb83fc7f965de2a1092c24da877` |
| `hooks/xhs954_tapnow.js` | 3,000 | `49088bf2e578e49a2b21f6bc9ac3caa58c01494509dad7ada64e1ef513c1fb57` |
| `hooks/xhs954_touch_test.js` | 4,647 | `19a5b7004c6e28149da2cb2553a8191f20fd61f62e22f89a6e56b6668297f6fe` |
| `hooks/xhs954_vc_probe.js` | 5,780 | `416e6361ebb363f48a593193e9f10f8a98c6741806c3f3c71cff1c936fa1df3e` |
| `hooks/xhs954_verify_capture.js` | 33,834 | `a70b4a5203fa396b9c2f0d1607435b832a3993a98cdcf34abc6410966b1db22d` |
| `hooks/xhs954_verify_snapshot.js` | 4,857 | `8cab17b357d4d397ccb77267f6bf3804336d1c99c5c76b63c5679707bf895520` |
| `hooks/xhs954_welcome_probe.js` | 4,284 | `5d941edb151e1c2c88f0378ec2c72cd42d762e47541a50b213da419c1e5eaf0c` |
| `hooks/xhs954_zero_capture.js` | 50,068 | `763f628defbba56f600c9bce148d0048681562fdb1f8b3c502e12c9378550d5c` |
| `hooks/xhs954_zero_chain_capture.js` | 33,055 | `9c9e55ca612c8f49dec8bdc73f73f4be51660c686f4f14b08309b00a96c015cd` |
| `hooks/xhs954_zero_confirm_capture.js` | 33,241 | `7a9c67d028e07bb8c2c2a9444c869c8b221b529adcbea84ba94258b0967b5ec1` |
| `hooks/xhs954_zero_consent5_capture.js` | 33,951 | `9246d9c8c55aa88c8a02dd81e84f59f26b050888182532518fbb5c6df293802c` |
| `hooks/xhs954_zero_consent6_capture.js` | 35,660 | `82924490b35814dc62964e339cdaf830bc3aec9a83369bc9c19ce77fb2004801` |
| `hooks/xhs954_zero_consent_capture.js` | 52,432 | `20b5eb3e0535c93a53880c12cf1402b0f4f5a3efc8de2c31e6d83f025e31981d` |
| `hooks/xhs954_zero_extra.js` | 20,852 | `801be4547e35962d88fb4f0622484c70175916ef963fac9caccb0abde3401259` |
| `hooks/xhs954_zero_final_capture.js` | 38,224 | `cb5b3f0db0ee995011983b14b74f52ae903fe4e79d566524d8e5ca808ef52894` |
| `hooks/xhs954_zero_sec.js` | 4,613 | `5bcf79ca090c712cd409b02995e025119bb0cd8feef7f43b016bd6bd45962bc2` |

## 4. IPA / 主二进制（ipa/）

| 文件 | size (B) | sha256 |
|---|---|---|
| `ipa/Info.plist` | 18,098 | `7cdc5b548c53cbd09b4e45cea12a2f45c6e3d20ff32886e9a15dffd0d9abef75` |
| `ipa/xhs954_hdr_1MB.bin` | 1,048,576 | `30cfb50bd29cb42ab92db319531bfbc94ba7d1993cd1c5aea9f0107cca1f6242` |
| `ipa/discover.app/discover` | 397,177,536 | `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89` |

## 5. 关键 artifacts（artifacts/，含备份/转储/截图/解析）

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/fullzero_asrnote_h2_20261107_2025.txt` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `artifacts/second_plain_asrnote.txt` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `artifacts/probe5_asrnote_h2_R_sid9.txt` | 39 | `0bf53230e6c31123529afdaa00668a995f5c9348a0be3bcef5a3390f71fd4732` |
| `artifacts/zero_asrnote_h2_R_sid9.txt` | 39 | `0bf53230e6c31123529afdaa00668a995f5c9348a0be3bcef5a3390f71fd4732` |
| `artifacts/xhs954_machheader_64.bin` | 64 | `059f6e91a312f4c9eec06e91664eeb9ddd89d4bb7dff440dbc50f0d054f45deb` |
| `artifacts/asrnote_zero_login_h2_R_sid1.txt` | 93 | `54a9d4fe247a8031bc4e8d31b6b07fbf2a09fc7739d2748d1b02b1564b647885` |
| `artifacts/probe5_asrnote_h2_R_sid5.txt` | 93 | `d4693faa7400f8af7079cfb4c9101417b1aaccd1faa7d0239a287cc380b80076` |
| `artifacts/zero_asrnote_h2_R_sid5.txt` | 93 | `d4693faa7400f8af7079cfb4c9101417b1aaccd1faa7d0239a287cc380b80076` |
| `artifacts/probe5_asrnote_h2_R_sid3.txt` | 109 | `405fbec212702f2a436e4b13c98b0f03a749539ab2e51766ac7cb7c71341f1ce` |
| `artifacts/zero_asrnote_h2_R_sid3.txt` | 109 | `6e55594e65dee06316fd4183847a685cab559bcdf58ff4b685ed2e63adba12b0` |
| `artifacts/asrnote_zero_login_h2_R_sid3.txt` | 118 | `553779cb4e1656068265d02ede60d4900ed1f7c794e2cbac7444b930e5432272` |
| `artifacts/probe5_asrnote_h2_R_sid7.txt` | 118 | `d8dbaa1aec67bed79069015f2e7ab9b394c710a4e06021db31090e72f864a350` |
| `artifacts/zero_asrnote_h2_R_sid7.txt` | 118 | `4db8c933ccbab2adeb59d9b921a97379a4273f70b0d50fee685fca257c395d63` |
| `artifacts/zero_asrnote_h2_W_sid1.txt` | 125 | `4016091c69bc1399cc641b01cc7006a1144273633efa9c835f343780b73d197e` |
| `artifacts/consent_state_after_bypass.plist` | 161 | `e01ea35636798fff747f08675b17ccb43362f1df473231994eb74b10cc5297f6` |
| `artifacts/probe5_asrnote_h2_W_sid1.txt` | 237 | `829aafe9c713423d1ced4cdd49dd77b83b09aa62e9d7954a21a7563cacfbe3d5` |
| `artifacts/consent_after_acceptall.b64.txt` | 491 | `edd02c505037a2afe377f4d03a7e7cd4de2d3895843cf5dccf5b00328533c6c0` |
| `artifacts/asrnote_zero_login_h2_W_sid3.txt` | 536 | `71a04a98a9e16789d88c410ced6354e88e447760409676e1b7d5d6b068fe13fb` |
| `artifacts/probe5_asrnote_h2_W_sid7.txt` | 536 | `812b6019cb20e5ab599ed0714b057be69083b024d542133952bb3ec5f29d86cc` |
| `artifacts/zero_asrnote_h2_W_sid7.txt` | 536 | `46170373cfede5942f1eff25efa63f0da37a598a2692943c5589e7889febc8f7` |
| `artifacts/probe5_asrnote_h2_W_sid9.txt` | 608 | `a49f5f8f4605fbc9a5404f40fea0745ef3befd71392a412f66c6d2492c32ea06` |
| `artifacts/zero_asrnote_h2_W_sid9.txt` | 608 | `49959472416194e291e6791c66ed14e42115044d5fac57623f94f1f9bf0fed47` |
| `artifacts/zero_asrnote_h2_W_sid3.txt` | 1,025 | `8e3e1688cd8736b85dbc3da43ce94f2fd45f5bdf001adf438e47d9592aa580e6` |
| `artifacts/zero_prelaunch_verify_20261107_2025.json` | 1,063 | `9f18f8ff3c0ac6160567e58f2637b9dd4264be1fa47d42e3d63dcbb445e5b4e3` |
| `artifacts/probe5_asrnote_h2_W_sid3.txt` | 1,242 | `c5d1cb2351eb358e0241a49446fd8fd33a58a2e6182754f1412f35e97a7aa66c` |
| `artifacts/zero_assert_20261107_2025.json` | 1,718 | `ede9d0997d0105a03a0cd8ea442850795c880b65afd17518d8ef82a9c8296851` |
| `artifacts/fullzero_analysis_20261107_2025.txt` | 2,270 | `b13559740903e4e8b14cfd8a89aa75e773b8728850cafecf251f6f3125cf9256` |
| `artifacts/crypt_page_report.txt` | 2,314 | `10e3ee7a29962b7f1cf83120f0bc32de8f375d952ae79693e89dd24d92640c5d` |
| `artifacts/verify_relogin3.txt` | 3,886 | `dcdb6ca830f3dff0f174c20114c647d60fa3416172efb9e25dc6f2600a4c57f5` |
| `artifacts/verify_relogin3_final.txt` | 3,886 | `dcdb6ca830f3dff0f174c20114c647d60fa3416172efb9e25dc6f2600a4c57f5` |
| `artifacts/xhs954_decrypted_page_0x38000.bin` | 4,096 | `c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c` |
| `artifacts/verify_gate_recover.txt` | 4,296 | `1c6c1ecf0093a2eebf717c69a7c3cbfbebc3189b924d0f759a96c1a8a2c75cd1` |
| `artifacts/restore_items_20261107.json` | 6,257 | `3b00bc70e8139b454942216c1061fca4cfb3852a21c82ac7e49d7530bed9134e` |
| `artifacts/zero_asrnote_http.txt` | 7,143 | `7004c32334455f36d160e2f6f93b254513561456af9f73a7a4ed94828cf453fd` |
| `artifacts/asrnote_zero_login_h2.txt` | 7,144 | `b220321c3b1fc3433e07793fb7b082834280a6c5b60b0c1081c0dc72f672eac5` |
| `artifacts/asrnote_zero_login_h2_W_sid1.txt` | 7,147 | `6fdcfc3af701dd7d22ece627f0545ab293e3770c4862694ac6d48108bea7e1fd` |
| `artifacts/zero_asrnote_h2_W_sid5.txt` | 7,403 | `7338409c2bfa34d69e952eb95516791e0824cde07fcdd5a2e9c4ee493a09d7fb` |
| `artifacts/probe5_asrnote_h2_W_sid5.txt` | 7,492 | `9ce8c4c81414414b6f79ed0c51542907cf31c7fb2a978a26b6fef5a0b704e032` |
| `artifacts/verify_zero_relaunch.txt` | 9,718 | `d6179231a0bf10b1766121dd7f1a27e9ef464aae1b81229b7c36168d2ed35aad` |
| `artifacts/parse_attach1.txt` | 9,766 | `ce567c6668187c0e9a6fd3dabd4f49692cd9b6fc24413224758a36ff8f1ed84f` |
| `artifacts/secitem_dump_20261107_2207.json` | 10,101 | `8bc9d79c5bacf0ddf7085e6eac7aea6d8a0f6ecee068515978b5c983f45b03fa` |
| `artifacts/probe5_asrnote_h2_R_sid1.txt` | 13,989 | `c8ce8ba766b747a8c047d55276543d4932fb3957e064b5474b332d42b53bffc7` |
| `artifacts/zero_asrnote_h2_R_sid1.txt` | 13,989 | `c8ce8ba766b747a8c047d55276543d4932fb3957e064b5474b332d42b53bffc7` |
| `artifacts/zero_asrnote_h2.txt` | 15,457 | `062c7bf97cb2971cf25e62207a013c8299f0d887a52d797506adb57da4029199` |
| `artifacts/probe5_asrnote_h2.txt` | 15,786 | `b75b3bac74e46c74b9e6aec0ce6712a11d52d645f3c635b6734a9f3b3e1a536c` |
| `artifacts/quickview_regbase.txt` | 20,199 | `af09e006aaacbd41fff3aec968f113d57570456497825387f531639c5c24c7b4` |
| `artifacts/quickview_second_plain.txt` | 21,809 | `f5576eb955ea3ed188bfef5274f71f6d9c42167deb6722476ddc07b67b0bf453` |
| `artifacts/spawn1_netmap.txt` | 26,176 | `b8d634c58fe2135b7da9b785c10d64c9ae826ec5bbec838853f68875170e6268` |
| `artifacts/prefs_now_2133.tar` | 30,720 | `961a1b98edce0c50debcd9b6c6786fb3f30063bbac0f46bd7c0a172cf1a73157` |
| `artifacts/zero_asrnote_pairs.txt` | 38,289 | `b2dc26b1944bd4bb515bbd53ab0a26c2937014dd04bb74aef6cab6e820034120` |
| `artifacts/zero_asrnote_ssl.txt` | 45,004 | `668f16aafd2f1dff29f17741fa4528bebdc7a612e4c8830fcb2ca5afbf904694` |
| `artifacts/zero_analysis.txt` | 57,330 | `b411d4ee206ee6ec2ef119ce61c78be546781b7e0be9dd98d701b5840a617d4b` |
| `artifacts/gate_login_screen_30s.png` | 58,482 | `a30de846e213d18c4b5ab5d0652cfa33447ddff995650d139d7e4ad59f8da0de` |
| `artifacts/gate_login_screen_cont.png` | 58,482 | `a30de846e213d18c4b5ab5d0652cfa33447ddff995650d139d7e4ad59f8da0de` |
| `artifacts/zero_asrnote.jsonl` | 63,579 | `3e32bca4245186b8bc88698cc9ada9d9b6192ced45b815e51f75b56ae1cd20e2` |
| `artifacts/asrnote_bodies_20261107.jsonl` | 77,698 | `4ca33932bbb69c4a86e884dcd9e9ca2b6161a7d21a44f1d612d94424425a6873` |
| `artifacts/spawn1_resp_bodies.jsonl` | 89,195 | `2481df3f6db4daf6ad86585233adf7eb2c428ac0edaa18a4bf6d39db46be9f09` |
| `artifacts/relogin_screen_now.png` | 93,524 | `2ad7ce6370c657f1d083035b66e7d3cc3866c06f0f31aeb7bedc8638e33abecb` |
| `artifacts/restore_final_screen.png` | 109,979 | `eee7bc7d07ca51aadabe951ba55a8a8b2fdb1196a7fadf5cf6aef069d483bdcd` |
| `artifacts/relogin3_screen_15s.png` | 153,339 | `0147bf27e06eb810c95fb9cb18764a66c8e22119be9c9a069df0492bfbf40ecb` |
| `artifacts/gate_click_screen_30s.png` | 198,513 | `72d33d4f3f8cef35ae2b82dd628abe11854a8868d54a163ff6232a0f68d5f40b` |
| `artifacts/login1_now.png` | 198,794 | `0cf1bbdb19065e71d79c526898fc2d88ecb10bbd96742992a64ad7918632af73` |
| `artifacts/gate_login2_screen_25s.png` | 198,983 | `831c50b57c6771b3925cc06409f3f357e4218a3a4af7c1f7e6f62223fb263b0d` |
| `artifacts/gateb2_screen_15s.png` | 198,992 | `6c1dd21a2c431e84961f3bcd869db0c0ae330a6b46c2a8c09f0a0f08dff84cd7` |
| `artifacts/gate_login4_screen_35s.png` | 199,477 | `0ffa50e2e85e5ba7c9a01583bedc38fea5f23e3cb42d3add40fefc20c98e0a89` |
| `artifacts/gate_login3_screen_30s.png` | 199,629 | `4b237cb3535edff2ef3d7f11f43ccef764ce2f7ccafa6b88a94b4b00d9470540` |
| `artifacts/h3_screen_2125.png` | 202,672 | `f6282910b14b986713d7b7190cfcd8ddf86c4256d08c2c3ec1673100c8dd58cd` |
| `artifacts/c4_screen_2122.png` | 202,738 | `718e6dc91bd72c080abe7add16746f6b13cc85b959bb1fe28de99a9284f2c584` |
| `artifacts/bypassA_screen_15s.png` | 202,861 | `c55e4b1b46ac92697fd51dd508661c9169a676d5a40a30edb513fc2170a76b77` |
| `artifacts/bypassB_screen_15s.png` | 202,921 | `d388c6f2a9add344ed5df4512775822915c39b75eb867d64db36a0d0f505e9cd` |
| `artifacts/b3_screen_25s.png` | 202,926 | `a84f14360f2e27882fa424463d7eb1d0d23ae6cb41c42264424ef320eb9c0a3c` |
| `artifacts/fullzero_screen1.png` | 203,217 | `bb02c76ce3a102bc29d153b3ecf6492888a07d4c032e07e6d6b046ec5f098f4f` |
| `artifacts/b2_screen_2126.png` | 203,393 | `7f8a962e2dbd4fa9f57b42e0e16f705875c9e1d294e01d9d5b103b02b2a319ec` |
| `artifacts/relaunch2_screen_45s.png` | 206,332 | `f67279bae46eecf792bc80467bc47a9bebafd0417b05f0dfc0f4f153d006941f` |
| `artifacts/zero_login_chain_events.jsonl` | 268,259 | `a5dc97e1e6f49831757f96bccc23acb6fe687605fc805928b8fac6b0c1e7dd72` |
| `artifacts/spawn1_key.txt` | 304,571 | `873637dffe33c57b1b0cfdd9cc165dd13c21de86bc5e47f31634ebd17a787d66` |
| `artifacts/analysis_spawn1.txt` | 313,379 | `8b23859b529a2aeab5671bcd783a08b6f41f69196d0edb9d74709254ee65ffeb` |
| `artifacts/final2_screen.png` | 331,924 | `d7e228b9eefec15e68f52e09fee22aac701f1f313847a0a3ad3c6f34f7c3be0b` |
| `artifacts/consent5_now.png` | 332,199 | `a56a3cffd53e0b60067d5f2fd154a28a45b0cebd2b69ef04791f2bd041923134` |
| `artifacts/zero2_screen.png` | 332,236 | `da406bc6f501520f3b5cf887fd1bf6bf34c54cfed1c7a6c5375d59057bc79580` |
| `artifacts/after_uiopen.png` | 332,568 | `3bfef4fbb3095e15254f38ca9db3bae96455e402c3dc99e7e3b31dd0e5371f8c` |
| `artifacts/touch_after.png` | 332,568 | `3bfef4fbb3095e15254f38ca9db3bae96455e402c3dc99e7e3b31dd0e5371f8c` |
| `artifacts/now_screen.png` | 332,877 | `e3e756eeed5c2416589fc619930590b10f10cbd188017b33f2d32435feaff437` |
| `artifacts/d16_hmac_sites_zero.jsonl` | 373,206 | `93ce0de78a612d72972f17f9dd0934efa9b36939ae8a99ef03d50b3ae0f727e1` |
| `artifacts/vcprobe_after.png` | 434,669 | `b66256412c5bc6658dce0d4134216ce63e399af704a941456e1665588a841021` |
| `artifacts/zero_hmac.jsonl` | 489,366 | `4c602c15053dfcc5633530ca9e23f978adfb9dcad58fb268fa806d6b746bd0fc` |
| `artifacts/probe6_probe_records.jsonl` | 638,285 | `8b7318fd9eaf40ac87919dfb39c9897f728d821ad673e92029bc8b7cc48f696e` |
| `artifacts/recover_screen_45s.png` | 795,871 | `dd28a60ad467e86688cda0ad82af88a48d3d9ccd5a7c6d110bc068f7d3cdc128` |
| `artifacts/relogin3_final_screen.png` | 867,452 | `3985088778f91ec0003a0bb3cfd9b36beba2a3d037c0a11c702fb21d421a4cbf` |
| `artifacts/relogin3_stable_screen.png` | 867,657 | `d066625a29fa43a1bf5ea64af425da211c8038827b7b1767ecbb1d67f8f1b281` |
| `artifacts/relogin3_after.png` | 868,048 | `f8b4b291deaac7de2c06d2259d2fcd851641ec0b4591a4d7318530f9291e19da` |
| `artifacts/relogin3_screen_35s.png` | 868,048 | `f8b4b291deaac7de2c06d2259d2fcd851641ec0b4591a4d7318530f9291e19da` |
| `artifacts/frontboard_applicationState.db` | 1,646,592 | `4b178fee766e3732443db2df488b3c89ce41dec70c79289c16183916655d27be` |
| `artifacts/relogin2_screen_40s.png` | 1,857,551 | `41b2eb468a914d2153e5d539b83ec4681114caf13bde1abe7f6335a6563622c5` |
| `artifacts/relogin2_screen_now.png` | 1,857,551 | `41b2eb468a914d2153e5d539b83ec4681114caf13bde1abe7f6335a6563622c5` |
| `artifacts/tablogin_after.png` | 1,858,138 | `f55a309338d2ccb1f15c486e45b635d1fa368e743efdeb7842147ba7c167b4fa` |
| `artifacts/probe5_events.jsonl` | 8,834,907 | `ae462ab6a8dd94264a0ec52bea0808d1526c88e284abcae28f564c27c443aae6` |

### artifacts/relaunch2/

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/relaunch2/as_rnote_h2.jsonl` | 43,522 | `7e5f7687082decc5b5cdc83596ee94827a993ce62c160d6f4bdc12933b03fc2a` |
| `artifacts/relaunch2/asrnote_h2_decoded.txt` | 30,021 | `3012c8f8da8ad99242931141e2880e189c0c38f1a5bc07d91f8bb5e5ee2c1e2c` |
| `artifacts/relaunch2/login_requests.jsonl` | 197,298 | `63714ca45e74ff7940237f0612843774c13f929836f5f58d7bc67fc47554dc94` |
| `artifacts/relaunch2/summary.json` | 49,734 | `e391a457285e8eb99f3680c76015a798592df704537673a599c96e835a87dca8` |

### artifacts/relogin3/

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/relogin3/relogin3_events.jsonl` | 269,553 | `4cc18ab6e8f59f95e337099a279e355b363ba20768f03de951421b0c99c844b8` |
| `artifacts/relogin3/relogin3_resp_bodies.jsonl` | 36,229 | `129d110e6e0ec5f551fc8a0707149a9226432c0aa98ee5c8364dd2fc650b86a7` |
| `artifacts/relogin3/relogin3_summary.json` | 1,499 | `81ccd142dd88c680fd703e36e0e9866a19db549e9e679ab2f7b79687619ce112` |

### artifacts/crashpull_2116/

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/crashpull_2116/discover-2026-11-07-051638.ips.forced-by-corea` | 41,219 | `e7c533ac62488fb1a7c5e28fa1c1e0502ce5f49fd22cc165ec00ba3faa453cbd` |

### artifacts/backup_20261107_1930/

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/backup_20261107_1930/MANIFEST.md` | 2,765 | `709159333b8f084d9254352298611b1e92e8a191b91ff29a5a26c996a5bff03b` |
| `artifacts/backup_20261107_1930/container_full.tar` | 849,715,200 | `fcae6c54099bbf65fe3f7a14739d6ae83a5d78f5c45e80e9ed9b119ead3405f2` |
| `artifacts/backup_20261107_1930/container_identity.tar` | 40,499,200 | `f3e18ef104720d9eead12be99257c4af925a88369cc37d33608efcb7f74657f5` |
| `artifacts/backup_20261107_1930/kc.tar` | 4,904,960 | `b4a84212add1981ffa72d9e5640d5fdf78dd30dd1682d47a6f7ca3e05b4be953` |
| `artifacts/backup_20261107_1930/prefs.tar` | 788,480 | `7cf3e459922c6ef47807e5f46e67e9120db55002b2d01e05c608a555ba545bd9` |

### artifacts/backup_20261107_2025/

| 文件 | size (B) | sha256 |
|---|---|---|
| `artifacts/backup_20261107_2025/MANIFEST.md` | 2,612 | `9fb734987c3fd2a602331d8d3fdc43b66c80c5186cfa939388d8b9cf7ef6ab30` |
| `artifacts/backup_20261107_2025/container_full.tar` | 837,386,240 | `869d76267e5d587b4429fa51f1951a14e61d2a8662d34c5b7e1c2bf24b1a2733` |
| `artifacts/backup_20261107_2025/container_identity.tar` | 33,034,240 | `6c5f410e415d2a4470dcd483a35b9f3c2f3389bc3968b9f29f446feafaa1db47` |
| `artifacts/backup_20261107_2025/group.tar` | 10,240 | `d85c66a600dc9248b0479fd105540392c18e592003f4122a33bfa5e8df0ede3e` |
| `artifacts/backup_20261107_2025/kc.db` | 4,165,632 | `af4ad70a8052cb9d8e0cbef4e316ce2f0a7f7a490cc313b1053e34f227c33096` |
| `artifacts/backup_20261107_2025/kc.db-shm` | 32,768 | `52d6565d178ec70a6fb6f1204a1dde4d706a117ccea858204321ad478f735897` |
| `artifacts/backup_20261107_2025/kc.db-wal` | 2,142,432 | `f176f75ff57ab6f0cb5d749d80aaa59b54e89dae0a9d3c0a04f4ed8f54045e5f` |
| `artifacts/backup_20261107_2025/keychain_items_dump.json` | 15,816 | `129969d02a176a30e0a804a2c3d6d6f64b2c26f6a7075ce79019ee3ab9c98be1` |
| `artifacts/backup_20261107_2025/prefs.tar` | 81,920 | `5aaca0300e7a81547d9ee6835232625583b470a5d8383d7c2fa282efb0a23fd6` |

## 6. headers/（静态产物，关键子集）

| 文件 | size (B) | sha256 |
|---|---|---|
| `headers/objc_classes_full.txt` | 52,726,949 | `461860a59b249c381897178c1cc1f68d357e428ca680ee762dc06ef471c34c56` |
| `headers/objc_classnames.txt` | 2,238,442 | `1312c6ba0c2e518b69e4eb501d7b07c9c248da0e1c5f1da4e3a0c27c273e27b5` |
| `headers/objc_selectors.txt` | 11,176,850 | `2d17771723fbf1cbd7bbf9f55b5605a9c1fbe00ad6417cadef9c0f178af593fe` |
| `headers/crypt_page_disasm.txt` | 73,759 | `3fa98d4f12411f8ced4429d1ff4ea5c9f1e28f2d573570c9fa74fa5bff027e3c` |
| `headers/crypt_page_calls.txt` | 20,428 | `855198a08ac222d5281bc5691b33e66786538d040e54841dfa7511f4d7b17b80` |
| `headers/macho_loadcmds.txt` | 827,339 | `9873288b49db02300b46775f13f9937577312405e2de061c3bbed72161739433` |
| `headers/sections.txt` | 8,155 | `8aab16e1a13d96dc918496cac1bf48c22a82f1fde3f240757f5ee329315c9a1d` |
| `headers/cap954_main_sign.txt` | 107,286 | `cd9af8a8114df5ac4b27db38c533c1102dfec308946d5fd538b80c948a213164` |
| `headers/cap954_main_as_ssl.txt` | 24,045 | `54c790412f262421ba3c8722d4ee1e0d2a344a597ad473f5f278b972c9dddab6` |
| `headers/cap954_main_requests.tsv` | 21,597 | `0d1f8a12cba373dfb5a97a0ccfc633b0c8be669c950383df0c4aeefb5a0a3290` |
| `headers/endpoint_owner_map.tsv` | 30,206 | `adad6a31d266d671d277538798476fa60ae79e523a90ba23cc04c733777f7647` |
| `headers/verify_sig_nsig.txt` | 1,668 | `7082507762ef69c43a1f6526275d9c36d2b88c0b3feb0c7c93e113d4098a223e` |
| `headers/classdiff_945_vs_954.txt` | 2,702,457 | `7ed2a75f3c5f7f6d5b7eea305809d4b2c30122c58703050efd57acba8a5589b9` |
| `headers/info_plist_diff_945_vs_954.txt` | 4,110 | `6377c15bfd4e56f4c4b5d663157d3c6fea3cdab61bfce2ddcd0b7fd0f65646aa` |
| `headers/cronet_strings.txt` | 162,202 | `f421b417e1c775bdaa695276f0cacb752e6e364133b357a054ca6d265944aba2` |
| `headers/cronet_xrefs.txt` | 24,238 | `216b139bf2a1d2824976a26af4f087a1e16dc9a74348f29cc49deca99ad788e4` |

## 7. binary_analysis/（关键子集）

| 文件 | size (B) | sha256 |
|---|---|---|
| `binary_analysis/lane_matrix_9_54.md` | 2,862 | `e5cd2f22ecd3ee14a4c40ff7823aeab783f43077d682036edeea61d0a4749d78` |
| `binary_analysis/dispatcher_cfg_9_54.txt` | 79,149 | `20349a2dcd1d014b4ae41dd115d87ffc9e899da5d811ec223998df01bcbc82d4` |
| `binary_analysis/imports_9_54.txt` | 362,590 | `4f67151427f3abac0029a379dfad9deb721530a18c2bfc51abc528051da22d0b` |
| `binary_analysis/classes_9_54.txt` | 7,354,776 | `e5b2ae17043b41ed28fc3f8d8dd2aed1e4d9f8daa6416805a5041c75e2c55c69` |
| `binary_analysis/dis_signcore.txt` | 13,155 | `2aca50eedfd727806d4abde3dc0234ecef95c1746402e82e71885eb9ad9f8341` |
| `binary_analysis/dis_titiny.txt` | 19,557 | `516ed99db72dddd4d76dd4f9728fb50f3869f1ca48973fa3192dd6beee792a2c` |
| `binary_analysis/dis_xyxx.txt` | 10,458 | `564010c102229c84597a91ef09fd99b3f44c30d024846f16c55763fe805b37c1` |

## 8. scripts/（分析脚本，关键子集）

| 文件 | size (B) | sha256 |
|---|---|---|
| `scripts/lead/verify_capture.py` | 6,822 | `f55b9e5087ca660ebfe24a32a05f7c0753bd7cc9b59f73bf4f36dc4ebfbcbc91` |
| `scripts/lead/find_events.py` | 1,158 | `bb5d5f7671e554f7c37fb7bda35f9337449e6fb6b9f5d00cd3a535d83bc36f02` |
| `scripts/lead/list_sign_urls.py` | 462 | `bdefd0c2d75504e6100ebcd003cdacb215c2a3c2365279dd495de8a2433c2620` |
| `scripts/static_entry/verify_sig_nsig_954.py` | 15,629 | `03e76cf428706b9dfb4d99f54b32a6c3929c319b7bc4c410c66798b564ecbecd` |
| `scripts/static_entry/macholib954.py` | 9,513 | `0bfb6368bf18fcf866fdbe5e17c9cd8f45dce1a3096e96448dc79b5ee63d061c` |
| `scripts/static_entry/crypt_page.py` | 4,480 | `c632933190e7dce8fdd164576c790e697b288388c87cf989f0dee8823f2eaacd` |
| `scripts/sig/verify_sig954.py` | 9,735 | `1cac73a67994d08c59ad189f953c3ec086d4104adc42c2c6494743cb53b2a683` |
| `scripts/sig/t_nsig.py` | 4,721 | `e2c80eef212284942f7d1a8dbaea80cc3501bc6655e18bd7f695611d1c8592e2` |
| `scripts/sig/t_s4.py` | 3,161 | `fe0c2fefbbf24253c9f83250894efa585bfb5ca4b6cd1b2b139001699609371c` |
| `scripts/sig/t_lane_matrix.py` | 6,891 | `269d74c73f5fdd685f85dcdd7f003583e2b488b4342bd324a03a5272109fd251` |
| `scripts/dyn/xhs954_parse.py` | 3,810 | `a910d0f693ee48a8367ae7709c772ef2300e4516601a47f2babe14fe7c253e48` |
| `scripts/dyn/xhs954_h2_extract.py` | 3,397 | `b0e46e4b4cf5c3047952d9c9b9c019499307d778e70c52aa2bc97f5731dcc9ca` |

## 9. 统计

- capture JSONL：**87** 个
- hooks：**89** 个
- docs：**12** 份
- 项目合计：**4,141,566,669** B（3.86 GiB）
- 清单生成耗时：3.5s

## 10. 纯算阶段新增工件（2026-11-08）

| 路径 | 字节 | SHA-256 |
|---|---|---|
| `pure/__init__.py` | 341 | `5f8946762014abdf8fd7cacaa7b1da76e6e06386eb581c68409bc7bbb910edf6` |
| `pure/d.py` | 12528 | `8a765e404299a4f2c4454be691209f9a8f495f668b0d96531510bb65f4fe19a7` |
| `pure/lane16.py` | 12642 | `b11689109e961ee1045181d8fa99e104b947ab74600abdcf131f0998d6273f01` |
| `pure/mua.py` | 14337 | `ba4b84d4b6b3125b342aa7957644f983a6828c0471e64ceae6460f3de4887070` |
| `pure/s1_local.py` | 4692 | `5e7e5f88347ce9668344eccdd67cac7664817e005e78164c7251473c1ed4c29f` |
| `pure/signer.py` | 8749 | `b006aecd7f7502b11db2d75be68c2dd129424da8fa4b5997655b9b2d59d7ba31` |
| `pure/xvm.py` | 26593 | `8d8f3189b7ce21ae51b3d5763ae2525bf9cd9e04087b888d285b1b3ec986dedf` |
| `scripts/devirt/s1_pure.py` | 7565 | `8ec3de3ac58b5388cb46ff606a287be2b4347397ff3b6a9a865d72b25989d8df` |
| `scripts/devirt/emu954.py` | 83503 | `dc1554431bbbb008fcf674e440cfeec226fa474270a790521fab79e27f13be32` |
| `scripts/lead/verify_s1_lead.py` | 2466 | `4671502e4860f50f187c17509511b0fe77170f982f51fb5229988ba9fe954ee6` |
| `scripts/lead/test_signer_s1.py` | 2083 | `3ff69cddf3e0b63ca35d09b8869e83b5464d116d3defd54912b1c2845af67b36` |
| `scripts/lead/verify_signers_batch.py` | 3597 | `f91bac1489720ed3fbbd4383d99cd2c3a2e3975363d0f800b8cadddad773d053` |
| `scripts/lane/verify_s1_pure.py` | 13542 | `37f0799c7bb73da6af607dad1eaf115ce8215805b0dc9998a95155167fc9cd95` |
| `oracle/sign_corpus.jsonl` | 8943579 | `15ff23c12dcac3b75da8999ef33ca6611589cdebd44258f0822e6e0153349e15` |
| `oracle/sign_corpus_20261108_new.jsonl` | 951652 | `9810633cf6ed1047abe6725c54f4a512d491b2959de4df125f5471d174964a8f` |
| `oracle/sign_corpus_20261108_new_F.jsonl` | 609366 | `90e33336b2ac9ddc0ae0266abefdcc6c11b171d8e318f90231a978743453448a` |
| `oracle/d_corpus.jsonl` | 60527 | `abc7cc8607f2c890509dd74d3432adf957ff6c6f45b5d9436de1f38f27ce9043` |
| `oracle/internal_mua_roundtrip.jsonl` | 20052 | `8e7d4daa1a9858f9586a11fcf100ce2869c22c9879b61bf394c3a91e7c3f10ef` |
| `oracle/internal_hmac.jsonl` | 842015 | `d4c954d7459af1ca903c21e4d18b02176110aa2dba12f2587b9e3354fb293c83` |
| `oracle/asrnote_corpus.jsonl` | 402498 | `9b6c9c000962686cb67453b0c4e91b50f9af4bd128b5ff89b3930ba20208266b` |
| `binary_analysis/devirt954/cfg.json` | 2259355 | `9835ede1b22ec3a07519337ad52a858b6c0e40f68015f7eccf9d4d6ab7b221b9` |
| `binary_analysis/devirt954/gf_blocks.csv` | 11419 | `f855695a69dd38d6d5a801ea8f563c07d464b2b5b5faf472373688e50825afb7` |
| `binary_analysis/lane954/net_ops_9_54.json` | 59475 | `8ee028fb112b3c4a0d2603934160fea336ca552c956998cb8f4b8996cfbfbef5` |
| `binary_analysis/lane954/lane_matrix_9_54.json` | 9106 | `e75d32016e2e5b191e9fff1ed3398897de94713d4d162940bcb41d8c673a12d5` |
| `artifacts/xvm_vm/golden_ctr94.json` | 1410 | `3ac390aa8c4f3519c003facd8dcadef91ecb0e9b3089d62aea477b0b02d76619` |
| `artifacts/xvm_vm/out57_ctr94.bin` | 57 | `a70198d7f22148e98076803a82246a102adc095b09c1828c990c7f75308f0128` |
| `artifacts/xvm_vm/staging_ctr94.bin` | 1116 | `26e72c47ea45f132247be4869878456b7e93339d466131ca21da76856e8865d5` |
| `artifacts/xvm_vm/page_114F11000.bin` | 4096 | `680cf3f96650177cee9231669c99af2d590b3e20e8f69f058d0b2a61fed4704b` |
| `artifacts/xvm_vm/inst_460_0x400.bin` | 1024 | `4bb9782ac722f18ad62465db88a848dd9b750fc13cdabd204371542fdf9fedf0` |
| `artifacts/xvm_vm/module_468_0x200.bin` | 512 | `9695f8b64bc6a1f1a2b038371b3c04978b6a4ec67069ea1b3ae4c6b022a28f7f` |
| `artifacts/devirt954/corpus_backtest.json` | 14955 | `a5624fae5753f9456eaf79ad58da4db16750bc54cac86e02873910bd6b7c397b` |
| `artifacts/devirt954/preset_independence.json` | 2627 | `40b2e93fc4d276fe2f94fc26f3e4b3cfd2e92956d371c68cb34a02d44e9907e6` |
| `artifacts/lane954/s1_pure_verify.json` | 21152 | `1ab0b19d192ff6dcb91ed9f1f674d4563eae3cad6320f7cf199f705bd58d127b` |
| `docs/PURE_DELIVERY_9_54.md` | 16072 | `479f4aad8f457f8bdfec4bf8c4f3ccf9fe384e9564d5a1aebc7260d0cc37b60c` |
| `docs/LANE_9_54.md` | 26835 | `03be90b1561b467542f54e04616cf9ec59874fd6873aa46cf4397d5562f7c122` |
| `docs/MUA_D_9_54.md` | 35625 | `e84c72d888bfca3bf80dd56415403e0b01d44be05e32f4ee707d0f5402828e73` |
| `docs/XVM_9_54.md` | 73974 | `952944eb152cbffd17526ac6a00dffa47c221a452809869969bcaf541d9d25f3` |
| `docs/DEVIRT_9_54.md` | 55722 | `156c67c3e9c5ce7bb3d6d1a67f64cab4661b9e680ecf393576a332f69c94c7cc` |
| `docs/S1_PRODUCER_9_54.md` | 15831 | `bd56db30804f6fb7e198dfeecd385289ff056f4971b72f5fe67a748aee985ff0` |
| `docs/S1_PURE_VERIFY_9_54.md` | 17670 | `437d71785c57eb62859e7df8c64937a69e86a032d3e0a3ca1f75a99250582cfe` |
| `docs/LEAD_FINDINGS_9_54.md` | 47456 | `858197c5d1fa137d9b9073bf75defc6ebe6ef5bbb996a7a73a4e87be9280391a` |
| `docs/FINAL_DELIVERY_9_54.md` | 45485 | `f9c513cac5ce3b8e6e03ea54fb8acf9c9dc2ab20fa15c2dddcbf93b59cae55ff` |

> 说明：`pure/` 为纯算交付模块；`scripts/devirt/{emu954,s1_pure}.py` 为 s1 本地全模拟后端；`oracle/*` 为对拍语料（不可作为运行时依赖）；`artifacts/xvm_vm/*` 为真机引擎实例快照（取证/回归用，pure 运行时不读）。

## §11 最终 hash 快照（2026-11-08 16:47，交付冻结 v2）

| 文件 | 字节 | sha256 |
|---|---|---|
| `docs/PURE_DELIVERY_9_54.md` | 18,321 | `1381e8b8f38234191b9e3f1c71b96ce075352675989a101ab63601d1c895bce0` |
| `docs/FINAL_DELIVERY_9_54.md` | 45,677 | `5bb9c0c6a7d508f3cee0fe331fb81fe3adef0bc040980748e1cff75f1a02ed1e` |
| `docs/LEAD_FINDINGS_9_54.md` | 52,815 | `2bc8a78dfade8aa5812723426b5eeae9f021b5b9e8a384b7aef4d98a7faaef24` |
| `docs/DEVIRT_9_54.md` | 61,632 | `1d3d4a730a57bdc7f1b18a6cf537b334d755e63868c751d238af934cc21585d7` |
| `docs/XVM_9_54.md` | 73,974 | `952944eb152cbffd17526ac6a00dffa47c221a452809869969bcaf541d9d25f3` |
| `docs/LANE_9_54.md` | 26,835 | `03be90b1561b467542f54e04616cf9ec59874fd6873aa46cf4397d5562f7c122` |
| `docs/MUA_D_9_54.md` | 36,449 | `9fac821d8078691eead9331f9b92488166aabb7c9eb7f832fd75c0d9ecc2c8b9` |
| `docs/VD_PURE_9_54.md` | 7,792 | `1b03ffb79ef5a1cace760f295e27ecb2f7f0dd43733ce0a9c98097aa6568e8e1` |
| `docs/S1_PURE_VERIFY_9_54.md` | 17,670 | `437d71785c57eb62859e7df8c64937a69e86a032d3e0a3ca1f75a99250582cfe` |
| `docs/S1_PRODUCER_9_54.md` | 15,831 | `bd56db30804f6fb7e198dfeecd385289ff056f4971b72f5fe67a748aee985ff0` |
| `docs/ORACLE_MUA_9_54.md` | 33,712 | `33c3a69a960801006086b4f033b565227cb68a69101a2ce20310ba0b34036e2b` |
| `README.md` | 9,577 | `669b9bf1564c6a1c42026c43212a05c0264f885126dcd6f8b8a1110058683c5f` |
| `pure/lane16.py` | 12,642 | `b11689109e961ee1045181d8fa99e104b947ab74600abdcf131f0998d6273f01` |
| `pure/xvm.py` | 26,593 | `8d8f3189b7ce21ae51b3d5763ae2525bf9cd9e04087b888d285b1b3ec986dedf` |
| `pure/s1_local.py` | 4,692 | `5e7e5f88347ce9668344eccdd67cac7664817e005e78164c7251473c1ed4c29f` |
| `pure/mua.py` | 14,730 | `e9473edb50ee56ab2d0662993c0ea7a176cce145ee1d2636bc2abf0937023e5f` |
| `pure/d.py` | 12,528 | `8a765e404299a4f2c4454be691209f9a8f495f668b0d96531510bb65f4fe19a7` |
| `pure/signer.py` | 10,230 | `91253023510f53a0b7dc4fa9062c22cb8e2c1b7d54dc96802921259a10897332` |
| `scripts/devirt/s1_pure.py` | 7,565 | `8ec3de3ac58b5388cb46ff606a287be2b4347397ff3b6a9a865d72b25989d8df` |
| `scripts/devirt/emu954.py` | 83,503 | `dc1554431bbbb008fcf674e440cfeec226fa474270a790521fab79e27f13be32` |
| `scripts/lead/accept_all.py` | 5,491 | `e92ca1d86ce1748322360cdd846ff8ffb7bb9f6f4cb043d0b456d6689088642d` |
| `oracle/d_corpus.jsonl` | 60,527 | `abc7cc8607f2c890509dd74d3432adf957ff6c6f45b5d9436de1f38f27ce9043` |
| `artifacts/accept/accept_20261108_164240.json` | 573 | `d81d07d390d2bd170b8ccc9cba8883b557987f5ee93aaf478f927014a48855e9` |
| `artifacts/devirt954/corpus_backtest.json` | 14,955 | `a5624fae5753f9456eaf79ad58da4db16750bc54cac86e02873910bd6b7c397b` |
| `artifacts/devirt954/preset_independence.json` | 2,627 | `40b2e93fc4d276fe2f94fc26f3e4b3cfd2e92956d371c68cb34a02d44e9907e6` |
| `artifacts/devirt954/emu_rand_ablation.json` | 2,712 | `e19da8d86f6d50073f36eb65e510363c20417c306c55080343fb77bbe9ac430e` |
| `artifacts/devirt954/emu_rand_trace.json` | 1,734 | `ef9fd09c2b9a42210a8c6910bf1db377a214fd7148fcbd8d540335e4c9d0c215` |
| `artifacts/devirt954/r13_payload_replay.json` | 493 | `f8809551afe2d1fb1f8dc57aba00cbae86a68807bdd724c67fbe7c2653d749ed` |
| `artifacts/mua954/vd_pure_verify.json` | 20,407 | `abaa1502e2f79c0c1b22c62fb0be89ebed76857cf99d142eb62317cd52f949f4` |
| `artifacts/lane954/s1_pure_verify.json` | 21,152 | `1ab0b19d192ff6dcb91ed9f1f674d4563eae3cad6320f7cf199f705bd58d127b` |
| `capture/xhs954_rand_20261108_163559.json` | 66,729 | `57b6a095898a709dd7816b0a8220b9f4cbc93586a97614adc12b069add2175e1` |
| `capture/xhs954_rand2_20261108_164031.json` | 92,426 | `390415b145c866d66cba594455bb3bee1d4f13432bd83dcc589b144168d93dd3` |
| `capture/xhs954_randbytes_20261108_164234.json` | 2,051 | `8b839a33eaf7f971c698b93667ebb9a79bf0d08c1738935ca0fd7cb9c33200f3` |

## 12. cfg / e.sid 阶段（2026-11-08 17:18）新增工件

| 路径 | 大小 | sha256 | 说明 |
|---|---|---|---|
| pure/cfg.py | 5060 | 9aaec281e5148fac41a0e862aa8307284b447ad3921cfb45abeea7651b332a1f | cfg data blob 纯算解密 |
| pure/sid.py | 3030 | 5143dd784fff2c7bd7173160f3741aa6563a455532ebaab44d8b38dd8d32354d | e.sid make/parse/render |
| pure/signer.py | 11124 | 31233e2b6be843a458736045e167acced4499208627f091576cac9f668611db5 | +build_e（sid/uid） |
| scripts/lead/verify_cfg_pure.py | 1874 | c3f514acd8454fd1294db606d7b42bf3279c2e9faadbbfe5b3fcbc4ec62c4d87 | cfg 解密独立回归 |
| scripts/lead/accept_all.py | 6595 | e153320625216d6bc65ffc81620ae4fd96514950de5f7254f34f1c8a41708626 | 7 项一键验收（含 cfg/sid） |
| docs/CFG_BLOB_9_54.md | 11183 | a23bb0e1592d7b462182d4e1c45676ee06d6551f7265a568fff80033d16c48ec | cfg 消费/解密/明文分析 |
| artifacts/cfg_full/20261108_F/ | - | - | 21 文件；cfg_data_raw.bin 10464B sha a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793 |
| artifacts/mua954/cfg_blob_analysis.json | 9227 | 6abb9d9c0bbd16ca3d4950758bcb120b1b7ec9b4ecd4effd0e1f0699b08370a2 | cfg 解密谱系/排除项 |
| artifacts/mua954/cfg_plain_10454.json | 10454 | cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698 | cfg 明文 10,454B |
| artifacts/sidgen/SUMMARY_20261108.md | 6890 | c3037f8f9e0c00e149f7cba22d08df1911a71fef2f328df7932ffb749eda2112 | e.sid 窗口 B 取证/负结果 |
| artifacts/sidgen/summary_20261108.json | 3242 | 681346288d3a0e37d0adeadb5d0cb1fb6650235febd19aba139672a26bd21d03 | 机读汇总 |
| docs/ORACLE_MUA_9_54.md | 37936 | ed7bde3e62320b499acdc14ee41619ba2a058a0d03d40c5db87f039b45022f77 | +§10 e.sid |
| artifacts/accept/accept_20261108_171808.json | 766 | affbca171657d272883af1b817f3b2cd5bf17817f7415ea7fd1f72444f9363e8 | ALL_PASS 证据（7 项） |

## §12 纯算 E2E / 验收工件（2026-11-08 17:26）

| 工件 | 大小 | sha256 |
|---|---|---|
| `scripts/lead/pure_e2e_register.py` | 见文件 | 见 hashes_final |
| `artifacts/pure_e2e/e2e_register_F.json` | ~3.3KB | 见 hashes_final |
| `artifacts/accept/accept_20261108_172913.json` | 8 项 ALL_PASS | 见 hashes_final |
| `pure/sid.py` / `pure/cfg.py` / `pure/s1_local.py` | — | 见 hashes_final |

---

## 13. shield / Xy-Ter-Str 阶段（2026-11-09 03:25）

| 文件 | 说明 |
|---|---|
| `pure/xyter.py` | shield 218 纯算（build/verify/decode） |
| `docs/XYTER_PURE_9_54.md` | shield 纯算交付说明 |
| `docs/XYTER_9_54.md` | 算法长文（devirt，§0–§22.6） |
| `docs/XYTER_TOKEN_9_54.md` | shield 与 96B token 关系判定（mua954，task-29） |
| `docs/XYTER_STRUCT_9_54.md` | 结构段静态判定（mua954，task-30，在产） |
| `artifacts/xyter/ra218_samples_*.jsonl` | 86 条 218 样本（dynamic） |
| `artifacts/xyter/c12_cores_*.jsonl` | 42 条 core 入参/输出（dynamic） |
| `artifacts/xyter/core_args_*.jsonl` | 40 条 A 窗 core 入参（dynamic） |
| `artifacts/devirt954/xyter_ks160.json` | KS160 定稿（前 142 反解+末 18 emu） |
| `artifacts/devirt954/xyter_pt160_layout.json` | PT160 布局表 |
| `artifacts/devirt954/verify_xyter.json` | devirt 独立验收 36/36 |
| `artifacts/devirt954/xyter52_*.json` | 长度律/差分/emu 探针 |
| `artifacts/accept/accept_20261109_032728.json` | 9 项 ALL_PASS 证据 |

（精确 hash 见 `artifacts/hashes_final_20261108.md` 刷新后的第 1/2/3/5 节。）

（task-30 补：`docs/XYTER_STRUCT_9_54.md` 11,442B sha256 98DC8847…56EECEB；`artifacts/mua954/xyter_struct.json` 14,828B sha256 2382BD2D…3AF65FA8；`xyter_struct_verify.json` 189B sha256 96BD2385…CAA6378；t30_* 分析脚本与探针 JSON 在 artifacts/mua954/。）
