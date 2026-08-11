# Changelog

このファイルは [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に準拠し、
バージョン番号は [Semantic Versioning](https://semver.org/lang/ja/) に従います。

## [0.4.1] - 未リリース

### 修正

- 外部 .blend を覗く処理の後始末が、ホストファイルが既にリンクしていた同じ .blend の
  ライブラリまで削除していた問題を修正。コレクションを選択しただけで既存のリンク
  （コレクション・オブジェクト・シーン）が失われることがなくなりました
- View Layer ドロップダウンの項目を Blender へ渡したあと Python 側が参照を保持しておらず、
  表示の乱れや選択の不整合、最悪はクラッシュにつながり得た問題を修正。あわせて項目の
  再構築を抑えたため、パネル描画時の処理も軽くなりました
- 配布 zip に `LICENSE` が同梱されない場合があった問題を修正（v0.4.0 の zip が該当）

### 変更

- Preferences の最上位セクション名を `General` に統一し、N-panel タブ名の項目を
  `Category (N-Panel)` に改称

## [0.4.0] - 2026-05-08

### 追加

- 3D View N-panel のタブ名を Preferences から変更可能に。変更は即時反映され、
  `↺` ボタンで既定値に戻せます

## [0.3.0] - 2026-05-07

### 追加

- 初回リリース。ソース .blend から Collection と View Layer を選んで Append し、
  `exclude` / `hide_viewport` / `holdout` / `indirect_only` をアクティブ View Layer の
  LayerCollection へ引き継ぎます（項目ごとに ON/OFF 可）
- Append オプション: Active Collection / Instance Collections / Reuse Local Data /
  Set Fake User
- オプション機能: Append 後に `CryptoAsset.NNN` 命名のヘルパーを若い番号配下へ
  親子付け統合（検出キーワードは Preferences で変更可）

[0.4.0]: https://github.com/a2d4f3s1/append_collection_with_states/releases/tag/v0.4.0
[0.3.0]: https://github.com/a2d4f3s1/append_collection_with_states/releases/tag/v0.3.0
