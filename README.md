# FemaleReader — 本地女声朗读工具

用本地 [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) 训练好的女声，朗读任意文字的 Windows 小工具。
选中文字按快捷键就能读，读完自动把整段合并成一个 mp3 保存。

> ⚠️ 本仓库只含朗读工具本身，**不含语音模型权重、参考音频和训练数据**。
> 声音模型需要你自己用 GPT-SoVITS 训练/准备，见下方「前置条件」。

## 功能

- **选中即读**：在任何窗口（浏览器、文档、聊天窗口等）选中文字，按快捷键直接朗读
- **剪贴板朗读**：复制好的文字一键朗读
- **输入框朗读**：窗口里粘贴长文朗读，自动按句分段（每段 ≤120 字）、边播边预合成下一段，长文不卡顿
- **语气切换**：正常 / 撒娇 / 生气 / 开心 / 温柔 / 严肃 / 难过
  （GPT-SoVITS 本身没有情绪参数，这里用语速 + 采样温度 + ffmpeg 变调/音量 + 句末标点风格组合出听感差异）
- **语速调节**：窗口滑杆调整，语气和语速都会保存，下次打开自动恢复
- **自动合并 mp3**：每次朗读结束（或中途停止）后，已朗读的各段自动合并成一个 mp3
  （段间留 250ms 停顿），保存到程序目录 `output/` 下，带时间戳；窗口里可点「打开 / 所在文件夹」
- **失败自愈**：合成返回 400 时自动降级重试（去语气标点、默认采样参数），仍失败则对半拆分重试，一段失败不影响后面
- **inbox 自动朗读**（可选）：外部程序把文字写入 `female_reader_inbox.txt`，工具检测到新内容自动朗读
- **引擎自动拉起**：GPT-SoVITS api_v2 没启动时，程序会自动无窗口启动它

## 快捷键（全局，窗口开着时有效）

| 快捷键 | 作用 |
|---|---|
| `Ctrl+Alt+R` 或 `F9` | 朗读当前选中的文字 |
| `Ctrl+Alt+T` 或 `F10` | 朗读剪贴板内容 |
| `Ctrl+Alt+S` 或 `F8` | 停止朗读 |

## 环境与依赖

### 运行环境

| 项目 | 要求 |
|---|---|
| 操作系统 | Windows 10 / 11（用了 `winsound`、ctypes 全局热键、tkinter，仅 Windows） |
| Python | 3.10 及以上（作者环境 3.14；打包成 exe 后无需 Python） |
| pip 包 | **无**。`female_reader.py` 只用 Python 标准库，不需要 `pip install` 任何东西 |
| ffmpeg | 推荐安装并加入 PATH。用于语气变调和合并转 mp3；没有也能跑（跳过变调，合并保存为 wav） |
| GPT-SoVITS | 本地部署的 GPT-SoVITS（作者用 CPUFast 版），api_v2 监听 `127.0.0.1:9881` |

打包 exe 时额外需要 PyInstaller（`build_exe.py` 会自动 pip 安装）。
依赖清单见 [requirements.txt](requirements.txt)。

### 前置条件：GPT-SoVITS 语音引擎

本工具通过 HTTP 调用本地 GPT-SoVITS 的 api_v2（`POST http://127.0.0.1:9881/tts`）合成语音，本身不带模型。你需要：

1. 本地部署 GPT-SoVITS（或其 CPUFast 变体），并准备好训练好的 GPT / SoVITS 权重，在其 `tts_infer.yaml` 里配置好；
2. 一段参考音频（几秒的干净人声 wav）及其对应文本；
3. 按你的实际路径修改 `female_reader.py` 顶部的配置区：

```python
API_BASE = "http://127.0.0.1:9881"          # api_v2 地址
REF_AUDIO = r"E:\...\f_0063.wav"          # 参考音频路径
REF_TEXT = "参考音频对应的文字"
GPT_SOVITS_DIR = Path(r"E:\...\GPT-SoVITS-CPUFast")  # 引擎目录（自动拉起用，其 .venv 里需有 python.exe）
```

引擎没启动时程序会自动无窗口拉起（`api_v2.py -a 127.0.0.1 -p 9881`），首次加载模型约 1–2 分钟。

### ffmpeg 安装（推荐）

从 [ffmpeg.org](https://ffmpeg.org/download.html) 下载 Windows 版，解压后把 `bin` 目录加入系统 PATH；
或把 `ffmpeg.exe` 直接放到本程序目录下。程序也会自动查找 `C:\Program Files\ffmpeg*\bin\ffmpeg.exe`。

## 安装与运行

```bat
git clone https://github.com/austinnie/FemaleReader.git
cd FemaleReader
python female_reader.py --check   :: 检查 api_v2 / 参考音频 / ffmpeg 是否就绪
python female_reader.py           :: 打开窗口
```

命令行用法：

```bat
python female_reader.py --text "要读的文字"
python female_reader.py --clipboard --tone 撒娇
python female_reader.py 某个文本文件.txt
python female_reader.py --check
```

`--tone` 可选：正常 / 撒娇 / 生气 / 开心 / 温柔 / 严肃 / 难过（不指定时用窗口里保存的选择）。

## 打包成 exe

```bat
python build_exe.py
```

产物 `dist\FemaleReader.exe`，同时复制一份到本目录根下，双击即可运行（目标机器仍需本地 GPT-SoVITS 引擎和 ffmpeg）。

## 输出与文件说明

| 文件 / 目录 | 说明 |
|---|---|
| `output/female_reader_YYYYMMDD_HHMMSS_mmm.mp3` | 每次朗读合并后的完整音频 |
| `female_reader_settings.json` | 保存的语气 / 语速 |
| `female_reader_inbox.txt` | inbox 自动朗读的输入文件 |
| `female_reader.log` | 运行日志（合成失败时看这里的响应体） |

## 注意事项

- 语音模型、参考音频不在本仓库内，需自行准备；请只使用你有权使用的声音进行克隆/朗读。
- 配置区路径（`REF_AUDIO`、`GPT_SOVITS_DIR`、`INBOX`）是作者本机路径，克隆后请改成你自己的。
- 合成速度取决于本机 CPU 和 GPT-SoVITS 版本；长文会自动分段流水线合成。
- 中途停止时，合并的 mp3 只包含已经听到的部分（正在播的那段按实际播放时长截断）。
