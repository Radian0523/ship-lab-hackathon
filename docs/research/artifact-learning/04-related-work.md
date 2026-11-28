# 先行研究マップ

更新日: 2026-11-28。会話時の文献調査を再整理。★は今回リンク先の概要も再確認した重要文献。他の文献は再精読・リンク確認が必要。数字は論文報告値であり本研究の実測値ではない。プレプリントの査読状況・公開重み・データ利用条件も別途確認する。

## 評価モデル・修正フィードバック

| 文献 | 主な貢献 | 今回との差分・示唆 |
| --- | --- | --- |
| ★ [CriticGPT / Finding GPT-4's mistakes with GPT-4 (2024)](https://openai.com/index/finding-gpt4s-mistakes-with-gpt-4/) | 人間が挿入したバグを用いコードの問題点を指摘するモデルを学習。人間のレビュー支援でも有効。 | 欠陥生成・説明の自動化、構造化視覚成果物への転用が課題。 |
| ★ [CTRL: Teaching Language Models to Critique via Reinforcement Learning (ICML 2025)](https://proceedings.mlr.press/v267/xie25a.html) | 固定の生成器の修正成功率を最大化するCriticを人間の教師信号なしにRLで学習。強い生成器への転用も報告。 | フィードバック後品質を目的にすべき。コードのテストに相当する独立評価がない領域への応用が課題。 |
| [BugLab: Self-Supervised Bug Detection and Repair (NeurIPS 2021)](https://proceedings.neurips.cc/paper_files/paper/2021/file/ea96efc03b9a050d895110db8c4af057-Paper.pdf) | 欠陥注入器と検出・修復器の学習。難しい合成バグを生成する。 | 欠陥生成器とCriticを競わせるだけでは新規性がない。 |
| ★ [On Distribution Shift in Learning-based Bug Detectors (ICML 2022)](https://proceedings.mlr.press/v162/he22a.html) | 合成バグで高精度でも実際のリポジトリで低精度となる分布差を分析し、合成→実データの二段階学習を提案。 | 実際の生成AIの失敗による評価を必須にする。 |
| ★ [EditThinker (2025, revised 2026)](https://arxiv.org/abs/2512.05965) | 8B VLMを既存の画像編集器に接続し、批評・指示修正・再編集を繰り返す。専門家デモSFTと結果に基づくRL、167kステップデータ。 | 最も近い視覚領域の先行研究の一つ。少数成果物の内部構造を利用した教師信号の生成・因果的診断を比較。 |
| [DepictQA (ECCV 2024)](https://depictqa.github.io/) | 画像品質の自然言語説明・比較。 | レンダリングの原因となった編集可能構造を特定できるか。 |
| [AnomalyGPT (AAAI 2024)](https://mlanthology.org/aaai/2024/gu2024aaai-anomalygpt/) | 合成異常を用いた工業製品画像の異常検出・説明。few-shot参照条件を評価。 | 異常の説明から内部構造の修正へ。参照1枚と学習1枚を混同しない。 |
| [RealNet (CVPR 2024)](https://openaccess.thecvf.com/content/CVPR2024/papers/Zhang_RealNet_A_Feature_Selection_Network_with_Realistic_Synthetic_Anomaly_for_CVPR_2024_paper.pdf) | 拡散モデルによる現実的な合成異常の生成と検出。 | ピクセルノイズでなく編集構造への意味的介入が候補。 |
| [TextGrad (Nature 2025)](https://www.nature.com/articles/s41586-025-08661-4) | 自然言語フィードバックによるAIシステムの最適化。 | 自然言語の修正指示を勾配に見立てる発想は既存。専門評価器のデータ効率が課題。 |
| [Prometheus 2 (2024)](https://aclanthology.org/2024.emnlp-main.248/) | オープンなLLM評価モデル。 | スコアと修正可能な指示を区別。 |
| [CritiqueLLM (2024)](https://arxiv.org/abs/2311.18702) | 批評生成の学習。 | 批評の妥当性だけでなく実際の改善を評価。 |
| [SlideAudit](https://pmc.ncbi.nlm.nih.gov/articles/PMC13227769/) | 構造化されたスライドの意図的な劣化と評価。 | 視覚的・構造的欠陥注入そのものは既存。 |
| [ReCAD (2025)](https://aclanthology.org/2025.acl-long.489/) | CADにおけるフィードバック・修正に関する候補文献。 | 詳細な手法・適用条件を精読する。 |
| [CriticGen (2026)](https://aclanthology.org/2026.aacl-long.178/) | 評価基準・批評に関する候補文献。 | 詳細未再確認。 |

## 生成・逆再構築

| 文献 | 主な貢献 | 今回との差分・示唆 |
| --- | --- | --- |
| [DreamCoder (2021)](https://arxiv.org/abs/2006.08381) / [2023](https://doi.org/10.1098/rsta.2022.0050) | プログラム探索と共通抽象化による再利用可能な技能の獲得。 | 成果物から技能を抽出する思想は既存。 |
| [Example-based Authoring of Procedural Modeling Programs (2018)](https://doi.org/10.1111/cgf.13371) | 少数の構造化例から制作規則・変動を学習。 | 少量構造化データから規則を学ぶ研究はLLM以前から存在。 |
| [CAD-Recode (ICCV 2025)](https://arxiv.org/abs/2412.14042) | 点群から編集可能CADプログラムを生成。大規模合成データでLLMを学習。 | 少数の実成果物からの拡張とは条件が異なる。 |
| [MimicGen (CoRL 2023)](https://arxiv.org/abs/2310.17596) / [デモ](https://mimicgen.github.io/) | 少数のロボット実演を物体基準で変換して大量の実演を生成。 | 操作履歴を必要とする。 |
| [Zero-to-CAD (2026)](https://arxiv.org/abs/2604.24479) | エージェントによるCADコードの生成・実行・検証とVLM学習。 | 実行環境による合成教師信号は既存。 |
| [PLLM (2026)](https://arxiv.org/abs/2602.12561) | 形状から制作プログラムを疑似ラベル化し実行検証・再学習。 | 少数成果物・複数ドメイン条件を比較。 |
| ★ [Repo2Agent / Understanding by Reconstruction (2026)](https://arxiv.org/abs/2603.11103) | 完成済みリポジトリから依存グラフ等に基づく仮想開発過程を生成し継続事前学習。 | 制作過程を復元する問題意識は直接一致。小規模SFT・複数領域・評価への転用が差分候補。 |
| ★ [Workbook Time Machine (COLM 2026)](https://arxiv.org/abs/2608.07873) / [コード](https://github.com/microsoft/WTM-Bench) | 完成済みExcelから入力・出力・指示の組を自動生成するベンチマーク構築。 | 依存関係による逆分解は既存。分野横断・SFT効果を検証する。 |
| [DOMINO (2026)](https://arxiv.org/abs/2605.30039) | 専門分野の本質的な表現を用いた合成データ生成。 | データの情報量・専門性抽出の比較対象。 |
| [Agent-R² (2026)](https://arxiv.org/abs/2611.08219) | 実業務ファイルから合成タスクを生成し小型エージェントを学習。 | 実成果物を用いた適応学習も既存。 |

## Live2D関連

| 文献・ツール | 内容 |
| --- | --- |
| ★ [Bunraku (2026-07-29, preprint)](https://arxiv.org/abs/2607.27348) / [デモ](https://bunraku-live2d.github.io/) / [GitHub](https://github.com/SparcAI-Inc/Bunraku) | 1枚のイラストからRGBAレイヤー、メッシュ、パラメータ駆動の頂点変位を生成。全パーツの同時予測が重要。概要では50体のholdoutで頂点変位方向コサイン0.768（中央値0.828）。会話時には8,884体のコーパス、Stage 2の1,443体・約35.7万パーツ変形、5.1M Transformer、色・動きの拡張も確認したが、詳細は本文の版・表・設定を再確認すること。公開重み・データの利用可能性は未確認。 |
| [See-through](https://github.com/jackyrx/NX_see-through) | イラストのレイヤー分解・補完。 |
| [Talking Head Anime 4](https://arxiv.org/abs/2311.17409) | ポーズ入力によるアニメ画像生成。編集可能なリグの出力とは異なる。 |
| [PSD2Live](https://github.com/tsunehimatoi/psd2live) | 自動モデリングの実装候補。品質と出力形式は未検証。 |
| [Inkinesis](https://codewayco.github.io/inkinesis-webpage/) | リギング・パーツ間の連動を扱う関連研究候補。 |
| [CubismExternalEditMCP](https://github.com/nana7chi/CubismExternalEditMCP) | 外部編集の実装候補。動作未検証。 |

## 新規性の結論

- 生成・評価の専門化、合成データ、意図的な欠陥注入、Criticによる反復修正、構造依存の逆分解はそれぞれ既存。
- 有望なのは、少数成果物の内部構造と実行結果の対応を教師信号に利用すること、実生成器の失敗への分布適応、未知の生成器への転用、同予算での生成SFT対Critic SFT比較。
- これらも新規性の候補であり、既存研究の組み合わせを超えるアルゴリズム・比較結果が必要。
- 優先精読: CTRL → EditThinker → BugLab → Distribution Shift → CriticGPT → Workbook Time Machine → Repo2Agent → Bunraku。TextGrad・AnomalyGPTも補助。
- 検索語: artifact corruption, counterfactual supervision, synthetic bug detection distribution shift, transferable critic, feedback-driven refinement, inverse procedural modeling, data-efficient skill acquisition, structured visual artifact repair。
