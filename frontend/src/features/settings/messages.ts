const zhTW = {
  "settings.backup": "備份與還原",
  "settings.backupCli": "備份與還原只能在命令列執行。請在專案資料夾執行以下指令。Linux 請使用 python3。",
  "settings.backupPackage": "備份檔未加密，包含封面照片。請將備份檔存放在儲存庫外。",
  "settings.backupSwitch": "還原會準備新的資料庫磁碟區。使用 switch 切換至該磁碟區，或使用 resume 繼續使用目前的資料。",
  "settings.backupHistory": "DCMS 無法在此查詢上次備份時間。",
  "settings.backupReload": "還原或切換資料庫後，請重新載入所有已開啟的 DCMS 頁面。",
  "settings.reloadPage": "重新載入頁面",
};
type Texts = Record<keyof typeof zhTW, string>;
const en: Texts = {
  "settings.backup": "Backup and restore",
  "settings.backupCli": "Use the command line to back up or restore DCMS. Run these commands from the project folder. On Linux, use python3.",
  "settings.backupPackage": "Backup packages are unencrypted and include cover photos. Keep the package outside the repository.",
  "settings.backupSwitch": "Restore prepares a new database volume. Use switch to select it, or resume to keep using the current data.",
  "settings.backupHistory": "DCMS cannot determine the last backup time from this page.",
  "settings.backupReload": "After a restore or database switch, reload every open DCMS page.",
  "settings.reloadPage": "Reload page",
};
const ja: Texts = {
  "settings.backup": "バックアップと復元",
  "settings.backupCli": "バックアップと復元はコマンドラインでのみ実行できます。プロジェクトフォルダーで実行してください。Linux では python3 を使用します。",
  "settings.backupPackage": "バックアップは暗号化されておらず、カバー写真も含まれます。ファイルはリポジトリの外に保管してください。",
  "settings.backupSwitch": "復元は新しいデータベースボリュームを準備します。切り替えるには switch、現在のデータを使い続けるには resume を実行します。",
  "settings.backupHistory": "このページでは前回のバックアップ日時を確認できません。",
  "settings.backupReload": "復元またはデータベースの切り替え後は、開いているすべての DCMS ページを再読み込みしてください。",
  "settings.reloadPage": "ページを再読み込み",
};

export const settingsMessages = { "zh-TW": zhTW, en, ja };
