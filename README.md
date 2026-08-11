# Append Collection with States

Blender 4.2+ 拡張機能。コレクションをアペンドする際、ソース側 View Layer の状態（`exclude` / `hide_viewport` / `holdout` / `indirect_only`）を引き継ぐ専用ツール。Blender 標準 Append は LayerCollection の状態を保持しないため、それを補います。

<img src="docs/01_UI_image.png" alt="Append Collection with States panel" width="250">

## 主な特徴

- 3D View の N-panel に「Append with States」タブを追加（タブ名は Preferences で変更可）
- ソース .blend を選び、**取り込みたいコレクションをチェックで複数選択**して一括 Append
- **行ごとに参照する View Layer を選択可能**。別々の Scene に属するコレクションも 1 回で取り込めます
- Append と同時に **アクティブ View Layer の LayerCollection** へ以下の状態を流し込み（個別 ON/OFF 可）：
  - Exclude / Hide Viewport / Holdout / Indirect Only
- View Layer 自体はインポートしない（一時 link → 状態 dict 化 → unlink で破棄）
- Append 設定（Active Collection / Instance Collections / Reuse Local Data / Set Fake User）は折りたたみ式で必要時のみ展開
- オプション: Append 後に `CryptoAsset.NNN` 命名のヘルパーを若い番号配下へ親子付け統合（キーワードは Preferences で変更可）

## 使い方

1. 3D View で N キー → 「Append with States」タブを開く
2. **Source**: `Browse...` で取り込み元の .blend を選択
3. **Collections**: 取り込みたいコレクションにチェックを入れる（複数可）。チェックした行の右側で、
   そのコレクションが状態を引き継ぐ `Scene > ViewLayer` を選べます（候補が 1 つだけの行は淡色表示）
4. **Change All View Layer**: リスト下のドロップダウンで選び、右のボタンでチェック済みの行へ一括適用。
   `↺` で全行のチェックを外して既定に戻せます
5. **Pull States**: 引き継ぎたい状態のチェックを ON/OFF（既定: 全 ON）
6. **Append Options**: 標準 Append と同等のオプション群（必要時のみ展開）
7. **Append** を押下: チェックしたコレクションがまとめてアペンドされ、アクティブ View Layer の
   LayerCollection に行ごとの状態が反映される

`Reuse Local Data` を ON にした場合、Append が新規データブロックを作らないケースでは状態適用がスキップされます（既存ローカル設定の尊重）。

複数のコレクションはまとめて 1 回で取り込まれます（1 つずつ取り込むと、親子関係にあるものや共有された子が `.001` として二重に入るため）。同じコレクションに複数の View Layer の状態が当たる場合は、リストで上にある行の View Layer が優先され、件数が実行後に報告されます。どの Scene にも属さないコレクションは `(no view layer)` と表示され、状態を引き継がずアペンドのみ行います。

## CryptoAsset 統合（オプション・既定 ON）

Append ボタン直下のチェックで、Append 後にアクティブシーン内の `CryptoAsset.NNN` 命名ヘルパーを若い番号配下へ親子付けします。

- 検出キーワードは Preferences で変更可能（既定 `CryptoAsset`、大文字小文字区別）
- 同じ `base` 名のグループ内で「サフィックス無し → 最小 `.NNN`」が親、残りが子
- ワールド変形は `matrix_parent_inverse` で保持。ヘルパー自体は削除されません
- キーワードが空文字列の場合は no-op

## Preferences

`Edit > Preferences > Add-ons > Append Collection with States` に 2 セクションあり：

- **General**
  - *Category (N-Panel)*: 3D View N-panel のタブ名（既定 `Append with States`）。変更すると即時反映
- **CryptoAsset**
  - *Keyword*: CryptoAsset ヘルパー検出キーワード（既定 `CryptoAsset`）

各項目右の `↺` ボタンで既定値に戻せます。

## インストール

1. Releases から最新の zip をダウンロード
2. Blender 4.2+ にドラッグ＆ドロップ、または `Edit > Preferences > Get Extensions > Install from Disk`

## ライセンス

GPL-3.0-or-later
