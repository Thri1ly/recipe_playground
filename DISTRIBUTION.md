# 食谱本体 v1.1 · P3 发布副本

## 来源与范围

原始菜谱来自 [Anduin2017/HowToCook](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b) 的锁定提交。24 篇 Markdown 原文及其路径、摘要见 [清单](data/corpus_manifest.json)，另有独立审校包副本、摘录、标注和衍生图。原文中的相对图片链接为上游引用，图片未打包。上游仓库的 [LICENSE 原文](data/LICENSE.HowToCook) 随附，内容为 The Unlicense。此说明只标识上游材料，本项目其他内容未另行指定许可证。没有随附第三方运行环境或依赖二进制文件。

## 复核状态

- 正式 §8.2 为 PARTIAL，原评估退出 2。试建、全量各 65 项测试通过。AI 对齐表一致不构成人工冻结。原草案与 g 审校材料均未修改，g 为 AI，协调者有先验接触，未声明独立真人盲审。正式三项指标为 N/A。
- 两轮 [报告](reports/evaluation_report.md) 保留实际差异和待裁决项。未把筛查结果当作成品安全保证。首次独立判读只发 review/blank.zip，勿将其他文件交给盲审者。

## 副本与原项目的区别

仅在副本移除了绝对路径和用户名，日志中的点号表示项目根目录，TEMP 或 TEMP_INPUT 代表临时位置。报告中另更新了本地归档位置说明。未改写原始查询行、图、测试、代码、锁定清单、PLAN、草案或 AI 原件。原始报告摘要和保护清单见 provenance/。压缩包原件含本机信息，仅在原工作区保存。

- reports/iterations/pre_p3/baseline.zip 仅含试建和全量各四份旧输入。成员字节与原归档一致，见 [转换记录](provenance/packaging.json)。保护表只替换该 ZIP 的摘要，两个 ai_evidence.json 的 baseline_sha256 同步指向精简包。reports/p3_verification.json 记录脱敏后报告的实际摘要。
- reports/iterations/20261225_baseline/ 仅保留两套 summary.json 和 cq_diff.json。迭代日志中提到的原始 ZIP 与首轮 P3 过程包只保留在原项目。中间 N-Triples、空命令输出、依赖、缓存和上游检出未打包。保留 Turtle、两轮实际查询、对照与验收证据。
- .gitattributes 禁止自动换行转换，以保护逐字节摘要。请保持现有文件字节。项目使用 Windows 版 PowerShell 7 和 Python 3.12，重建时按 README 准备 Git、uv 和 Java，脚本会下载已锁定的依赖及上游检出。重建可写出机器路径，请与待发布副本分开。
- 在项目根目录用 python -B verify_snapshot.py 可离线核对发布快照，无需 Java。该检查只验证字节、对照输入和已保存状态。若已按 README 准备依赖，可运行 python scripts/ai_review.py --pilot 和 python scripts/ai_review.py 复算对照。reports/verify_delivery.py 还依赖指定摘要的 .tools/robot.jar。重新构建产生新时间、图空白节点及环境路径，届时原始发布快照哈希不再适用。
