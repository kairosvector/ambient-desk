# AmbientDesk

可在 Windows 桌面背景常駐播放的現代深色環境音混音軟體（PySide6 + `pygame.mixer`）。

## 功能特色
- **無縫循環環境音軌**：咖啡廳環境音、下雨聲，各自獨立開關與 0–100% 音量滑桿，開關切換皆帶 0.7 秒平滑淡入／淡出。
- **非阻塞隨機事件音軌**：鍵盤敲打聲於背景執行緒運作，支援「低（15–30s）/ 中（5–20s）/ 高（2–8s）」觸發頻率，每次隨機挑選片段並微調音量模擬遠近感。
- **情境預設**：一鍵切換「深夜寫扣」、「午後咖啡」、「專注混合」、「全部靜音」。
- **Windows 系統匣常駐**：關閉或縮小視窗自動隱藏至右下角系統匣不中斷播放，右鍵選單支援快速切換音軌、靜音與完全結束。
- **設定自動保存**：音量、開關與頻率自動儲存至 `config.json`。

## 快速啟動

```powershell
# 1. 建立並啟用虛擬環境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安裝相依套件
pip install -r requirements.txt

# 3. （選用）手動重新生成測試音效（啟動 main.py 若缺檔也會自動生成）
python generate_dummy_sounds.py

# 4. 啟動 AmbientDesk
python main.py
```

## 替換成你自己的音效檔
只需將你喜歡的 `.wav`、`.ogg` 或 `.mp3` 放入 `assets/sounds/` 即可（優先順序：`.wav` > `.ogg` > `.mp3`，建議刪除同名的舊 `.wav`）：
- 咖啡廳環境音：`assets/sounds/cafe.wav`（或 `cafe.ogg` / `cafe.mp3`）
- 下雨聲：`assets/sounds/rain.wav`（或 `rain.ogg` / `rain.mp3`）
- 鍵盤敲打短音效：任意數量的音檔放入 `assets/sounds/keyboard/` 目錄下，程式啟動時會自動載入全部檔案並隨機播放。

## 使用 PyInstaller 打包成單一 `.exe`

```powershell
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name AmbientDesk --add-data "assets;assets" main.py
```

打包完成後的執行檔位於 `dist\AmbientDesk.exe`。
